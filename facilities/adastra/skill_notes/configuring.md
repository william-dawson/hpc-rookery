Confirm password-based SSH to `adastra.cines.fr` and verify the host key.
In `~/.hpc-agent/adastra.json`, set `computer.user` to your CINES login and
`computer.passfile` to an absolute path readable only by you. Install
`sshpass` locally. If you connect through an SSH alias, use that alias for
`ssh.host` to retain your local jump-host settings. Run the doctor and use
`get_projects` to identify a base CINES project for submissions.
