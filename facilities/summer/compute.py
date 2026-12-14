"""TORQUE backend for CEA Summer.

Summer is scheduled by TORQUE, the open-source PBS descendant. Its client
commands share names with PBS Professional (`qsub`, `qstat`, `qdel`,
`qalter`, `qselect`, `pbsnodes`), but the dialect differs from both PBS
facilities already in this repo, so this is a fresh, facility-local
`SchedulerBackend` (PORTING.md §0a: promote a dialect only once a second
machine shares it):

- resources: `-l nodes=<N>:ppn=<slots>` and `-l walltime=HH:MM:SS`, plus an
  optional per-process `-l pmem=<n>mb`; no `select=` chunks;
- status: `qstat -f <id>` text blocks only. There is no `-F json`, and the
  `-x` flag means XML output rather than finished-job history. Completed
  jobs remain in state `C` only for the server's `keep_completed` window;
- exit status: the attribute is lowercase `exit_status`. Negative values are
  TORQUE job-level failures, and values above 256 encode a terminating
  signal as 256 + signal number;
- queues: `qstat -Qf` blocks, which carry the queue limits as well.

The `ppn` reservation follows the BigDFT RemoteComputer catalog record for
Summer: `ppn` counts slots per node, which must cover every rank and every
OpenMP thread on that node. A larger reservation than the launched ranks
use is legitimate. The verified smoke job reserved four slots and ran two
MPI ranks, so `custom_attributes["ppn"]` sets the reservation explicitly.

Live status: a direct two-rank TORQUE job ran on Summer outside Rookery.
This backend's command shapes and parsers have not been exercised against
the live server yet. The fixtures in tests/conformance.py are synthetic.
"""
from __future__ import annotations

import math
import posixpath
import re
import shlex
import time

from hpc_agent_core.compute.base import SchedulerBackend, render_body
from hpc_agent_core.middleware import norm_path, run_command, write_remote_file
from hpc_agent_core.models import Job, JobSpec, JobState, JobStatus

#: TORQUE job_state letters.
_TORQUE_STATES = {
    "C": JobState.COMPLETED,    # completed, kept for keep_completed seconds
    "E": JobState.ACTIVE,       # exiting after having run
    "H": JobState.HELD,
    "Q": JobState.QUEUED,
    "R": JobState.ACTIVE,
    "T": JobState.QUEUED,       # being moved
    "W": JobState.QUEUED,       # waiting for its execution time
    "S": JobState.HELD,         # suspended
}

#: TORQUE's job-level exit codes for limit overruns. Interface facts from
#: TORQUE itself; not yet observed on Summer.
_TORQUE_EXIT_CODES = {
    -10: "the job exceeded its memory limit",
    -11: "the job exceeded its walltime limit",
    -12: "the job exceeded its CPU-time limit",
}

#: `#PBS -q` and `qmove` operands. Queue names on Summer beyond `standard`
#: are unconfirmed, so any single safe token is accepted; this class keeps a
#: value from carrying extra options into the directive.
_QUEUE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")

#: `#PBS -A` account string; same reasoning as the queue.
_ACCOUNT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")

#: TORQUE size values for pmem, e.g. 2gb or 1500mb.
_SIZE_RE = re.compile(r"\d+(?:[kmgt]?b|[kmgt]w|w)?", re.IGNORECASE)

#: qsub prints `<sequence>[.<server>]`; array jobs carry `[]` or `[n]`.
_JOB_ID_RE = re.compile(r"\d+(?:\[\d*\])?(?:\.\S+)?")

#: Custom attributes the backend renders. Anything else is refused rather
#: than dropped.
_CUSTOM_KEYS = frozenset({"ppn", "pmem"})

#: Job ids per `qstat -f` call when listing recent jobs; keeps one reply
#: below the middleware's output cap.
_QSTAT_BATCH = 10


def _duration_seconds(duration: int | str) -> int:
    """JobAttributes.duration (seconds, HH:MM:SS, or D-HH:MM:SS) -> seconds."""
    if isinstance(duration, str):
        days = 0
        body = duration
        if "-" in body:
            day_text, body = body.split("-", 1)
            days = int(day_text)
        hours, minutes, seconds = body.split(":")
        return days * 86400 + int(hours) * 3600 + int(minutes) * 60 + int(seconds)
    return int(duration)


