---
name: rikyu-submitting-jobs
description: Use when the user wants to run, submit, or launch a job on RIKYU (RIKEN AI4S / GB200). Covers partition/queue selection, JobSpec construction, submission, and known gotchas specific to this facility.
user-invocable: true
---

# Submitting jobs on RIKYU (RIKEN AI4S / GB200)

Every tool call in this skill uses `facility="rikyu"`.

## Workflow

1. **Pick a GPU count first** — RIKYU has a single `gpu` partition; you
   don't choose a partition per GPU count, you request the total GPUs for
   the job and Slurm places it. Use `get_facility(facility="rikyu")` for
   the exact rule: **1, 2, or 3 GPUs, or any multiple of 4** (1-4 fit on
   one node; N GPUs above that span N/4 whole nodes at 4 GPUs/node). There
   is no fixed maximum — Slurm enforces the partition's current limit.
   Each GPU brings 32 CPU cores (a whole 4-GPU node gets all 144) and
   ~400GB combined memory — ask for more GPUs to get more of both, don't
   try to raise `--mem` independently. A CPU-only job still requests GPUs:
   `gpus = 4 x nodes`. `submit_job` rejects any other count with a clear error
   before it ever reaches Slurm.
2. **Stage any needed files** with `fs_upload(facility="rikyu", ...)` /
   `fs_mkdir(facility="rikyu", ...)` (paths are relative to the home
   directory unless absolute).
3. **Submit with a JobSpec** via `submit_job(facility="rikyu", spec=...)`.
   Example (2-GPU job, single node — leave `node_count` at its default so
   Slurm derives placement from `gpus`):
   ```json
   {
     "name": "train-vit",
     "executable": "module load nvhpc-hpcx && mpirun -np 2 python train.py",
     "directory": "/data1/<group>/<user>/agent/work/train-vit",
     "resources": {"gpus": 2, "processes_per_node": 2},
     "attributes": {"duration": "12:00:00", "queue_name": "gpu"}
   }
   ```
   Leave `attributes.queue_name` blank if you like — RIKYU's only
   partition, `gpu`, is filled in automatically.
4. **Verify**: `get_job_status(facility="rikyu", job_id=...)` right after
   submission. `queued` with a `message` explains any wait. Once it runs, read
   `<workdir>/slurm-<job_id>.out` with `fs_tail` — take `workdir` from the
   status record rather than assuming `$HOME`.

## Work lives in the group area, not home

Stage source trees, inputs, run directories and outputs, and set
`spec.directory`, under

`/data1/<group>/<user>/agent/work/<name>/`

`<group>` is the `rkp*` project group you charge (`get_projects`, or
`id -Gn`) and `<user>` is the login name; create the directory with
`fs_mkdir` first. Home is a 50 GB project quota that
cannot be raised, and a run directory or two plus a container cache fills
it — live, one account had 28 GB of `~/agent/work` and 9 GB of
`~/.apptainer/cache`. Point container caches at the group area too
(`APPTAINER_CACHEDIR=/data1/<group>/<user>/.apptainer_cache`). Check usage
with `lfs quota -h -p $(lfs project -d $HOME | awk '{print $1}') /home`.

## MPI launch: use mpirun, not srun

Verified live: `srun` fails to launch MPI ranks on RIKYU — `MPI_Init`
aborts with an internal-runtime failure, even though `srun --mpi=list`
shows `pmi2`/`pmix` plugins registered. Launch MPI programs with `mpirun`
instead, after loading an MPI-capable module (`nvhpc-hpcx` or
`nvhpc-hpcx-cuda13`, not `nvhpc-nompi`):
`module load nvhpc-hpcx && mpirun -np <n> ./a.out`.

