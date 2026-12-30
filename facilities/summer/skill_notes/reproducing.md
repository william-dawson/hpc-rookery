Record the queue, `nodes`/`ppn` reservation, rank count passed to `mpirun`,
`OMP_NUM_THREADS`, `pmem`, the loaded modules (`gcc/9.3.0 impi/20 mkl/20
python/3.12` for the verified stack) and the application revision. Keep the
user's CEA login, password file and absolute paths out of the notebook. The
cluster is reachable only through the CEA VPN, so a `live` or `lazy` run fails
when the VPN is down; `replay` still works from the cache.

[Summer TORQUE template and BigDFT build recipe](https://gitlab.com/l_sim/remote/computers/-/blob/main/computers/summer.yaml)