def _walltime(duration: int | str) -> str:
    """Duration -> TORQUE `walltime=HH:MM:SS`; hours may exceed 24."""
    hours, rem = divmod(_duration_seconds(duration), 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _sequence_of(job_id: str) -> str:
    """`1234.server` or bare `1234` -> `1234`."""
    return job_id.split(".", 1)[0]


def parse_qsub_job_id(output: str) -> str:
    """The job id from qsub's output, the last non-empty line."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    job_id = lines[-1] if lines else ""
    if not _JOB_ID_RE.fullmatch(job_id):
        raise RuntimeError(f"qsub did not return a TORQUE job ID: {output!r}")
    return job_id


def parse_qstat_f(text: str) -> list[dict[str, str]]:
    """`qstat -f` job blocks -> one attribute dict per job.

    Values that TORQUE wraps continue on tab-indented lines and are rejoined
    exactly; Variable_List, which carries PBS_O_WORKDIR, is usually wrapped.
    """
    blocks: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    key = ""
    for line in text.splitlines():
        if current is not None and key and line.startswith("\t"):
            current[key] += line[1:]
            continue
        if line.startswith("Job Id:"):
            if current is not None:
                blocks.append(current)
            current = {"Job_Id": line.split(":", 1)[1].strip()}
            key = ""
        elif current is not None and " = " in line:
            key, value = line.strip().split(" = ", 1)
            current[key] = value
    if current is not None:
        blocks.append(current)
    return [{k: v.strip() for k, v in block.items()} for block in blocks]


def parse_qstat_qf(text: str) -> list[dict[str, str]]:
    """`qstat -Qf` queue blocks -> one attribute dict per queue."""
    queues: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    key = ""
    for line in text.splitlines():
        if current is not None and key and line.startswith("\t"):
            current[key] += line[1:]
            continue
        if line.startswith("Queue:"):
            if current is not None:
                queues.append(current)
            current = {"Queue": line.split(":", 1)[1].strip()}
            key = ""
        elif current is not None and " = " in line:
            key, value = line.strip().split(" = ", 1)
            current[key] = value
    if current is not None:
        queues.append(current)
    return [{k: v.strip() for k, v in queue.items()} for queue in queues]


def _state_counts(state_count: str) -> dict[str, int]:
    """`Transit:0 Queued:3 Held:0 ...` -> {"queued": 3, ...}."""
    counts: dict[str, int] = {}
    for item in state_count.split():
        name, separator, value = item.partition(":")
        if separator:
            try:
                counts[name.lower()] = int(value)
            except ValueError:
                continue
    return counts


def _workdir(variable_list: str) -> str:
    """PBS_O_WORKDIR from qstat's Variable_List attribute."""
    for entry in variable_list.split(","):
        name, separator, value = entry.partition("=")
        if separator and name.strip() == "PBS_O_WORKDIR":
            return value.strip()
    return ""


def _strip_host(path: str) -> str:
    """`host:/path` from Output_Path/Error_Path -> `/path`."""
    if path.startswith("/"):
        return path
    _, separator, rest = path.partition(":")
    return rest if separator else path


def job_from_fields(fields: dict[str, str]) -> Job:
    """One `qstat -f` block -> the shared Job model."""
    native = fields.get("job_state", "")
    state = _TORQUE_STATES.get(native, JobState.UNKNOWN)
    exit_code = None
    raw_exit = fields.get("exit_status", "")
    if raw_exit:
        try:
            exit_code = int(raw_exit)
        except ValueError:
            exit_code = None
    message = fields.get("comment") or fields.get("queue") or None
    if native == "C":
        if exit_code is None:
            message = ("TORQUE reports the job completed without an exit "
                       "status. Check its output before relying on the result.")
        elif exit_code != 0:
            state = JobState.FAILED
            if exit_code in _TORQUE_EXIT_CODES:
                message = f"TORQUE exit status {exit_code}: {_TORQUE_EXIT_CODES[exit_code]}."
            elif exit_code < 0:
                message = (f"TORQUE exit status {exit_code}: the job failed "
                           "before or while starting on its node.")
            elif exit_code > 256:
                message = (f"TORQUE exit status {exit_code}: the job was "
                           f"killed by signal {exit_code - 256}.")
    workdir = _workdir(fields.get("Variable_List", ""))
    output_path = _strip_host(fields.get("Output_Path", ""))
    if not workdir and output_path:
        workdir = posixpath.dirname(output_path)
    return Job(
        id=fields.get("Job_Id", ""),
        status=JobStatus(
            state=state,
            exit_code=exit_code,
            message=message,
            meta_data={
                "scheduler": "torque",
                "native_state": native,
                "queue": fields.get("queue", ""),
                "job_name": fields.get("Job_Name", ""),
                "walltime_used": fields.get("resources_used.walltime", ""),
                "exec_host": fields.get("exec_host", ""),
                "workdir": workdir,
                "output_path": output_path,
                "error_path": _strip_host(fields.get("Error_Path", "")),
            },
        ),
    )


class TorqueBackend(SchedulerBackend):
    def __init__(self, facility: str, jobs_dir: str = "agent/jobs"):
        super().__init__(facility=facility, name="torque")
        self._jobs_dir = jobs_dir

    # --- facts -------------------------------------------------------------

    def _queue_facts(self) -> dict[str, dict]:
        from hpc_agent_core import config
        queues = config.load_facts(self.facility).get("queues", {})
        return {name: value for name, value in queues.items()
                if isinstance(value, dict)}

    # --- shape -------------------------------------------------------------

    @staticmethod
    def _processes_per_node(spec: JobSpec) -> int:
        """Resolve PSI/J's total-process form into a per-node count."""
        res = spec.resources
        if res.process_count is None:
            return res.processes_per_node
        if "processes_per_node" in res.model_fields_set:
            expected = res.node_count * res.processes_per_node
            if res.process_count != expected:
                raise ValueError(
                    "Summer received both process_count and processes_per_node, "
                    f"but {res.process_count} != node_count({res.node_count}) x "
                    f"processes_per_node({res.processes_per_node}). Set only "
                    "one process shape, or make them consistent."
                )
            return res.processes_per_node
        quotient, remainder = divmod(res.process_count, res.node_count)
        if remainder:
            raise ValueError(
                f"Summer cannot spread process_count={res.process_count} evenly "
                f"over node_count={res.node_count}. Set processes_per_node "
                "explicitly or choose a divisible total."
            )
        return quotient

    def _ppn(self, spec: JobSpec) -> int:
        """Slots per node: every rank times its OpenMP threads, or the
        explicit custom_attributes["ppn"] reservation."""
        needed = self._processes_per_node(spec) * (spec.resources.cpu_cores_per_process or 1)
        raw = spec.attributes.custom_attributes.get("ppn")
        if raw is None:
            return needed
        if not str(raw).isdigit() or int(raw) < 1:
            raise ValueError(
                f"custom_attributes.ppn must be a positive integer, got {raw!r}. "
                "Set it to the number of slots to reserve on each node."
            )
        if int(raw) < needed:
            raise ValueError(
                f"custom_attributes.ppn={raw} reserves fewer slots than the job "
                f"needs on each node ({needed} = processes per node x "
                "cpu_cores_per_process). Raise ppn or reduce the process shape."
            )
        return int(raw)

    def _pmem(self, spec: JobSpec, ppn: int) -> str | None:
        """Per-process memory: the explicit pmem, or memory per node split
        evenly over the node's slots."""
        custom = spec.attributes.custom_attributes.get("pmem")
        if custom is not None:
            return str(custom)
        if spec.resources.memory is None:
            return None
        return f"{math.ceil(spec.resources.memory / ppn / 1024**2)}mb"

    def validate_spec(self, spec: JobSpec) -> None:
        attrs, res = spec.attributes, spec.resources
        queue = attrs.queue_name
        if not queue:
            raise ValueError(
                "Summer requires spec.attributes.queue_name. Use `standard`, "
                "the verified queue, or check get_resources for the queues "
                "TORQUE currently reports."
            )
        if not _QUEUE_RE.fullmatch(queue):
            raise ValueError(
                f"Invalid Summer queue {queue!r}. Use a single queue name of "
                "letters, digits, dot, underscore or hyphen; it is written into "
                "the #PBS -q directive, where extra text would add options."
            )
        if attrs.account and not _ACCOUNT_RE.fullmatch(attrs.account):
            raise ValueError(
                f"Invalid account {attrs.account!r}. Use a single token of "
                "letters, digits, dot, underscore or hyphen for #PBS -A, or "
                "leave it unset; Summer has no known account requirement."
            )
        unknown = sorted(set(attrs.custom_attributes) - _CUSTOM_KEYS)
        if unknown:
            raise ValueError(
                f"Summer does not render custom attribute(s) {unknown}. Use "
                "only `ppn` (slots per node) or `pmem` (memory per process), "
                "or leave custom_attributes empty."
            )
        pmem = attrs.custom_attributes.get("pmem")
        if pmem is not None and not _SIZE_RE.fullmatch(str(pmem)):
            raise ValueError(
                f"custom_attributes.pmem={pmem!r} is not a TORQUE size. Use a "
                "value such as 2gb or 1500mb."
            )
        if res.gpus or res.gpu_cores_per_process:
            raise ValueError(
                "Summer has no known GPU nodes. Leave resources.gpus and "
                "gpu_cores_per_process unset for this CPU facility."
            )
        if res.exclusive_node_use:
            raise ValueError(
                "Summer has no verified TORQUE directive for exclusive nodes. "
                "Leave exclusive_node_use false and set custom_attributes.ppn "
                "to reserve the slots you need on each node."
            )
        if attrs.reservation_id:
            raise ValueError(
                "Summer has no verified TORQUE reservation syntax. Leave "
                "reservation_id unset."
            )
        if spec.stdin_path:
            raise ValueError(
                "Summer's TORQUE interface has not been verified with stdin_path. "
                "Leave it unset and read input explicitly in the executable."
            )

        ppn = self._ppn(spec)
        facts = self._queue_facts().get(queue, {})
        min_slots = facts.get("min_slots_per_job")
        if isinstance(min_slots, int) and res.node_count * ppn < min_slots:
            raise ValueError(
                f"The Summer `{queue}` queue needed at least {min_slots} slots in "
                f"the verified job, but this spec reserves {res.node_count * ppn}. "
                f"Set custom_attributes.ppn to {math.ceil(min_slots / res.node_count)} "
                "or more; the launcher can still run fewer ranks."
            )

    # --- rendering ---------------------------------------------------------

    def _output_path(self, path: str) -> str:
        """Anchor -o/-e at $HOME. qsub runs from the jobs directory (see
        submit), where TORQUE resolves a relative path, so a relative path
        climbs back to $HOME first, matching every other tool."""
        normalized = norm_path(path)
        if normalized.startswith("/"):
            return normalized
        depth = len([part for part in self._jobs_dir.split("/") if part])
        return "../" * depth + normalized

    @staticmethod
    def _cd_line(directory: str | None) -> str:
        if directory is None:
            return 'cd "${PBS_O_WORKDIR:?}"'
        normalized = norm_path(directory)
        if normalized == ".":
            return 'cd "$HOME"'
        if normalized.startswith("/"):
            return f"cd {shlex.quote(normalized)}"
        return 'cd "$HOME"/' + shlex.quote(normalized)

    def _header(self, spec: JobSpec) -> list[str]:
        attrs, res = spec.attributes, spec.resources
        self.validate_spec(spec)
        ppn = self._ppn(spec)
        lines = [
            "#!/bin/bash -l",
            f"#PBS -N {spec.name}",
            f"#PBS -q {attrs.queue_name}",
            f"#PBS -l nodes={res.node_count}:ppn={ppn}",
            f"#PBS -l walltime={_walltime(attrs.duration)}",
        ]
        if pmem := self._pmem(spec, ppn):
            lines.append(f"#PBS -l pmem={pmem}")
        if attrs.account:
            lines.append(f"#PBS -A {attrs.account}")
        stdout = shlex.quote(self._output_path(spec.stdout_path)) if spec.stdout_path else None
        stderr = shlex.quote(self._output_path(spec.stderr_path)) if spec.stderr_path else None
        if stdout and stderr:
            lines.extend([f"#PBS -o {stdout}", f"#PBS -e {stderr}"])
        elif stderr:
            lines.extend(["#PBS -j eo", f"#PBS -e {stderr}"])
        else:
            lines.append("#PBS -j oe")
            if stdout:
                lines.append(f"#PBS -o {stdout}")
        return lines

    def render_script(self, spec: JobSpec) -> str:
        lines = self._header(spec) + ["", self._cd_line(spec.directory)]
        return "\n".join(lines) + "\n" + render_body(
            spec, gpu_requested=False, gpu_vendor_flag="")

    # --- submission --------------------------------------------------------

    def submit(self, spec: JobSpec) -> dict:
        """Write the script under ~/agent/jobs and qsub it from there, so
        TORQUE copies `<name>.o<seq>` back beside the script."""
        script = self.render_script(spec)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = write_remote_file(
            self.facility, f"{self._jobs_dir}/{spec.name}-{stamp}.pbs", script)
        quoted = shlex.quote(path)
        output = run_command(
            self.facility,
            f'chmod 600 {quoted} && cd "$(dirname {quoted})" && qsub {quoted}',
        )
        return {"job_id": parse_qsub_job_id(output), "script_path": path}

    # --- status ------------------------------------------------------------

    def _finished_output(self, job_id: str) -> str:
        """Absolute path of a default output file for a job TORQUE no longer
        lists, or "" when none is found in the jobs directory."""
        sequence = _sequence_of(job_id)
        if not sequence.isdigit():
            return ""
        jobs_dir = shlex.quote(self._jobs_dir)
        try:
            output = run_command(
                self.facility,
                f'cd {jobs_dir} && ls -1d "$PWD"/*.o{sequence} "$PWD"/*.e{sequence} 2>/dev/null || true',
            )
        except RuntimeError:
            return ""
        paths = [line.strip() for line in output.splitlines() if line.strip()]
        return paths[0] if paths else ""

    def _status_of(self, job_id: str) -> Job:
        try:
            output = run_command(self.facility, f"qstat -f {shlex.quote(job_id)}")
        except RuntimeError as exc:
            output = ""
            error = str(exc)
        else:
            error = ""
        for fields in parse_qstat_f(output):
            if _sequence_of(fields.get("Job_Id", "")) == _sequence_of(job_id):
                return job_from_fields(fields)
        found = self._finished_output(job_id)
        if found:
            return Job(id=job_id, status=JobStatus(
                state=JobState.COMPLETED,
                message=(
                    "TORQUE no longer lists this job, and its output file "
                    f"{found} exists, so the job has finished. TORQUE keeps no "
                    "exit status after that point; read the output to judge "
                    "success."
                ),
                meta_data={
                    "scheduler": "torque",
                    "workdir": posixpath.dirname(found),
                    "output_path": found,
                },
            ))
        return Job(id=job_id, status=JobStatus(
            state=JobState.UNKNOWN,
            message=(
                f"TORQUE does not list {job_id}"
                + (f" ({error})" if error else "")
                + ". Completed jobs leave qstat after the server's "
                "keep_completed window. Check the output path you set, or "
                "`<name>.o<sequence>` in the job's submission directory."
            ),
            meta_data={"scheduler": "torque"},
        ))

    def get_statuses(self, job_ids: list[str]) -> list[Job]:
        """One qstat call per id, so an unknown id cannot fail its siblings."""
        return [self._status_of(job_id) for job_id in job_ids]

    def get_recent_statuses(self, since: str = "now-2days") -> list[Job]:
        """The user's jobs TORQUE still lists: live ones, plus completed ones
        inside keep_completed. TORQUE keeps no user-visible history, so
        `since` cannot reach further back."""
        output = run_command(self.facility, 'qselect -u "$USER"')
        ids = [line.strip() for line in output.splitlines() if line.strip()]
        jobs: list[Job] = []
        for start in range(0, len(ids), _QSTAT_BATCH):
            batch = " ".join(shlex.quote(i) for i in ids[start:start + _QSTAT_BATCH])
            try:
                text = run_command(self.facility, f"qstat -f {batch}")
            except RuntimeError:
                # A job can leave between qselect and qstat; fall back to one
                # call per id rather than losing the whole batch.
                jobs.extend(self.get_statuses(ids[start:start + _QSTAT_BATCH]))
                continue
            jobs.extend(job_from_fields(fields) for fields in parse_qstat_f(text))
        return jobs

    def cancel(self, job_id: str) -> Job | str:
        run_command(self.facility, f"qdel {shlex.quote(job_id)}")
        return Job(id=job_id, status=JobStatus(
            state=JobState.CANCELED,
            message=f"qdel {job_id} accepted; poll get_job_status to follow it.",
            meta_data={"scheduler": "torque"},
        ))

    def update(self, job_id: str, spec: JobSpec) -> Job:
        """qalter for name, walltime and account; qmove for the queue.

        Only fields the caller set are applied, and every other set field is
        reported back as not applied.
        """
        assignments: list[str] = []
        unsupported: list[str] = []

        top_level = spec.model_fields_set
        if "name" in top_level:
            assignments.append(f"-N {shlex.quote(spec.name)}")
        unsupported += sorted(top_level - {"name", "resources", "attributes", "executable"})

        attrs = spec.attributes
        attr_set = attrs.model_fields_set
        if "duration" in attr_set:
            assignments.append(f"-l walltime={_walltime(attrs.duration)}")
        if "account" in attr_set and attrs.account:
            if not _ACCOUNT_RE.fullmatch(attrs.account):
                raise ValueError(
                    f"Invalid account {attrs.account!r}. Use a single token of "
                    "letters, digits, dot, underscore or hyphen."
                )
            assignments.append(f"-A {shlex.quote(attrs.account)}")
        move_to = None
        if "queue_name" in attr_set and attrs.queue_name:
            if not _QUEUE_RE.fullmatch(attrs.queue_name):
                raise ValueError(
                    f"Invalid queue {attrs.queue_name!r}. Use a single queue "
                    "name of letters, digits, dot, underscore or hyphen."
                )
            move_to = attrs.queue_name
        unsupported += [f"attributes.{f}" for f in
                        sorted(attr_set - {"duration", "account", "queue_name"})]
        unsupported += [f"resources.{f}" for f in sorted(spec.resources.model_fields_set)]

        if not assignments and not move_to:
            raise ValueError(
                "Nothing updatable in this spec. On Summer, set the job name, "
                "attributes.duration, attributes.account or attributes.queue_name."
                + (f" Ignored: {', '.join(unsupported)}." if unsupported else "")
            )
        if assignments:
            run_command(self.facility,
                        f"qalter {' '.join(assignments)} {shlex.quote(job_id)}")
        if move_to:
            run_command(self.facility,
                        f"qmove {shlex.quote(move_to)} {shlex.quote(job_id)}")
        jobs = self.get_statuses([job_id])
        job = jobs[0] if jobs else Job(id=job_id, status=JobStatus(
            state=JobState.UNKNOWN, meta_data={"scheduler": "torque"}))
        if unsupported and job.status:
            note = ("Not applied (TORQUE cannot change these after submission "
                    "through this backend): " + ", ".join(unsupported))
            job.status.message = (f"{job.status.message} — {note}"
                                  if job.status.message else note)
        return job

    # --- live resources ----------------------------------------------------

    def get_live_resources(self) -> list[dict]:
        """One row per queue from `qstat -Qf`, with its job counts and
        limits."""
        output = run_command(self.facility, "qstat -Qf")
        queues = parse_qstat_qf(output)
        if not queues:
            raise RuntimeError(
                f"qstat -Qf returned no queue blocks: {output[:200]!r}")
        rows = []
        for queue in queues:
            counts = _state_counts(queue.get("state_count", ""))
            rows.append({
                "partition": queue["Queue"],
                "queue_type": queue.get("queue_type", ""),
                "enabled": queue.get("enabled", ""),
                "started": queue.get("started", ""),
                "queued_jobs": counts.get("queued", 0),
                "running_jobs": counts.get("running", 0),
                "held_jobs": counts.get("held", 0),
                "total_jobs": int(queue["total_jobs"]) if queue.get("total_jobs", "").isdigit() else sum(counts.values()),
                "limits": {key: value for key, value in queue.items()
                           if key.startswith(("resources_max.", "resources_min.",
                                              "resources_default.", "max_"))},
            })
        return rows

    def get_drained_nodes(self) -> list[dict]:
        """`pbsnodes -l`: nodes TORQUE marks down or offline."""
        output = run_command(self.facility, "pbsnodes -l")
        drained = []
        for line in output.splitlines():
            tokens = line.split(None, 2)
            if len(tokens) >= 2:
                drained.append({
                    "nodes": tokens[0],
                    "state": tokens[1],
                    "reason": tokens[2].strip() if len(tokens) > 2 else "",
                })
        return drained

    # --- health ------------------------------------------------------------

    def check_scheduler(self) -> bool:
        """The client tools exist, and `qstat -Q` gets a queue table back
        from the TORQUE server. TORQUE has no version probe whose output
        starts with the scheduler name, so none is used."""
        from hpc_agent_core.doctor import FAIL, check_commands_on_path
        tools_ok = check_commands_on_path(
            self.facility,
            ["qsub", "qstat", "qdel", "qalter", "qmove", "qselect", "pbsnodes"],
            "torque",
        )
        try:
            output = run_command(self.facility, "qstat -Q")
        except RuntimeError as exc:
            print(f"{FAIL} torque server: qstat -Q failed: {exc}")
            return False
        if "Queue" not in output:
            print(f"{FAIL} torque server: qstat -Q did not return a queue "
                  f"table: {output[:200]}")
            return False
        print("✓ torque server: qstat -Q answered with the queue table")
        return tools_ok
