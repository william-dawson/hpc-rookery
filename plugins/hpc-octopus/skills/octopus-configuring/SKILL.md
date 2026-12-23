---
name: octopus-configuring
description: Use when the user wants to set up, configure, or troubleshoot Octopus (RIKEN R-CCS) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/octopus.json file. Also use when octopus tools fail with connection or embedding errors.
---

# Configuring Octopus (RIKEN R-CCS)

Settings live in `~/.hpc-agent/octopus.json` (the common directory
shared by every facility this plugin serves — one file per facility). The env
var `OCTOPUS_HOST` overrides its host.

The file this facility needs:

```json
{
  "ssh": {
    "host": "octopus"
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
`octopus.json`; it replaces the shared file as a whole.

## What must be true before it can connect

Octopus accepts non-interactive, key-based SSH; the MCP server cannot
answer a password prompt. Add an 'octopus' alias to ~/.ssh/config
using the management-node hostname and username issued to you by
the site, or set ssh.host to that user@host value directly.
No account is normally required in the config: Slurm applies the
user's DefaultAccount. If you belong to several projects and want
a persistent override, add defaults.account after get_projects has
shown the real account names; never copy another user's account.
Running on an Octopus front end? Use host=localhost instead.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/octopus.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

Octopus requires non-interactive key-based SSH to the management node. Use an
SSH alias or user@host issued for the user's own account; do not invent a
public hostname. If the agent runs on an Octopus front end, use
`"host": "localhost"`.

An account override is optional because Slurm supplies each user's
`DefaultAccount`. Only configure `defaults.account` after `get_projects` has
shown that user's real associations. Docs embeddings use the shared RIKEN
endpoint when a key is available and otherwise fall back to BM25.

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
   settings go in `~/.hpc-agent/octopus.json`, the endpoint in
   `~/.hpc-agent/embedding.json`; then `chmod 600` them.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor octopus
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   octopus` also works.)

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
