# Adastra at CINES

## Connecting

Adastra's public login endpoint is `adastra.cines.fr`. CINES uses password authentication. Verify the SSH host key interactively before configuring Rookery. The login directory of a noninteractive session can differ from an interactive project directory. Use explicit project paths when staging data or selecting a working directory.

## Selecting compute nodes

CINES routes jobs by node constraint and requested resources. Do not pass an explicit Slurm partition flag. Use `genoa` with `GENOA` for CPU work, `mi250` with `MI250` for AMD MI250X and `mi300` with `MI300` for AMD MI300A. Their shared partitions use the same constraint. MI300A exposes four Slurm GPUs per full node. MI250X exposes eight graphics compute dies per full node. Both shared GPU partitions need a per-node GPU request. Use `srun` to launch parallel steps and choose binding to match the job's rank and thread layout. Obtain the charge account before submitting.

## Building for MI300A

Load the supported Cray programming environment, the `craype-x86-genoa` host target and `craype-accel-amd-gfx942` GPU target. Use the site module list to match the ROCm and compiler versions. For GPU-aware MPI, use the matching Cray MPICH transport libraries and enable `MPICH_GPU_SUPPORT_ENABLED` when the application passes GPU buffers. Check the CINES guide before using managed memory.

## Storage and project accounting

Use project WORK or SCRATCH for builds and job data. Confirm the full project paths and current quotas on the cluster. Slurm reports job status and accounting. CINES also documents `myproject` for project allocation balances. Module and queue availability can change, so query the live facility when preparing a run.
