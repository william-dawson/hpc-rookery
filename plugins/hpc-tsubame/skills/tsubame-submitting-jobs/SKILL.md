---
name: tsubame-submitting-jobs
description: Use when the user wants to run, submit, or launch a job on TSUBAME4.0 (Science Tokyo). Covers partition/queue selection, JobSpec construction, submission, and known gotchas specific to this facility.
user-invocable: true
---

# Submitting jobs on TSUBAME4.0 (Science Tokyo)

Every tool call in this skill uses `facility="tsubame"`.

Choose a TSUBAME resource type first. Put it in
`attributes.custom_attributes.resource_type` and use `resources.node_count` as
the number of fixed units. The resource type—not generic `gpus` or `memory`—sets
cores, memory, GPUs, and scratch. A partial spec defaults to `node_f`, priority
`-5`, and either the configured group or the free trial.

The free trial has no account and is limited to two units and three minutes.
For normal work, use a group returned by `get_projects`; never copy one from an
example. Normal jobs leave `queue_name` blank. The only evidenced explicit queue
is the subscription queue `prior`. The maximum wall time is 24 hours.

The scheduler request does not create an MPI launch line. Set `launcher`
explicitly for parallel jobs and make ranks per unit times threads per rank fit
the chosen type. With inherited environments, include `module purge` before
loading modules. Preview the generated script and ask permission before a real
submission.

## Universal rules (apply on every facility, not just this one)

- `submit_job(facility="tsubame", spec=spec)` — **show the user the spec
  (or a plain-language description of it) before submitting, unless
  they've explicitly said to just run it.** No exceptions for this call.
- The returned `{"job_id": ..., "script_path": ...}` — the rendered script
  is kept on the cluster; `fs_view(facility="tsubame", path=script_path)`
  to inspect exactly what was submitted.
- If a partition/queue/GPU choice isn't given or obvious, check
  `get_resources(facility="tsubame")` (live occupancy) and
  `get_facility(facility="tsubame")` (static limits) — don't guess.
- Don't run heavy computation on the login node — submit a job instead.
- **Where work goes.** This facility's agent work area is

  `~/agent/work/`

  Stage everything the cluster needs there, one `<descriptive-name>/`
  directory per task: source trees, inputs, uploads and run directories.
  If the path has `<...>` parts, fill them in as the notes above describe.
  Never use the home-directory root.
- **Set `spec.directory` to a directory in that work area for every real
  job.** A job without one runs wherever the scheduler was invoked (the
  home directory on most facilities) and writes its outputs there.
  `~/agent/jobs` holds only the small rendered scripts.
- Create a requested `spec.directory` with `fs_mkdir` **before** submission.
  Schedulers enter that directory before the script body and `pre_launch`
  runs, so a `mkdir` in `pre_launch` is too late.
- Set job environment variables through `spec.environment` (e.g.
  `{"OMP_NUM_THREADS": "8"}`), not `export ... &&` chains inside `executable`;
  shell setup such as `module load` goes in `pre_launch`.
- Don't guess facility-specific details not covered by the notes above —
  use `search_docs(facility="tsubame", query=...)` on the `hpc-docs`
  server. It searches a bundled guide, not a live site — never invent a URL
  to send the user to.
- Don't call `cancel_job` without confirming with the user first.
