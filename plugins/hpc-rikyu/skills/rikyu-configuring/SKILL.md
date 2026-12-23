---
name: rikyu-configuring
description: Use when the user wants to set up, configure, or troubleshoot RIKYU (RIKEN AI4S / GB200) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/rikyu.json file. Also use when rikyu tools fail with connection or embedding errors.
---

# Configuring RIKYU (RIKEN AI4S / GB200)

Settings live in `~/.hpc-agent/rikyu.json` (the common directory
shared by every facility this plugin serves — one file per facility). The env
var `RIKYU_HOST` overrides its host.

The file this facility needs:

```json
{
  "ssh": {
    "host": "rikyu"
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
`rikyu.json`; it replaces the shared file as a whole.

## What must be true before it can connect

RIKYU accepts key-based SSH only. Generate a key if you don't have
one (Ed25519 recommended; ECDSA P-521 or RSA >=2048 also accepted)
and register the public key through RIKYU's Open OnDemand web portal
on its 'SSH Public Key' page before the first login. Then add a
'rikyu' alias to ~/.ssh/config pointing at
login.rikyu.r-ccs.riken.jp, or set ssh.host to
user@login.rikyu.r-ccs.riken.jp.
If you belong to more than one RIKYU project, also add
"defaults": {"account": "<project>"} — otherwise sbatch rejects
jobs that don't name one. get_projects lists the projects you can
charge once the connection works.
Running on a RIKYU front-end node instead of a laptop? Use
"host": "localhost" and no SSH key is needed at all.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/rikyu.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

   - An alias in `~/.ssh/config` (recommended) → `"host": "<alias>"`.
   - If the key isn't registered yet, they'll need to generate one (Ed25519
     recommended; ECDSA P-521 or RSA ≥2048-bit also accepted) and register
     the public key through RIKYU's Open OnDemand web portal ("SSH Public
     Key" page) before the first login — point them to that portal by
     name, not a URL, since it isn't one we should be linking to here.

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
   settings go in `~/.hpc-agent/rikyu.json`, the endpoint in
   `~/.hpc-agent/embedding.json`; then `chmod 600` them.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor rikyu
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   rikyu` also works.)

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
