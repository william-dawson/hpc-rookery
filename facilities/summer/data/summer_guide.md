# Summer at CEA

Summer is a CPU cluster on the CEA intranet, scheduled by TORQUE. This guide
records what has been observed on the machine through the BigDFT
RemoteComputer catalog. Entries marked unconfirmed still need a live check.

## Validation status

The Rookery port of Summer has not yet run against the live machine. Outside
Rookery, a TORQUE job reserved four slots in the `standard` queue, ran a
BigDFT H2 calculation on two MPI ranks and produced the expected energy.
Multi-node runs and the placement of ranks and OpenMP threads across nodes
have not been checked. Treat a first multi-node job as a test.

## Connecting

The login host is `summer.intra.cea.fr`. It resolves and answers only inside
the CEA network, so connect the CEA VPN before any call. Define a `summer`
alias in your SSH configuration with your CEA login and that host name, then
set `ssh.host` to `summer`. With password authentication, point
`computer.passfile` at a private local password file and install `sshpass`.
When a call fails to connect, check the VPN first.

## Requesting resources

TORQUE takes the shape of a job from `-l` directives. Rookery renders them
from the job spec:

| Spec field | TORQUE directive |
| --- | --- |
| `queue_name` | `#PBS -q <queue>`, default `standard` |
| `node_count` and slots per node | `#PBS -l nodes=<N>:ppn=<slots>` |
| `duration` | `#PBS -l walltime=HH:MM:SS` |
| `memory` (per node) or `custom_attributes.pmem` | `#PBS -l pmem=<size>` per process |
| `account`, if set | `#PBS -A <account>` |

`ppn` is a slot count on each node. It must cover every rank on the node and
every OpenMP thread of those ranks. Rookery sets it to processes per node
times `cpu_cores_per_process`. To reserve more slots than you launch ranks,
set `custom_attributes.ppn`. The verified smoke job reserved four slots and
started two ranks.

The `standard` queue required at least four slots per job. Rookery rejects a
smaller request on that queue. Read the other limits for each queue
(walltime, node counts, minimum and default resources) from `get_resources`,
which reports `qstat -Qf`. Queue names other than `standard` are not
documented here.

Summer has no known GPU nodes, and no exclusive-node or reservation syntax
has been checked, so those spec fields are refused.

Cores per node and memory per node are unconfirmed. An older catalog
notebook assumed 16 cores per node. Check the `np` value of the nodes with
`pbsnodes -a` before planning a full-node job.

## Launching MPI and OpenMP

The verified software stack is GCC 9.3.0 with Intel MPI 2020 and MKL 2020,
loaded after `module purge` with `module load gcc/9.3.0 impi/20 mkl/20
python/3.12`. Intel MPI's `mpif90` wraps GNU Fortran. Launch with
`mpirun -np <ranks>`; choose the rank count independently of the `ppn`
reservation. Export `OMP_NUM_THREADS` in the job environment for threaded
codes.

`$PBS_NODEFILE` lists each allocated host once per reserved slot. When `ppn`
includes OpenMP threads, a plain `mpirun -np` fills the first host's entries
before moving to the next. For a multi-node hybrid job, pass Intel MPI an
explicit ranks-per-node value (`-ppn`), or build a machine file that repeats
each host once per rank. Neither form has been verified on Summer yet.

The login node is Scientific Linux 7.9 with system CMake 2.8.12.2. Put newer
CMake and Automake tools first on `PATH` for current builds. The site
`python/3.12` module provides NumPy, SciPy and Matplotlib.

## Working directory and output

Rookery writes each script under `~/agent/jobs` and runs `qsub` there. A job
with no `directory` starts in `$PBS_O_WORKDIR`, which is that directory. With
the default `-j oe`, TORQUE merges stderr into stdout and copies
`<name>.o<sequence>` to the submission directory when the job ends, not
while it runs. Set `directory` to an absolute path for real work.

## Monitoring

`get_job_status` reads `qstat -f`. TORQUE lists a finished job in state `C`
only for the server's `keep_completed` window. After that, Rookery looks for
the job's default output file in `~/agent/jobs` and reports the job as
completed without an exit status. A negative exit status is a TORQUE failure
while starting or running the job; a value above 256 is a signal
(value - 256). `get_recent_statuses` covers only jobs TORQUE still lists.

## Storage

Home and scratch paths, quotas and purge rules are unconfirmed. Check them
in the CEA site documentation before staging large data.
