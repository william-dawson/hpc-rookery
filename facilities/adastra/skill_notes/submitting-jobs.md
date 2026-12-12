Set `queue_name` to `genoa` for CPU, `mi250` for MI250X, or `mi300` for
MI300A. Rookery renders the matching node constraint and CINES selects the
partition. The base CINES project from `get_projects` goes in `attributes.account`.
For a partial-node GPU job, use `mi250-shared` or `mi300-shared` with an explicit
per-node GPU count. Slurm counts eight MI250X GCDs or four MI300A devices per
full node. Set `exclusive_node_use` for a dedicated node.

Use `srun` for parallel work. Set `spec.directory` to an absolute project path
for jobs that need project data. The standard job ceiling is 24 hours, with
a 6-hour ceiling on HPDA. Use a walltime appropriate to the run.
