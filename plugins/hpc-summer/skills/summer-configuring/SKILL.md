---
name: summer-configuring
description: Use when the user wants to set up, configure, or troubleshoot Summer (CEA) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/summer.json file. Also use when summer tools fail with connection or embedding errors.
---

# Configuring Summer (CEA)

Settings live in `~/.hpc-agent/summer.json` (the common directory
shared by every facility this plugin serves — one file per facility). Env
vars `SUMMER_HOST` and `SUMMER_EMBED_API_KEY` override the
file; the embedding key also falls back to a shared `RCCS_EMBED_API_KEY`
env var if several facilities share the same endpoint.

The file this facility needs (add `"embedding": {"api_key": "..."}` too if
docs search should use vector rather than keyword matching):

```json
{
  "ssh": {
    "host": "summer"
  }
}
```

## What must be true before it can connect

Summer's login host is summer.intra.cea.fr on the CEA intranet:
connect the CEA VPN before any call. Define a `summer` alias in
~/.ssh/config with your CEA login as User and HostName
summer.intra.cea.fr, check `ssh summer hostname` interactively once
(it also records the host key), then keep ssh.host set to that alias.
Key authentication needs no further settings. For password
authentication, add "computer": {"passfile": "<absolute path to a
private password file>"} and install sshpass locally.
No project account is known to be required for TORQUE jobs here.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/summer.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

   - **Connect the CEA VPN first.** The login host `summer.intra.cea.fr`
     exists only on the CEA intranet. A timeout or "could not resolve
     hostname" almost always means the VPN is down, not that the settings
     are wrong.
   - **Use an SSH alias named `summer`.** Ask the user whether one already
     exists in `~/.ssh/config`. If not, propose a block with
     `HostName summer.intra.cea.fr` and their CEA login as `User`, show it,
     and add it only after they confirm. Keep `"ssh": {"host": "summer"}` in
     `~/.hpc-agent/summer.json`; never write the login itself into
     this repository or into examples.
   - **Key or password.** With a key, nothing more is needed. With a
     password, set `"computer": {"passfile": "<absolute path>"}` (not
     `ssh.passfile`, which is ignored), keep that file mode `0600`, and
     install `sshpass` locally. Ask the user to run `ssh summer hostname`
     interactively once so the host key is recorded.
   - **No account setting.** The verified TORQUE template carries no `-A`
     line, so no `defaults.account` is needed. `get_projects` reports that
     this scheduler has no project listing; that is expected.
   - `hpc-doctor summer` reads `!` for embedding: no endpoint is
     configured, so docs search uses keyword matching. Its scheduler line
     checks the TORQUE client commands and that `qstat -Q` answers.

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
3. **Write the file** to `~/.hpc-agent/summer.json` (`mkdir -p
   ~/.hpc-agent` first if needed), then `chmod 600` it — it may hold an API
   key. Never commit it or echo the key back in conversation.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor summer
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   summer` also works.)
5. **If the embedding endpoint was added or changed**, rebuild this
   facility's docs index:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main python -m hpc_mcp.ingest summer
   ```
   Then run the doctor again — it should report "chunks with embeddings".

## Notes

- Settings are read fresh on every tool call, so a config file edit
  (including switching `ssh.host` to/from `"localhost"`) applies
  immediately — no server restart needed. A rebuilt docs index still needs
  the `hpc-docs` server restarted to be picked up.
- Off-network or without a key, docs search transparently falls back to
  BM25 keyword search over the same content — the plugin still works.