**Set `resources.processes_per_node` to match your rank count** — `mpirun`
reads available task slots from the Slurm allocation, and a job that only
requests GPUs without also setting `processes_per_node` gets just 1 slot,
so `mpirun -np 2` (or more) fails with "not enough slots" before it even
starts. This is unrelated to the `srun` issue above; both single-node and
real multi-node `mpirun` launches work correctly once slots are sized
right — verified live with a real 2-node, 8-rank job (`gpus: 8,
processes_per_node: 4`), no hostfile or extra setup needed. (`srun` itself
is still fine for non-MPI use — interactive `salloc`/`srun --pty`, or
attaching to a running job with `srun --overlap --jobid <id>` for
diagnostics like `nvidia-smi`; the failure is specifically MPI rank
bootstrap.)

## Profiling MPI GPU binaries: profile one rank under `mpirun -n 1`

An MPI-linked binary invoked directly under `nsys`/`ncu` fails at
`MPI_Init` (or otherwise yields an invalid profile). Make the profiler
the top-level command under a one-rank `mpirun`:

```sh
export NSYS_DISABLE_SYMBOL_DOWNLOAD=1
mpirun -n 1 nsys profile --trace=cuda --sample=none --cpuctxsw=none \
  --force-overwrite true -o profile ./binary < input
nsys stats --report cuda_gpu_kern_sum --force-export true profile.nsys-rep
```

Measured facts (RIKYU HPCX/PRTE stack, 2026-09-03 and 2026-09-08):

- Dropping `--sample=none --cpuctxsw=none`, or tracing `mpi`/`nvtx`/`osrt`,
  hangs the launch: the job sits at 0% GPU utilization with
  `mpirun`/`prterun`/`nsys` alive but no target process and an
  `nsys-launcher` in `<defunct>` state. CPU sampling needs perf-event
  permissions these compute nodes don't grant. Not a timeout — it never
  resolves itself.
- `NSYS_DISABLE_SYMBOL_DOWNLOAD=1` must be exported on its own line:
  compute nodes have no outbound internet, and the symbol-download attempt
  otherwise blocks at "Generating ... qdstrm" until walltime kills the job
  — the profiled run itself already completed successfully at that point.
- For `ncu`, filter by kernel name (`ncu -k regex:<substring>
  --launch-count N --set full --clock-control none -f -o rep ./binary`),
  not NVTX ranges — ranges compiled out of the binary make ncu silently
  profile nothing (`==WARNING== No kernels were profiled`, no report
  written). And don't quote `--set full`'s `Duration` as a kernel time —
  replay plus instrumentation inflate it (measured >9x on a ~1.9 ms
  kernel); take absolute times from `nsys`'s `cuda_gpu_kern_sum` instead.
- A single-GPU profiling run doesn't need the per-rank GPU-binding
  wrapper: export `CUDA_VISIBLE_DEVICES=0` and keep the profiler as the
  top-level command under `mpirun -n 1`, not wrapped a layer deeper.

### compute-sanitizer follows the same rule, plus two flags

`compute-sanitizer` is a launcher like `nsys`: put it under `mpirun -n 1`,
never around `mpirun` and never on its own. Verified 2026-11-28 on an
HPC-X-linked binary (`nvhpc-hpcx/26.3`):

```sh
mpirun -n 1 --bind-to none -x LD_LIBRARY_PATH -x OMP_NUM_THREADS \
  compute-sanitizer --print-limit 5 --report-api-errors no --show-backtrace device \
  ./binary <args> 2>&1 | head -80
```

- Run bare (`compute-sanitizer ./binary`), the binary dies in
  `MPI_Init_thread` ("opal_init:startup:internal-failure") and the tool
  reports only "Target application terminated before first instrumented
  API call" — it looks like a sanitizer problem and is a launch problem.
- Without `--report-api-errors no`, the first screens are filled with
  `CUDA_ERROR_INVALID_CONTEXT` from UCX probing CUDA during `MPI_Init`
  (`uct_cuda_copy_md_open`, `ucp_proto_rndv_*`). They are harmless and
  push the real kernel report past any `head`; the flag keeps the output
  to device-side memory errors.
- `--show-backtrace device` keeps each report to the faulting kernel and
  source line (`file.h:NNN`; a plain `nvc++` Release build was enough to
  get the line); `--print-limit` stops after the first few identical reports.
  Use a small input — the run is 10-100x slower than normal.

