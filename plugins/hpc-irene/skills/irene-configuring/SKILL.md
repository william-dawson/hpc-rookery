---
name: irene-configuring
description: Use when the user wants to set up, configure, or troubleshoot Irene (CEA TGCC) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/irene.json file. Also use when irene tools fail with connection or embedding errors.
---

# Configuring Irene (CEA TGCC)

Settings live in `~/.hpc-agent/irene.json` (the common directory
shared by every facility this plugin serves — one file per facility). The env
var `IRENE_HOST` overrides its host.

The file this facility needs:

```json
{
  "ssh": {
    "host": "irene"
  },
  "computer": {
    "passfile": "/path/to/local/password-file-if-needed"
  },
  "defaults": {
    "account": "<your-TGCC-project>",
    "filesystems": "scratch,work"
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
`irene.json`; it replaces the shared file as a whole.

## What must be true before it can connect

Use the Irene SSH destination issued in your TGCC project
documentation; no public hostname is assumed here. Prefer an
existing 'irene' alias in ~/.ssh/config, or set ssh.host to the
issued user@host. If the account needs password-file authentication,
put that local path under computer.passfile (not ssh.passfile).
Set defaults.account only to a project returned by get_projects;
Bridge checks that project against the requested partition before
submitting. defaults.filesystems supplies mandatory #MSUB -m and
normally starts as scratch,work. IRENE_ACCOUNT and
IRENE_FILESYSTEMS override those values. Use host=localhost when
already running on an Irene front end.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/irene.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

Use the Irene SSH destination from the user's TGCC project documentation;
prefer an existing `irene` alias in `~/.ssh/config`, otherwise the issued
`user@host`. Access details live in site and project documentation, not in
any public guide, so ask rather than guessing a hostname.

**If SSH needs a password, set `computer.passfile`** to a local file holding
it — not `ssh.passfile`, which is not read. This is Irene's most common
configuration mistake.

Use `host=localhost` only when the agent is already running on an Irene front
end; that path uses no SSH at all and needs no key or passfile.

## Settings that matter here

- `defaults.account` — a remembered TGCC project. Set it only after
  `get_projects(facility="irene")` has shown the user's real projects. It
  is a convenience, not a licence to submit: every job still passes an
  explicit account.
- `defaults.filesystems` — the normal Bridge `-m` list. `scratch,work` for
  ordinary jobs, `scratch,store` when reading or writing STORE, and
  `scratch,work,store` when all three are needed.

`IRENE_HOST`, `IRENE_ACCOUNT`, `IRENE_FILESYSTEMS`
and `IRENE_CONFIG` override the file.

## What a healthy check looks like

`hpc-doctor irene` should read `✓` throughout except embedding, which reads
`!` rather than `✗`: Irene ships no embedding endpoint, so docs search uses
keyword matching until the user sets one. That is expected, not a fault.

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
   settings go in `~/.hpc-agent/irene.json`, the endpoint in
   `~/.hpc-agent/embedding.json`; then `chmod 600` them.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor irene
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   irene` also works.)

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
