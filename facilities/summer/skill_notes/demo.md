Confirm the CEA VPN is up, then check `get_resources` for the `standard`
queue and its limits. Render a five-minute job on `standard` with one node,
one process and `custom_attributes.ppn` set to `"4"` (the queue needed four
slots in the verified run), running `hostname`. Show the rendered script,
submit it after confirmation, and poll to a terminal state. The output
arrives as `<name>.o<sequence>` in `~/agent/jobs` only when the job ends.

This port is still awaiting live validation, so tell the user that this is
also the first check of the Rookery TORQUE backend, and report any
difference between the status Rookery shows and what `qstat -f` prints.
