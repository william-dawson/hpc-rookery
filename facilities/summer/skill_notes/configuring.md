   - **Connect the CEA VPN first.** The login host `summer.intra.cea.fr`
     exists only on the CEA intranet. A timeout or "could not resolve
     hostname" almost always means the VPN is down, not that the settings
     are wrong.
   - **Use an SSH alias named `summer`.** Ask the user whether one already
     exists in `~/.ssh/config`. If not, propose a block with
     `HostName summer.intra.cea.fr` and their CEA login as `User`, show it,
     and add it only after they confirm. Keep `"ssh": {"host": "summer"}` in
     `~/.hpc-agent/{{CONFIG_STEM}}.json`; never write the login itself into
     this repository or into examples.
   - **Key or password.** With a key, nothing more is needed. With a
     password, set `"computer": {"passfile": "<absolute path>"}` (not
     `ssh.passfile`, which is ignored), keep that file mode `0600`, and
     install `sshpass` locally. Ask the user to run `ssh summer hostname`
     interactively once so the host key is recorded.
   - **No account setting.** The verified TORQUE template carries no `-A`
     line, so no `defaults.account` is needed. `get_projects` reports that
     this scheduler has no project listing; that is expected.
   - `hpc-doctor {{SLUG}}` reads `!` for embedding: no endpoint is
     configured, so docs search uses keyword matching. Its scheduler line
     checks the TORQUE client commands and that `qstat -Q` answers.
