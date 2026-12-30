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
