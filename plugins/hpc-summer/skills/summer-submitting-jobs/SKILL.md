---
name: summer-submitting-jobs
description: Use when the user wants to run, submit, or launch a job on Summer (CEA). Covers partition/queue selection, JobSpec construction, submission, and known gotchas specific to this facility.
user-invocable: true
---

# Submitting jobs on Summer (CEA)

Every tool call in this skill uses `facility="summer"`.

Summer runs TORQUE. This port has not yet completed a live Rookery job:
show the rendered script and treat the first submissions as tests. A direct
two-rank job on the `standard` queue has run outside Rookery.

## How a spec becomes TORQUE directives

- `queue_name` → `#PBS -q`. Left blank, it becomes `standard`, the only queue
  used so far. Other names must come from `get_resources` (`qstat -Qf`).
- `node_count` and slots → `#PBS -l nodes=<N>:ppn=<slots>`. `ppn` counts
  slots **per node**, and those slots cover every rank and every OpenMP
  thread on that node: Rookery sets `ppn = processes_per_node ×
  cpu_cores_per_process`. Set `custom_attributes.ppn` to reserve more slots
  than you launch ranks.
- `duration` → `#PBS -l walltime=HH:MM:SS`.
- `memory` (bytes per node) → `#PBS -l pmem=<size>`, divided evenly over the
  node's slots. Set `custom_attributes.pmem` (for example `"2gb"`) to give the
  per-process value directly. The catalog template always sets `pmem`;
  whether TORQUE on Summer requires it is unconfirmed, so set one of the two
  when the default is too small.
- `account`, if given → `#PBS -A`. None is known to be needed.
- GPUs, `exclusive_node_use`, `reservation_id` and `stdin_path` are refused:
  no GPU nodes are known and the syntax for the others is unverified.

**The `standard` queue needed at least four slots per job.** Rookery refuses
a smaller request there. For a one- or two-rank test, keep the ranks you
need and set `custom_attributes.ppn` to `"4"`, exactly like the verified H2
job (four slots reserved, `mpirun -np 2`).

## Software and launch

```text
module purge
module load gcc/9.3.0 impi/20 mkl/20 python/3.12
```

Put this in `pre_launch`. Launch MPI with `mpirun -np <ranks>`, choosing the
rank count separately from `ppn`. For threaded codes, set `OMP_NUM_THREADS`
in `spec.environment`. BigDFT jobs that report a Futile aligned-allocation
fallback should also set `FUTILE_PROFILING_DEPTH=-1` when the requested
alignment matters.

**Multi-node placement is unverified.** `$PBS_NODEFILE` repeats each host
once per slot, so when `ppn` includes OpenMP threads a bare `mpirun -np`
packs ranks onto the first host. On more than one node, add Intel MPI's
`-ppn <ranks per node>` or build a machine file that lists each host once per
rank. Check the placement on the first such job (for example print
`hostname` from every rank) before running real work.

## Example: the smallest verified shape

```json
{
  "name": "h2-test",
  "executable": "mpirun",
  "arguments": ["-np", "2", "./run.sh"],
  "pre_launch": "module purge && module load gcc/9.3.0 impi/20 mkl/20 python/3.12",
  "directory": "/path/to/run",
  "resources": {"node_count": 1, "processes_per_node": 2},
  "attributes": {
    "queue_name": "standard",
    "duration": "00:10:00",
    "custom_attributes": {"ppn": "4"}
  }
}
```

`/path/to/run` is a placeholder: storage paths on Summer are not documented
here, so use an absolute directory the user names. With no `directory`, the
job runs in `~/agent/jobs`, where Rookery submits it.

## Universal rules (apply on every facility, not just this one)

- `submit_job(facility="summer", spec=spec)` — **show the user the spec
  (or a plain-language description of it) before submitting, unless
  they've explicitly said to just run it.** No exceptions for this call.
- The returned `{"job_id": ..., "script_path": ...}` — the rendered script
  is kept on the cluster; `fs_view(facility="summer", path=script_path)`
  to inspect exactly what was submitted.
- If a partition/queue/GPU choice isn't given or obvious, check
  `get_resources(facility="summer")` (live occupancy) and
  `get_facility(facility="summer")` (static limits) — don't guess.
- Don't run heavy computation on the login node — submit a job instead.
- Stage anything the cluster needs (source trees, inputs, uploads, run
  directories) under `~/agent/work/<descriptive-name>/`, never in the
  home-directory root. `~/agent/` is the agent's visible scratch area —
  `~/agent/jobs` already holds every submitted script — and the home
  root stays the user's own.
- Create a requested `spec.directory` with `fs_mkdir` **before** submission.
  Schedulers enter that directory before the script body and `pre_launch`
  runs, so a `mkdir` in `pre_launch` is too late.
- Set job environment variables through `spec.environment` (e.g.
  `{"OMP_NUM_THREADS": "8"}`), not `export ... &&` chains inside `executable`;
  shell setup such as `module load` goes in `pre_launch`.
- Don't guess facility-specific details not covered by the notes above —
  use `search_docs(facility="summer", query=...)` on the `hpc-docs`
  server. It searches a bundled guide, not a live site — never invent a URL
  to send the user to.
- Don't call `cancel_job` without confirming with the user first.