## NCCL / GPU collectives — quick fixes

Bind every GPU job's ranks to cores on their own GPU's socket. GPUs 0-1 sit on
socket 0 (cores 0-71), GPUs 2-3 on socket 1 (72-143), so map two ranks per
socket in local-rank order. Then pick by what the job leans on:

```sh
# Host-staged MPI is key (or NCCL with one host thread per rank): pin to socket cores
mpirun -n <np> --map-by ppr:2:numa:PE=36 --bind-to core ./app

# NCCL across nodes is key and the app pins OpenMP threads: same, plus
mpirun -n <np> --map-by ppr:2:numa:PE=<threads> --bind-to core \
       -x NCCL_IGNORE_CPU_AFFINITY=1 ./app

# NCCL only, host side does not matter: NUMA binding also works
mpirun -n <np> --map-by ppr:2:numa --bind-to numa ./app
```

Measured 2026-12-22, 8-16 GPUs over 2-4 nodes, `nvhpc-hpcx-cuda13/26.5`
(SALMON, MHDTurbulence, GENESIS, PETSc, and a 9.5 MB `MPI_Allreduce`
reproducer: same median under core and NUMA binding, p90 5.4-5.9 ms vs
3.0-3.1 ms in half the NUMA runs):

| launch | NCCL across nodes | host-staged MPI |
|---|---|---|
| bare `mpirun` | 19-100x slow | mixed (MPI_Allreduce: device buffers faster, managed slower; SALMON 15% slower) |
| `ppr:2:numa:PE=32 --bind-to core` | fast | best or tied in every code |
| `ppr:2:numa --bind-to numa` | fast | same median, heavier tail (SALMON MPI sum 2-3x, GENESIS outliers; PETSc unaffected) |
| `--map-by numa` | fast | 2-4% slower (ranks 1-2 on the wrong socket) |

- **NCCL collective ~100x slow across nodes (15 ms instead of 0.13 ms for
  9.5 MB), result correct; within a node fine:** the thread that calls
  `ncclCommInitRank` is bound to one core, and NCCL's network proxy thread
  inherits that affinity. Two ways in: a bare `mpirun` on `26.5`/`26.9`
  (Open MPI 5 binds each rank to one core; `26.3`'s Open MPI 4 leaves them
  unbound), or pinned OpenMP threads (`OMP_PROC_BIND`/`OMP_PLACES`) on any
  module, even with `PE=36`. Check `--report-bindings`; fix with a launch
  above, or `-x NCCL_IGNORE_CPU_AFFINITY=1`.
- **Device-buffer `MPI_Send`/`MPI_Sendrecv` across nodes aborts
  (`MPI_ERR_OTHER`, UCX `mca_pml_ucx_send_nbr failed: -16, Request
  canceled`) or hangs:** the GPU was selected after `MPI_Init`. Call
  `cudaSetDevice` (or set `CUDA_VISIBLE_DEVICES` in a wrapper) before it.
  All three modules.
- **`"Duplicate GPU detected"` / `ncclInvalidUsage` from
  `ncclCommInitRank`:** more than one rank per GPU in one communicator
  (MPS or not). On NCCL ≥ 2.30, enable multi-rank-per-GPU — verified
  working at 2 ranks/GPU on RIKYU (NCCL 2.31.2 via
  `nvhpc-hpcx-cuda13/26.9`):

  ```sh
  export NCCL_MULTI_RANK_GPU_ENABLE=1   # NCCL >= 2.30, off by default
  export NCCL_MAX_CTAS=4                # cap collective SM use (defaults fit ~2 ranks/GPU; retune for more)
  export NCCL_NVLS_ENABLE=0             # NVLS is unavailable to duplicate-GPU ranks
  ```

  If it hangs (SM residency deadlock): `NCCL_NET_GDR_LEVEL=LOC` —
  diagnostics only, costs performance. On NCCL ≤ 2.29 use the fallback:
  one communicator per GPU — reduce co-tenants into that rank, collective
  over one rank per GPU, broadcast back.
