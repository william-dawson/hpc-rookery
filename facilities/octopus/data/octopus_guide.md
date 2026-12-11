# Octopus orientation

Octopus is RIKEN R-CCS's small dual-vendor GPU cluster: three NVIDIA H200
nodes and one AMD MI300X node under Slurm. Partition limits, QOS, GPU defaults
and module versions were checked live and read-only on 2026-12-02 (`scontrol`,
`sacctmgr`, `sbatch --test-only`). The same day, one tiny single-node job on
each vendor ran through the hub's own submit, status and output path, and on
2026-12-03 a two-node H200 job did too. The storage values are still recorded rather than
re-measured. Treat anything that moves, such as queue
state, module versions and allocations, as something to query live.

## Connection and accounting

Connect to the management node through the SSH alias or hostname issued for
your account. The agent needs non-interactive key authentication; it cannot
answer a password prompt. When the agent itself runs on an Octopus front end,
configure `ssh.host` as `localhost`.

Slurm accounting is enabled. Every user has a server-side `DefaultAccount`,
so most jobs should omit `attributes.account`. Users with several projects
can call `get_projects` and select one of their own associations. No real
account identifier is bundled here because it would belong to somebody else.

## Hardware and partitions

Each node has 192 x86_64 CPU cores, about 2.3 TB of usable memory, and eight
GPUs. The partition determines the GPU vendor:

| Partition | Nodes in pool | Accelerator | Recorded time limit |
|---|---:|---|---|
| `h200` | 3 | NVIDIA H200, 8/node | 8 hours |
| `h200-long` | 3 | NVIDIA H200, 8/node | unlimited |
| `mi300x` | 1 | AMD MI300X, 8/node | 8 hours |
| `mi300x-long` | 1 | AMD MI300X, 8/node | unlimited |

The `-long` names address the same hardware with a different time policy;
they are not separate capacity. A job may span up to three nodes on `h200` and
`h200-long`, and exactly one node on `mi300x` and `mi300x-long` (partition
`MaxNodes`, read live on 2026-12-02).

There is no cross-vendor execution layer. A CUDA build belongs on `h200` or
`h200-long`; a ROCm build belongs on `mi300x` or `mi300x-long`. Choose the
partition from the software stack, not merely from current idle capacity.

## Job resource shape

GPUs are requested as a job total with `--gpus=N`, scoped to the partition:

```text
#SBATCH --partition=h200
#SBATCH --gpus=2
```

The partition supplies the type; do not render `gpu:h200` or `gpu:mi300x` in
the request. A per-node GRES count is not used, because it would multiply the
total on a multi-node job.

- **GPU count.** Each node holds eight GPUs, so a job can have up to 8 on
  `mi300x*` and up to 24 on `h200*` (three nodes). The hub refuses more
  than 8 GPUs per node before submission; Slurm itself refuses
  `mi300x --gpus=9` as an unavailable node configuration. A partial JobSpec
  defaults to partition `h200` and one GPU.
- **CPU-only jobs.** An explicit `gpus: 0` is a valid CPU-only job on a GPU
  node, including across several nodes. Omitting `gpus` is different: it
  gives one GPU. Say `0` when the user wants no GPU.
- **Nodes.** `node_count` up to 3 is accepted on `h200` and `h200-long`; any
  value above 1 is refused on `mi300x` and `mi300x-long`.
- **Split across nodes.** With `--gpus=N` Slurm chooses how many GPUs land on
  each node, and the split can be uneven: `-N2 --gpus=3` was accepted. Do not
  assume an even share. Fewer GPUs than nodes (`0 < gpus < node_count`) is
  refused (`--gpus < -N`). Exact per-node placement is not available through
  the tools yet; it is a separate, rookery-wide proposal.
- **Per-GPU defaults.** On all four partitions every GPU brings 24 CPU cores
  (`DefCpuPerGPU=24`) and 289701 MB of memory (`DefMemPerGPU=289701`). A job
  that asks only for GPUs gets CPU and memory in that proportion.

A node offers 192 CPU cores and 2,317,610 MiB of memory. The non-long
partitions reject durations beyond eight hours before submission. These
limits come from the bundled inventory and the 2026-12-02 live check; refresh
them if administrators change the partitions.

