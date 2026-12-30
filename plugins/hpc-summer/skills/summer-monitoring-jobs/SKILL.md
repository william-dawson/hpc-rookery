---
name: summer-monitoring-jobs
description: Use when the user asks about the status, progress, output, history, or failure of jobs on Summer (CEA), or about queue and node availability. Also use this any time you (the agent) need to check on or wait for a job you submitted, even without a fresh user request.
user-invocable: true
---

# Monitoring jobs on Summer (CEA)

Every tool call in this skill uses `facility="summer"`.

## Status checks (same tools and semantics everywhere)

Use these tools even when you're checking in on your own initiative — don't
fall back to `run_command_on_cluster` with raw `squeue`/`sacct` just
because there's no new user message prompting it; the tools below return
the same information normalized, plus any facility-specific lag/quirk
handling noted below.

- **One job**: `get_job_status(facility="summer", job_id=...)` — `state`
  is normalized (`queued`/`active`/`completed`/`failed`/`canceled`/`held`/
  `unknown`); `meta_data.native_state` is the scheduler's own. A queued
  job's `message` explains the wait.
- **My recent jobs**: `get_job_statuses(facility="summer", job_ids=[])`
  for roughly the last two days, or pass specific IDs.
- **Cluster availability**: `get_resources(facility="summer")` —
  per-partition allocated/idle/other/total node counts. Idle nodes can
  start jobs immediately.
- **Reading a job's output**: the file is `slurm-<job_id>.out` inside the
  directory the job ran in. **Get that directory from the job's own status
  record** (`meta_data.workdir`) rather than assuming `$HOME` — a job whose
  spec set `directory` writes its output there, not in the home directory.
  Then read it with `fs_tail(facility="summer", path=...)` for a running
  job, or `fs_view` once it has finished.

On Summer, `get_job_status` reads `qstat -f`. Job ids look like
`<sequence>.<server>`; the bare sequence number is accepted too.

- TORQUE states map as Q/W/T → queued, H/S → held, R/E → active,
  C → completed or failed by `exit_status`.
- A completed job stays in `qstat` only for the server's `keep_completed`
  window, which has not been measured on Summer. After that, Rookery looks
  for `<name>.o<sequence>` in `~/agent/jobs` and reports **completed with no
  exit status**. Read the output before calling the run a success. A job
  whose output went elsewhere then reads as unknown; look in the path you set.
- A negative `exit_status` is a TORQUE failure before or while the job ran
  (TORQUE's codes -10 memory, -11 walltime, -12 CPU time; none observed on
  Summer yet); a value above 256 means the job
  was killed by signal `value - 256`.
- With the default `-j oe`, one merged file `<name>.o<sequence>` appears in
  the submission directory (`workdir` in the status) **when the job ends**.
  TORQUE does not stream it, so `fs_tail` shows nothing while the job runs
  unless the program writes its own log file.
- `get_recent_statuses` returns only the jobs TORQUE still lists; there is
  no user-visible history beyond that.

`update_job` applies `qalter` for the name, walltime and account, and
`qmove` for the queue. TORQUE normally refuses most changes once a job runs.
Resource changes are reported as not applied; resubmit instead.

## Cancelling and updating

- `cancel_job(facility="summer", job_id=...)` — **confirm with the user
  before calling this.**
- `update_job(facility="summer", job_id=..., spec={...})` — pass a
  JobSpec containing only what should change, e.g.
  `{"attributes": {"duration": "02:00:00"}}`. Only fields a scheduler can
  change after submission are applied (job name, wall time, partition,
  account, reservation, node count); anything else you set is reported back
  as not applied. Only affects jobs still queued or running.

## Polling until done, from a notebook

Interactively, just call `get_job_status` again after a pause. If you're
writing a reproducible notebook instead (see `summer-reproducing`), use
`hpc_agent_core.client`'s `wait_for_job(job_id, facility="summer")`
rather than a hand-rolled polling loop.

Don't guess facility-specific failure modes beyond what's noted above — use
`search_docs(facility="summer", query=...)` on the `hpc-docs` server.
