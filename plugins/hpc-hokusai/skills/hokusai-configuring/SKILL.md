---
name: hokusai-configuring
description: Use when the user wants to set up, configure, or troubleshoot HOKUSAI BigWaterfall2 (HBW2) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/hokusai.json file. Also use when hokusai tools fail with connection or embedding errors.
---

# Configuring HOKUSAI BigWaterfall2 (HBW2)

Settings live in `~/.hpc-agent/hokusai.json` (the common directory
shared by every facility this plugin serves — one file per facility). The env
var `HOKUSAI_HOST` overrides its host.

The file this facility needs:

```json
{
  "ssh": {
    "host": "hokusai"
  },
  "defaults": {
    "account": "RB99999"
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
`hokusai.json`; it replaces the shared file as a whole.

## What must be true before it can connect

HBW2 accepts key-based SSH only — there are no password prompts.
Register your public key at https://hokusai.riken.jp/hbw2/ before the
first login, then either add a 'hokusai' alias to ~/.ssh/config
pointing at hokusai.riken.jp, or set ssh.host to user@hokusai.riken.jp.
Set defaults.account to the project to bill: every HBW2 job requires
one (RIKEN IDs start RB, HPCI-derived ones start HP).
Running on an HBW2 front-end node instead of a laptop? Use
"host": "localhost" and no SSH key is needed at all.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/hokusai.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

   - An alias in `~/.ssh/config` (recommended) → `"host": "<alias>"`,
     pointing at `hokusai.riken.jp`.
   - **Key-based auth is the only way onto HBW2** — there are no password
     prompts. If the key isn't registered yet, register the public key
     through the HBW2 portal at `https://hokusai.riken.jp/hbw2/` before the
     first login.

**Also set `defaults.account`** — this facility needs a second key that
most don't:

```json
{
  "ssh": { "host": "hokusai" },
  "defaults": { "account": "RB99999" }
}
```

**Every HBW2 job must be billed to a project**, so set this (or pass an
account per job) or submissions will error with a message telling you to.
RIKEN project IDs start `RB`; HPCI-derived ones start `HP`. Use
`get_projects(facility="hokusai")` to see which accounts you may charge.
`HOKUSAI_ACCOUNT` overrides the file. A legacy top-level `"account"`
key (from an older config example) is still honored if `defaults.account`
is absent, so an existing config keeps working unchanged.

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
   settings go in `~/.hpc-agent/hokusai.json`, the endpoint in
   `~/.hpc-agent/embedding.json`; then `chmod 600` them.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor hokusai
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   hokusai` also works.)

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
