---
name: adastra-submitting-jobs
description: Use when the user wants to run, submit, or launch a job on Adastra (CINES). Covers partition/queue selection, JobSpec construction, submission, and known gotchas specific to this facility.
user-invocable: true
---

# Submitting jobs on Adastra (CINES)

Every tool call in this skill uses `facility="adastra"`.

For MI300A, set `queue_name: mi300` and the base CINES project from `get_projects` as the charge account. The backend emits `--constraint=MI300` and lets CINES select the Slurm partition from the request. The GPU count is per node and a full MI300A node has four GPUs. For a shared run, use `mi300-shared` with an explicit GPU count. Select `genoa` for CPU jobs or `mi250` for MI250X. Use `srun` for MPI steps. On MI300A load the `gfx942` Cray accelerator module and the matching ROCm stack. Use an explicit project working directory when the noninteractive login lands in your personal home.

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
  use `search_docs(facility="adastra", query=...)` on the `hpc-docs`
  server. It searches a bundled guide, not a live site — never invent a URL
  to send the user to.
- Don't call `cancel_job` without confirming with the user first.