- **Inter-node CUDA sends die with "cannot find remote protocol … from
  cuda/GPU" / `ucp_ep_create failed`:** a per-rank `UCX_NET_DEVICES=mlx5_<i>:1`
  is set (a GB200 tuning-guide recipe). Unset it; rank binding covers NCCL's
  NIC selection.

MPI-IO, MPS-launch, GPU-slot and `processes_per_node` gotchas: see the MPI
launch section above.

## RIKYU conventions

- **Time limits**: max 96h regardless of GPU count; confirm the current
  default with `get_facility` if the user omits `duration`. Format
  `HH:MM:SS` or `D-HH:MM:SS`.
- **Modules** (put `module load …` at the start of `executable`): `nvhpc`
  standard; `nvhpc-hpcx` (or `nvhpc-hpcx-cuda13`) for multi-node MPI over
  InfiniBand; `nvhpc-nompi` when the user manages MPI; `nvhpc-byo-compiler`
  to use the system GCC instead.
- **Spack** provides prebuilt applications (not compilers) —
  `. /shared/software/spack-1.2.0/share/spack/setup-env.sh && spack load
  <package>` before running, e.g. `quantum-espresso`, `gromacs`, `lammps`.
  Loading a Spack package does not request GPUs by itself — the JobSpec's
  `gpus` still has to ask for them.
- **Architecture is aarch64** (Grace CPUs, B200 GPUs). x86_64 binaries,
  containers, and Python wheels will not run — check before suggesting pip
  installs of compiled packages.
- **Node-local scratch**: `/tmp` on the compute node, 1.5TB per requested
  GPU, xfs, auto-deleted when the job ends. Stage datasets/checkpoints
  there for I/O-heavy work and copy results back to the group area
  (`/data1/<group>`) before the script exits.
- **Interactive sessions**: `salloc`/`srun --pty` hold allocations open —
  use `run_command_on_cluster` only for short non-interactive checks;
  prefer batch jobs.

## RIKYU-specific don'ts

- Don't launch MPI ranks with `srun` — `MPI_Init` fails; use `mpirun` instead.
- Don't submit an MPI job without setting `resources.processes_per_node` —
  `mpirun` will fail with "not enough slots" even though the job runs fine.

## Always set the project account

Put `"account": "<project>"` in `attributes` on every job. RIKYU rejects a
job from a multi-project user that omits it:

> `[AI4S] You belong to multiple projects, so the project to be charged
> must be specified explicitly.`

It is optional only for someone in exactly one project, and harmless there,
so set it unconditionally instead of deciding. `get_projects(facility="rikyu")`
lists the user's projects (the `rkp*` groups); if they have several and
haven't said which to charge, ask rather than picking one — it is a billing
decision at 300 yen/GPU-hour. `RIKYU_ACCOUNT` or `defaults.account` in
`~/.hpc-agent/rikyu.json` supplies it automatically when set.

## Universal rules (apply on every facility, not just this one)

- `submit_job(facility="rikyu", spec=spec)` — **show the user the spec
  (or a plain-language description of it) before submitting, unless
  they've explicitly said to just run it.** No exceptions for this call.
- The returned `{"job_id": ..., "script_path": ...}` — the rendered script
  is kept on the cluster; `fs_view(facility="rikyu", path=script_path)`
  to inspect exactly what was submitted.
- If a partition/queue/GPU choice isn't given or obvious, check
  `get_resources(facility="rikyu")` (live occupancy) and
  `get_facility(facility="rikyu")` (static limits) — don't guess.
- Don't run heavy computation on the login node — submit a job instead.
- **Where work goes.** This facility's agent work area is

  `/data1/<group>/<user>/agent/work/`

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
  use `search_docs(facility="rikyu", query=...)` on the `hpc-docs`
  server. It searches a bundled guide, not a live site — never invent a URL
  to send the user to.
- Don't call `cancel_job` without confirming with the user first.
