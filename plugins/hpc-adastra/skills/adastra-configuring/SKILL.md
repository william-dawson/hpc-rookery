---
name: adastra-configuring
description: Use when the user wants to set up, configure, or troubleshoot Adastra (CINES) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/adastra.json file. Also use when adastra tools fail with connection or embedding errors.
---

# Configuring Adastra (CINES)

Settings live in `~/.hpc-agent/adastra.json` (the common directory
shared by every facility this plugin serves — one file per facility). Env
vars `ADASTRA_HOST` and `ADASTRA_EMBED_API_KEY` override the
file; the embedding key also falls back to a shared `RCCS_EMBED_API_KEY`
env var if several facilities share the same endpoint.

The file this facility needs (add `"embedding": {"api_key": "..."}` too if
docs search should use vector rather than keyword matching):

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
2. **Embedding API key** (optional — skippable; BM25 keyword search still
   works without it). Store it under `embedding.api_key`.
3. **Write the file** to `~/.hpc-agent/adastra.json` (`mkdir -p
   ~/.hpc-agent` first if needed), then `chmod 600` it — it may hold an API
   key. Never commit it or echo the key back in conversation.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor adastra
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   adastra` also works.)
5. **If the embedding endpoint was added or changed**, rebuild this
   facility's docs index:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main python -m hpc_mcp.ingest adastra
   ```
   Then run the doctor again — it should report "chunks with embeddings".

## Notes

- Settings are read fresh on every tool call, so a config file edit
  (including switching `ssh.host` to/from `"localhost"`) applies
  immediately — no server restart needed. A rebuilt docs index still needs
  the `hpc-docs` server restarted to be picked up.
- Off-network or without a key, docs search transparently falls back to
  BM25 keyword search over the same content — the plugin still works.
