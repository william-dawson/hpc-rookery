---
name: crux-configuring
description: Use when the user wants to set up, configure, or troubleshoot Crux (ALCF) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/crux.json file. Also use when crux tools fail with connection or embedding errors.
---

# Configuring Crux (ALCF)

Settings live in `~/.hpc-agent/crux.json` (the common directory
shared by every facility this plugin serves — one file per facility). The env
var `CRUX_HOST` overrides its host.

The file this facility needs:

```json
{
  "ssh": {
    "host": "crux"
  },
  "defaults": {
    "account": "<your-ALCF-project>"
  }
}
```

Vector (rather than keyword) docs search uses an OpenAI-compatible embeddings
endpoint, set for all facilities in `~/.hpc-agent/embedding.json`:

```json
{"embed_base_url": "https://host/v1", "embed_model": "model-name", "embed_api_key_name": "MY_EMBED_KEY"}
```

These are the only settings. `embed_api_key_name` is the *name* of the
environment variable holding the key; the key itself stays in the
environment. It is optional: without it, `HPC_AGENT_EMBED_API_KEY` is used if
set, and otherwise no key is sent (e.g. a local server). For a different
endpoint here, put the same object under `"embedding"` in
`crux.json`; it replaces the shared file as a whole.

## What must be true before it can connect

ALCF login asks for a one-time passcode from MobilePASS+ or a
hardware token, which non-interactive SSH cannot answer. Use
OpenSSH connection multiplexing: add a 'crux' block to
~/.ssh/config with HostName crux.alcf.anl.gov, your User, and
ControlMaster auto, ControlPath ~/.ssh/controlmasters/%C,
ControlPersist 30m (mkdir -p that directory, chmod 700), open the
master once with `ssh -MNf crux` entering your passcode, then set
ssh.host to that SAME alias — a bare hostname selects a different
control socket and re-prompts.
Running on a Crux access node instead? Use ssh.host=localhost.
Set defaults.account to one of your ALCF projects (see
sbank-list-allocations -r crux): every job needs #PBS -A. Never
copy a project from another user. CRUX_ACCOUNT overrides the
configured default.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/crux.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

   - **The recommended setup is a multiplexed SSH alias.** ALCF asks for a
     one-time passcode (MobilePASS+ app or hardware token) at every login,
     which a non-interactive SSH call can never answer — so the user
     authenticates once, interactively, and every later `ssh`/`rsync` reuses
     that connection.

     Have the user add a block to `~/.ssh/config` (substituting their ALCF
     username):

     ```
     Host crux
         HostName crux.alcf.anl.gov
         User <their-ALCF-username>
         ControlMaster auto
         ControlPath ~/.ssh/controlmasters/%C
         ControlPersist 30m
     ```

     then, after `mkdir -p ~/.ssh/controlmasters && chmod 700
     ~/.ssh/controlmasters`, open the master once:

     ```bash
     ssh -MNf crux        # they type their one-time passcode here
     ssh -O check crux    # Master running (pid=…)
     ```

     Set `"host"` to that **same alias**. A bare hostname, or a different
     user or port, selects a different control socket and re-prompts.
   - **Running on a Crux access node instead?** Use `"host": "localhost"`
     (direct local execution, no SSH at all).

**Never ask the user for their one-time passcode, and never try to script or
automate entering one.** The whole arrangement depends on the passcode being
typed by the person, once, in their own terminal.

**Also set `defaults.account`** — every job is billed to an ALCF project
(`#PBS -A` is mandatory), and `submit_job` refuses without one. Find the
user's projects with `get_projects(facility="crux")` once the connection
works, or ask them to run `sbank-list-allocations -r crux`. `CRUX_ACCOUNT`
overrides the file. Never reuse a project from an example or from another
user.

   - **Running the agent session directly on this facility's own
     front-end/login node** (not a personal laptop)? Use
     `"host": "localhost"` instead — no SSH key needed. Skip the
     verification step below for this case; there's nothing to probe.
   - Verify with: `ssh -o BatchMode=yes <host> 'echo ok'`. The server
     cannot answer a password prompt, so use key-based auth or a
     multiplexed connection. If you choose a password file instead
     (`computer.passfile`, needs `sshpass`), keep it readable only by you
     and verify with `hpc-doctor`. Not applicable for `"host": "localhost"`.
   - **Enable SSH multiplexing unless the user explicitly opts out.** This
     lets repeated agent operations reuse one authenticated connection rather
     than making the login node authenticate every call. Recommend an SSH
     alias and, after showing the exact change and receiving confirmation,
     add a narrowly scoped block to `~/.ssh/config` without overwriting any
     unrelated entries:
     ```sshconfig
     Host <alias>
       ControlMaster auto
       ControlPath ~/.ssh/controlmasters/%C
       ControlPersist 30m
     ```
     Create `~/.ssh/controlmasters` with mode `0700`, then open the initial
     master in the user's own terminal with `ssh -MNf <alias>`. Set
     `ssh.host` to that same alias. `ControlMaster no` is an intentional
     opt-out; do not add or change multiplexing settings when it is present.
2. **Embedding endpoint** (optional; keyword search works without it) — ask
   whether they have an OpenAI-compatible embeddings endpoint, its base URL,
   its model name, and the *name* of the variable holding the key. Never ask
   for the key itself: they set the variable themselves, then restart the
   client.
3. **Write the settings** (`mkdir -p ~/.hpc-agent` first if needed): SSH
   settings go in `~/.hpc-agent/crux.json`, the endpoint in
   `~/.hpc-agent/embedding.json`; then `chmod 600` them.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor crux
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   crux` also works.)

## Notes

- Settings files are read fresh on every tool call, so an edit (including
  switching `ssh.host` to/from `"localhost"`) applies immediately. A running
  server does not see later environment changes: after setting or changing a
  variable, restart the client.
- The first docs search builds the vector index under
  `~/.hpc-agent/docs_index/`, and rebuilds it when the endpoint, model or
  guide changes.
- Without a usable endpoint, docs search says why and falls back to BM25
  keyword search over the same content.
- **Codex** starts servers with a reduced environment. The plugin passes
  `HPC_AGENT_EMBED_API_KEY` through; for another variable name, add this to
  `~/.codex/config.toml`. It replaces the plugin's `hpc-docs` server, so it
  must be complete:
  ```toml
  [mcp_servers.hpc-docs]
  command = "uv"
  args = ["tool", "run", "--quiet", "--from", "git+https://github.com/william-dawson/hpc-rookery.git@main", "hpc-docs-mcp"]
  env_vars = ["MY_EMBED_KEY"]
  ```
