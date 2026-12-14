- `get_facility(facility="{{SLUG}}")` returns the recorded facts. Values
  marked `UNCONFIRMED` (cores and memory per node, walltime ceilings,
  storage) still need a live check; do not quote them as limits.
- `get_resources` reports every queue from `qstat -Qf`, with its job counts
  and its `resources_max.*`, `resources_min.*` and `resources_default.*`
  limits. Use it for queue names and walltime ceilings.
- `get_drained_nodes` reads `pbsnodes -l`.
- `get_projects` is not supported: TORQUE has no project listing here.
- For the node shape, `pbsnodes -a` (through the remote-command skill)
  shows `np` (slots) and `properties` for every node.
- The BigDFT RemoteComputer catalog record `summer` holds the TORQUE
  template, the verified module stack and the native CPU build recipe
  (`bigdft_devel_cpu` on the `frontend` platform).
