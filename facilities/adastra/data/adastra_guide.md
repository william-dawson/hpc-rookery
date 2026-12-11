# Adastra at CINES

## Connecting and choosing a project

The public SSH endpoint is `adastra.cines.fr`. Verify the SSH host key before
configuring password authentication. Set the CINES login under `computer.user`
and a private password file under `computer.passfile`. A local SSH alias can
provide the jump host. The remote login may start in your personal home. Use
absolute project paths for inputs, outputs, and the job working directory.

Use `get_projects` for the base CINES project, then check allocation balances
and expiry with `myproject --state <project>`. Slurm accounts with hardware
suffixes are derived by the site from that base project.

## Selecting compute nodes

CINES routes jobs from the node constraint and resource request. Set the
Rookery alias in `attributes.queue_name` and let the facility emit the
constraint. Set `resources.gpus` per node and use `srun` for parallel steps.

| Rookery alias | Constraint | CPU cores per node | Memory per node | Slurm GPU devices per node |
| --- | --- | ---: | --- | ---: |
| `genoa` | `GENOA` | 192 | 768 GiB DDR5 | 0 |
| `mi250` | `MI250` | 64 | 256 GiB host RAM plus 512 GiB HBM2e | 8 |
| `mi300` | `MI300` | 96 | 512 GiB CPU/GPU-shared HBM3 | 4 |

An MI250X card has two GCDs and Slurm allocates them as separate devices with
64 GiB per GCD. Each MI300A combines 24 CPU cores and one GPU with 128 GiB of
shared memory. The shared GPU aliases use the same constraints and require
an explicit GPU count. For a dedicated node, request exclusive use.

The usual walltime ceiling is 24 hours, or 6 hours on HPDA. CINES assigns the
QoS. Check availability before submission and request a walltime that fits
the workload.

[Hardware and memory](https://dci.dci-gitlab.cines.fr/webextranet/architecture/index.html) · [Walltime and QoS](https://dci.dci-gitlab.cines.fr/webextranet/other/faq_and_known_issues.html)

## Monitoring jobs and finding output

Check pending reasons with `get_job_status` and account for a short Slurm
accounting delay before checking again. Slurm normally writes
`slurm-<job_id>.out` in the job's working directory. Check terminal state,
exit code, and output before treating a run as successful. For an
`update_job` call, supply the field you intend to change, such as duration.
Changing a queue alias requires submitting a job with the new constraint.

## Project storage

Use project Work for data across jobs and Scratch for larger temporary runs
or builds. Resolve the directory variables in your project session. CINES
documents these standard limits.

| Area | How to locate it | Space | Inodes | Usage |
| --- | --- | ---: | ---: | --- |
| Personal home | `$OWN_HOMEDIR` | 20 GiB | 30,000 | Small personal files |
| Project home | `$HOMEDIR` | 100 GiB | 300,000 | Project home and small shared setup |
| Project Work | `$WORKDIR` | 15 TiB | 250,000 | Data retained between jobs |
| Project Scratch | `$SCRATCHDIR` | 20 TiB | 1,000,000 | Temporary runs and builds, eligible for purge after 30 days |
| Project Store | `$STOREDIR` | 1.5 TiB | 9,000 | Archive bundles staged from a login node |

Check current space and inode usage with the site's quota commands before
starting a large build. Work and Scratch have no backups.

[CINES storage and quotas](https://dci.dci-gitlab.cines.fr/webextranet/data_storage_and_transfers/index.html)

## Building on Adastra

Load a supported Cray programming environment and choose the CPU and
accelerator targets for the intended compute nodes. Use
`craype-x86-trento` and `craype-accel-amd-gfx90a` for MI250X. Use
`craype-x86-genoa` and `craype-accel-amd-gfx942` for MI300A. For AMD GPU
builds, load a ROCm version compatible with the selected compiler and MPI.
Keep each toolchain in its own build and install prefixes, and reload the
same modules at runtime.

For applications that pass GPU buffers to MPI, check that the link uses
the matching Cray MPICH GPU transport and set
`MPICH_GPU_SUPPORT_ENABLED=1` at runtime. Run a small calculation under
the intended Slurm allocation to confirm device visibility and results.

[Adastra software stack](https://dci.dci-gitlab.cines.fr/webextranet/software_stack/libraries/index.html)

### Example: native BigDFT

The RemoteComputer catalog records Genoa, MI250X and MI300A build and
execution profiles. Keep local module paths and project settings in
private overrides. Source `bin/bigdftvars.sh` from the selected install
prefix before launching the application. For oneMath on AMD, use a Unified
Runtime HIP adapter and loader compatible with ROCm and the SYCL compiler.
Use `sycl-ls` in the allocation to check that SYCL sees the GPU. Kokkos HIP
uses the ROCm runtime directly.

[Adastra BigDFT profiles](https://gitlab.com/l_sim/remote/computers/-/blob/main/computers/adastra.yaml) · [Build and launch guide](https://gitlab.com/l_sim/remote/computers/-/blob/main/docs/hpc_workflows.rst)
