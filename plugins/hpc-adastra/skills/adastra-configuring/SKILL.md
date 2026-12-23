---
name: adastra-configuring
description: Use when the user wants to set up, configure, or troubleshoot Adastra (CINES) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/adastra.json file. Also use when adastra tools fail with connection or embedding errors.
---

# Configuring Adastra (CINES)

Settings live in `~/.hpc-agent/adastra.json` (the common directory
shared by every facility this plugin serves — one file per facility). The env
var `ADASTRA_HOST` overrides its host.

The file this facility needs:

```json
{
  "ssh": {
    "host": "adastra.cines.fr"
  },
  "computer": {
    "user": "<CINES login>",
    "passfile": "<absolute path to your private password file>"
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
`adastra.json`; it replaces the shared file as a whole.

## What must be true before it can connect

CINES requires password authentication. Confirm an interactive SSH login and the server host key first. Set computer.user to your CINES login, set computer.passfile to a private password file, and install sshpass locally. Job submissions require an account from get_projects, supplied in attributes.account or defaults.account.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/adastra.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

Confirm password-based SSH to `adastra.cines.fr` and verify the host key.
In `~/.hpc-agent/adastra.json`, set `computer.user` to your CINES login and
`computer.passfile` to an absolute path readable only by you. Install
`sshpass` locally. If you connect through an SSH alias, use that alias for
`ssh.host` to retain your local jump-host settings. Run the doctor and use
`get_projects` to identify a base CINES project for submissions.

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
   settings go in `~/.hpc-agent/adastra.json`, the endpoint in
   `~/.hpc-agent/embedding.json`; then `chmod 600` them.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor adastra
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   adastra` also works.)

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
