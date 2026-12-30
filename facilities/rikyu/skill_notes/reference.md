RIKYU has been in **production since October 2026**. Answer from the
bundled guide and live tools first; for anything they don't cover, the
official user guide is https://docs.r-ccs.riken.jp/rikyu/en/.

### Orientation facts (fallback only — prefer the tools)

- Nodes are **NVIDIA GB200 NVL4**: aarch64 Grace CPUs + B200 GPUs, 4 GPUs
  per node, ~400 nodes.
- A single `gpu` partition. A job takes **1, 2, or 3 GPUs, or any multiple
  of 4** (`--gpus=N`; no fixed maximum, Slurm enforces the partition
  limit). CPU/memory follow the count: 32 cores and ~400 GB per GPU on a
  partial node, all 144 cores and ~1,600 GB on a whole node. Even a CPU-only
  job must request GPUs (`--gpus=4N` for N nodes).
- Max wall time **96 h** regardless of GPU count.
- Storage: `/home/<user>` (plan for 5 GB: quota errors have been hit far
  below the documented 50 GB), group area `/data1/<group>` (1 TB,
  PI-adjustable up to 100 TB in the portal), and node-local `/tmp` (1.5 TB
  per requested GPU, wiped when the job ends). **Nothing is backed up.**
- x86_64 binaries, containers, and Python wheels will not run — the whole
  machine is aarch64.

### Getting help

If neither the guide nor the tools answer it, point the user at RIKYU
support: the R-CCS ticket service (https://support.r-ccs.riken.jp/), or
`rikyu-support [at] r-ccs.zendesk.com`. Support hours are 9:00-17:00 on
weekdays, excluding RIKEN holidays.
