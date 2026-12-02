Octopus is GPU-only and dual-vendor. Choose the software target first:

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
`get_projects(facility="{{SLUG}}")` and use one of the returned associations.
Never copy an account name from an example.

Request shapes and limits were checked live and read-only (`--test-only`) on
2026-12-02. The same day, one tiny
H200 job and one tiny MI300X job ran end to end through the hub; a two-node
H200 job was accepted but never started, so multi-node submission is not yet
live-validated.
