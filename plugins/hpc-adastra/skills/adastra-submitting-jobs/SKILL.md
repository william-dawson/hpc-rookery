---
name: adastra-submitting-jobs
description: Use when the user wants to run, submit, or launch a job on Adastra (CINES). Covers partition/queue selection, JobSpec construction, submission, and known gotchas specific to this facility.
user-invocable: true
---

# Submitting jobs on Adastra (CINES)

Every tool call in this skill uses `facility="adastra"`.

Set `queue_name` to `genoa` for CPU, `mi250` for MI250X, or `mi300` for
MI300A. Rookery renders the matching node constraint and CINES selects the
partition. The base CINES project from `get_projects` goes in `attributes.account`.
For a partial-node GPU job, use `mi250-shared` or `mi300-shared` with an explicit
per-node GPU count. Slurm counts eight MI250X GCDs or four MI300A devices per
full node. Set `exclusive_node_use` for a dedicated node.

Use `srun` for parallel work. Set `spec.directory` to an absolute project path
for jobs that need project data. The standard job ceiling is 24 hours, with
a 6-hour ceiling on HPDA. Use a walltime appropriate to the run.

## Universal rules (apply on every facility, not just this one)

- `submit_job(facility="adastra", spec=spec)` — **show the user the spec
  (or a plain-language description of it) before submitting, unless
  they've explicitly said to just run it.** No exceptions for this call.
- The returned `{"job_id": ..., "script_path": ...}` — the rendered script
  is kept on the cluster; `fs_view(facility="adastra", path=script_path)`
  to inspect exactly what was submitted.
- If a partition/queue/GPU choice isn't given or obvious, check
  `get_resources(facility="adastra")` (live occupancy) and
  `get_facility(facility="adastra")` (static limits) — don't guess.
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
  use `search_docs(facility="adastra", query=...)` on the `hpc-docs`
  server. It searches a bundled guide, not a live site — never invent a URL
  to send the user to.
- Don't call `cancel_job` without confirming with the user first.
