Use `get_job_status` for a pending reason, terminal state and exit code. The
status includes a working directory when Slurm reports one. Resolve the
default `slurm-<job_id>.out` there or read the explicit output path from the job
spec. Give accounting time to catch up after submission and batch status
queries with `get_job_statuses` when you have several IDs.

`update_job` can request a supported change such as walltime. Omit
`attributes.queue_name` from updates. A different node constraint requires a
new submission on Adastra.
