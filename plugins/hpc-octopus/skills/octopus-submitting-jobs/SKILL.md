---
name: octopus-submitting-jobs
description: Use when the user wants to run, submit, or launch a job on Octopus (RIKEN R-CCS). Covers partition/queue selection, JobSpec construction, submission, and known gotchas specific to this facility.
user-invocable: true
---

# Submitting jobs on Octopus (RIKEN R-CCS)

Every tool call in this skill uses `facility="octopus"`.

Octopus is a dual-vendor GPU cluster. Choose the software target first:

- NVIDIA CUDA/NVHPC -> `h200` (up to 8h) or `h200-long`.
- AMD ROCm -> `mi300x` (up to 8h) or `mi300x-long`.

`resources.gpus` is a **job total** and renders as `--gpus=N`; the partition
supplies the GPU type. An omitted `gpus` gives one GPU on `h200`. Containers
receive `--nv` or `--rocm` automatically from the partition.

- **Nodes and GPUs**: each node holds 8 GPUs. `h200` and `h200-long` take up
  to 3 nodes per job (`node_count` up to 3, up to 24 GPUs); `mi300x` and
  `mi300x-long` take exactly one node (up to 8 GPUs).
- **The split is Slurm's**: on a multi-node job Slurm decides how many GPUs
  land on each node, and it can be uneven (`node_count: 2, gpus: 3` is
  accepted). Never assume an even share. `0 < gpus < node_count` is refused.
  Exact per-node placement is not available yet.
- **CPU-only**: send `"gpus": 0` explicitly for a job that needs no GPU; it
  is valid on any partition, also across several nodes. Leaving `gpus` out
  gives one GPU, not zero. The published schema shows `gpus` defaulting to 0,
  which is not Octopus's default: send `gpus` only when you mean a value, and
  never send a spec filled in with every schema default, which would turn
  the job CPU-only.
- **CPU and memory scale with GPUs**: when the spec leaves
  `cpu_cores_per_process` and `memory` unset, every GPU brings 24 cores and
  289701 MB of memory on all four partitions. Setting either one renders
  `--cpus-per-task` or `--mem`, and that value wins.
- **Many tasks across nodes**: prefer `processes_per_node` (renders
  `--ntasks-per-node`) or `cpu_cores_per_process` over a total
  `process_count` on a multi-node job with few GPUs. Slurm refuses some
  total-task shapes there with "Requested node configuration is not
  available" (`node_count: 2, gpus: 2, process_count: 384` is refused;
  the same with `processes_per_node: 192`, or with `gpus: 16`, is
  accepted). `render_job_script` does not predict this refusal; it comes
  from `sbatch` at submission.
- Two QOS exist, `normal` and `highusage`; which applies follows the
  project's award. Do not retry a QOS rejection with other values.

Normally omit `attributes.account`; Slurm applies the user's
`DefaultAccount`. If the user needs a different project, call
`get_projects(facility="octopus")` and use one of the returned associations.
Never copy an account name from an example.

Request shapes and limits were checked live and read-only (`--test-only`) on
2026-12-02. The same day, one tiny
H200 job and one tiny MI300X job ran end to end through the hub, and on
2026-12-03 a two-node H200 job did too.

## Universal rules (apply on every facility, not just this one)

- `submit_job(facility="octopus", spec=spec)` — **show the user the spec
  (or a plain-language description of it) before submitting, unless
  they've explicitly said to just run it.** No exceptions for this call.
- The returned `{"job_id": ..., "script_path": ...}` — the rendered script
  is kept on the cluster; `fs_view(facility="octopus", path=script_path)`
  to inspect exactly what was submitted.
- If a partition/queue/GPU choice isn't given or obvious, check
  `get_resources(facility="octopus")` (live occupancy) and
  `get_facility(facility="octopus")` (static limits) — don't guess.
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
- A job that requests no GPUs has them hidden (`CUDA_VISIBLE_DEVICES=''`),
  except on queues the notes above name as GPU-first or where they say the GPU
  comes with the queue or resource type. To change that for one job, set
  `CUDA_VISIBLE_DEVICES` in `spec.environment`; it always wins.
- Don't guess facility-specific details not covered by the notes above —
  use `search_docs(facility="octopus", query=...)` on the `hpc-docs`
  server. It searches a bundled guide, not a live site — never invent a URL
  to send the user to.
- Don't call `cancel_job` without confirming with the user first.