## Measuring job resource use

Slurm accounting records memory, CPU time and GPU usage for each job step,
sampled every 30 seconds, so a peak shorter than that can be missed. Memory
and CPU come from the job's cgroup and cover every process the job started.

Where to read it:

- Per-step usage (`MaxRSS`, `TRESUsageInMax`) is stored on the step rows
  (`<id>.batch`, `<id>.extern`, `<id>.0`, ...) and is blank on the job-level
  row. `TotalCPU` appears on both.
- After the job: `sacct -j <id> -P --format=JobID,State,Elapsed,TotalCPU,MaxRSS,TRESUsageInMax`.
  While it runs: `sstat -j <id> --allsteps`.
- `TRESUsageInMax` carries the two GPU values, `gres/gpumem` and
  `gres/gpuutil`. They are measured differently per vendor, so they are not
  comparable across partitions:

| Value | H200 (NVIDIA) | MI300X (AMD) |
| --- | --- | --- |
| `gres/gpumem` | GPU memory held by the job's processes | video memory (VRAM) in use on the GPU |
| `gres/gpuutil` | streaming-multiprocessor utilisation, 0-100 | the no-data marker below |

`sacct` prints each value with a unit suffix (for example `M` or `K`). The
suffix is the only unit information, so read it rather than assuming bytes. A
`gres/gpuutil` of `4294967295` is the "no data" marker, not a utilisation;
never report it as one. MI300X jobs always carry it, so how busy an MI300X GPU
is must come from the device: `rocm-smi --showuse`, or
`amd-smi metric --usage --json` (field `gfx_activity`, a percentage). To keep
a record after the job ends, sample one of those from inside the job script.
On H200, `nvidia-smi` shows live utilisation and memory.

Any of these tools can be run against a running job from the login node with
`srun --overlap --jobid <id> <command>`.

## Modules and containers

Octopus uses Tcl environment-modules, not Lmod. Module contents and versions
change, so inspect them live rather than treating this dated inventory as an
installation promise:

- H200 work uses CUDA or NVIDIA HPC SDK; Open MPI is also recorded.
- MI300X work uses ROCm.
- Singularity and Go are vendor-neutral entries in the recorded tree.

Load the matching toolchain in the submitted script. A CUDA binary will not
become a ROCm binary by moving queues, or vice versa.

For a `JobSpec.container`, the shared Slurm backend selects GPU passthrough
from the partition: `--nv` on H200 and `--rocm` on MI300X. A container that
starts but sees no accelerator usually indicates a partition/toolchain or
passthrough mismatch.

## Storage

The recorded storage model is one shared Lustre filesystem rooted at
`/lustre`, with homes under `/lustre/home/<user>`. There is no recorded
node-local scratch tier. Inputs, outputs, and job scripts therefore remain
on the shared filesystem across both GPU pools.

## Monitoring and failures

Slurm accounting provides durable history through `sacct`; live wait reasons
come from `squeue`, current partition occupancy from `sinfo`, and drained
nodes from `sinfo -R`. Common signals are:

- `OUT_OF_MEMORY`: reduce memory use or request a larger valid resource
  share.
- `TIMEOUT`: reduce the run or move from an eight-hour partition to its
  matching `-long` partition.
- CUDA/ROCm library or device errors: confirm the submitted partition matches
  the workload's build.
- A container with no visible GPU: inspect the retained script and verify
  `--nv` versus `--rocm` follows the partition.
- Account or QOS rejection: query the user's real project associations and
  allocation rather than guessing another value. Two QOS exist, `normal` and
  `highusage`; which one applies follows the project's award.
- A start estimate far in the future, such as a year out on the MI300X node,
  is the queue's backfill estimate while the node is busy. It is not an
  error or a limit.

On 2026-12-02 one tiny H200 job and one tiny MI300X job ran through the hub:
submission with the account omitted, status, output, and one GPU each in
`sacct` (24 CPUs and 289701 MB, the per-GPU defaults). Each job saw exactly its
own GPU. On 2026-12-03 a two-node H200 job asking for two GPUs ran the same
way: Slurm placed one GPU on each node, and each node's task saw only its own.
Still unvalidated: vendor-specific container rendering.
