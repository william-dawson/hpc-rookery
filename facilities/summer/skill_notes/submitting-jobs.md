Summer runs TORQUE. This port has not yet completed a live Rookery job:
show the rendered script and treat the first submissions as tests. A direct
two-rank job on the `standard` queue has run outside Rookery.

## How a spec becomes TORQUE directives

- `queue_name` → `#PBS -q`. Left blank, it becomes `standard`, the only queue
  used so far. Other names must come from `get_resources` (`qstat -Qf`).
- `node_count` and slots → `#PBS -l nodes=<N>:ppn=<slots>`. `ppn` counts
  slots **per node**, and those slots cover every rank and every OpenMP
  thread on that node: Rookery sets `ppn = processes_per_node ×
  cpu_cores_per_process`. Set `custom_attributes.ppn` to reserve more slots
  than you launch ranks.
- `duration` → `#PBS -l walltime=HH:MM:SS`.
- `memory` (bytes per node) → `#PBS -l pmem=<size>`, divided evenly over the
  node's slots. Set `custom_attributes.pmem` (for example `"2gb"`) to give the
  per-process value directly. The catalog template always sets `pmem`;
  whether TORQUE on Summer requires it is unconfirmed, so set one of the two
  when the default is too small.
- `account`, if given → `#PBS -A`. None is known to be needed.
- GPUs, `exclusive_node_use`, `reservation_id` and `stdin_path` are refused:
  no GPU nodes are known and the syntax for the others is unverified.

**The `standard` queue needed at least four slots per job.** Rookery refuses
a smaller request there. For a one- or two-rank test, keep the ranks you
need and set `custom_attributes.ppn` to `"4"`, exactly like the verified H2
job (four slots reserved, `mpirun -np 2`).

## Software and launch

```text
module purge
module load gcc/9.3.0 impi/20 mkl/20 python/3.12
```

Put this in `pre_launch`. Launch MPI with `mpirun -np <ranks>`, choosing the
rank count separately from `ppn`. For threaded codes, set `OMP_NUM_THREADS`
in `spec.environment`. BigDFT jobs that report a Futile aligned-allocation
fallback should also set `FUTILE_PROFILING_DEPTH=-1` when the requested
alignment matters.

**Multi-node placement is unverified.** `$PBS_NODEFILE` repeats each host
once per slot, so when `ppn` includes OpenMP threads a bare `mpirun -np`
packs ranks onto the first host. On more than one node, add Intel MPI's
`-ppn <ranks per node>` or build a machine file that lists each host once per
rank. Check the placement on the first such job (for example print
`hostname` from every rank) before running real work.

## Example: the smallest verified shape

```json
{
  "name": "h2-test",
  "executable": "mpirun",
  "arguments": ["-np", "2", "./run.sh"],
  "pre_launch": "module purge && module load gcc/9.3.0 impi/20 mkl/20 python/3.12",
  "directory": "/path/to/run",
  "resources": {"node_count": 1, "processes_per_node": 2},
  "attributes": {
    "queue_name": "standard",
    "duration": "00:10:00",
    "custom_attributes": {"ppn": "4"}
  }
}
```

`/path/to/run` is a placeholder: storage paths on Summer are not documented
here, so use an absolute directory the user names. With no `directory`, the
job runs in `~/agent/jobs`, where Rookery submits it.
