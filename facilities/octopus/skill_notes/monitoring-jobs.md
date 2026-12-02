Octopus has Slurm accounting: `get_job_status` and recent history use `sacct`,
while queued jobs gain a live `squeue` wait reason. `get_resources` reports
partition occupancy, and `get_drained_nodes` reports unavailable nodes. A far
start estimate (for example a year out on the MI300X node) is the queue's
backfill estimate while the node is busy, not an error.

For failures, first compare partition and toolchain: CUDA belongs on `h200*`
and ROCm on `mi300x*`. `TIMEOUT` on a non-long partition points to its
matching `-long` queue; GPU-less containers should show `--nv` for H200 or
`--rocm` for MI300X in the retained script. `OUT_OF_MEMORY`: compare the
measured peak (below) with the request, then ask for more GPUs, since memory
scales with them. Raw `nvidia-smi`, `rocm-smi`, or job-step commands require
the remote-command preview and permission workflow.

## What a job used

Usage is recorded per job step, sampled every 30 s, so a shorter peak can be
missed.

- `MaxRSS` and `TRESUsageInMax` sit on the **step rows** (`<id>.batch`,
  `<id>.extern`, `<id>.0`, ...) and are blank on the job-level row;
  `TotalCPU` appears on both.
- After the job: `sacct -j <id> -P --format=JobID,State,Elapsed,TotalCPU,MaxRSS,TRESUsageInMax`.
  While it runs: `sstat -j <id> --allsteps`. `TRESUsageInMax` carries
  `gres/gpumem` and `gres/gpuutil`.
- `gres/gpuutil=4294967295` means *no data*. Never report it as a utilisation.
- Read the unit suffix `sacct` prints (`M`, `K`); do not assume bytes.

Run the vendor tool against a live job with
`srun --overlap --jobid <id> <command>` (remote-command workflow):

| Question | H200 (NVIDIA) | MI300X (AMD) |
| --- | --- | --- |
| GPU busy now | `nvidia-smi` | `rocm-smi --showuse`, or `amd-smi metric --usage --json` (`gfx_activity`) |
| GPU utilisation afterwards | `gres/gpuutil`, streaming-multiprocessor utilisation | not available from `sacct`; sample from inside the job script |
| GPU memory afterwards | `gres/gpumem`, process GPU memory | `gres/gpumem`, VRAM in use; not comparable with H200 |

A vendor tool run against the other vendor's job finds no device: check the
job's partition rather than concluding monitoring is broken. Low utilisation
on the right tool usually means a dataloader/CPU bottleneck or a job still in
setup. For what each field measures, `search_docs` "measuring job resource
use".
