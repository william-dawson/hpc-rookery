---
name: roquo-configuring
description: Use when the user wants to set up, configure, or troubleshoot ROQUO (RIKEN R-CCS) — SSH access, the embedding endpoint for docs search (RAG), or the ~/.hpc-agent/roquo.json file. Also use when roquo tools fail with connection or embedding errors.
---

# Configuring ROQUO (RIKEN R-CCS)

Settings live in `~/.hpc-agent/roquo.json` (the common directory
shared by every facility this plugin serves — one file per facility). The env
var `ROQUO_HOST` overrides its host.

The file this facility needs:

```json
{
  "ssh": {
    "host": "<your-username>@login.roquo.qc.r-ccs.riken.jp"
  },
  "defaults": {
    "account": "<your-project>"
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
`roquo.json`; it replaces the shared file as a whole.

## What must be true before it can connect

Register your public key yourself in the ROQUO Portal
(https://portal.roquo.qc.r-ccs.riken.jp/) under 'SSH Keys': paste the
contents of your .pub file and press Add. If that screen says keys
cannot be changed there, open a portal ticket instead.

Set defaults.account to the project you want billed. ROQUO uses it for
both billing and the group that owns files your jobs write, and a job
without it silently falls back to a restrictive default account rather
than failing. `sacctmgr -nP show assoc user=$USER format=Account` on
the login node lists what you may charge.

Login nodes are x86_64 and compute nodes are aarch64, so anything you
build on a login node will not run on a compute node.

## Guided setup — interview the user, then write the file

Read the existing `~/.hpc-agent/roquo.json` first and only ask
about what's missing or being changed.

1. **SSH** — ask how they reach this facility's login node:

## What ROQUO needs beyond the SSH basics

ROQUO has no one-time password or bastion — a registered public key is
enough, which makes it straightforward compared with some RIKEN machines.

**Key registration is self-service.** The user does it in the ROQUO Portal
(`https://portal.roquo.qc.r-ccs.riken.jp/`) under **SSH Keys**: paste the
contents of the `.pub` file, press Add. Keys appear in the list under the
comment at the end of the public key. If that screen instead says keys
cannot be changed there, administrators manage keys for that account and
the user has to open a portal ticket — tell them that rather than letting
them hunt for the button.

Never ask for, echo, or paste a private key. Only the `.pub` file.

**`defaults.account` matters here more than on most machines.** ROQUO uses
the account for two things: what gets billed, and which group owns the
files a job writes. A job without one is not rejected — it silently
charges a restrictive default. So an unset account produces working jobs
with wrong-group output, which is harder to notice than an error. Get the
list with `sacctmgr -nP show assoc user=$USER format=Account` on the login
node, or `get_projects(facility="roquo")` once SSH works.

**The login host has three nodes behind it.**
`login.roquo.qc.r-ccs.riken.jp` is an alias for `login1`, `login2` and
`login3`, each reachable directly as `loginN.roquo.qc.r-ccs.riken.jp`. The
alias is the right thing to put in the config; name a specific node only
if the user has a reason.

## Verifying

`hpc-doctor roquo` checks the SSH connection and that Slurm answers
(`sinfo --version`). A good first real test is a one-GPU job on the
`roquo` partition with a short wall time — `nvidia-smi -L` is enough to
prove the GPU plan landed. If the user has no billing points (or would
rather not spend any), run the same test free on `roquo_share` with no
account; it proves submission and the output path, though it shows a MIG
slice rather than a whole GPU.

Be aware when interpreting results that **modules only load on compute
nodes**, so `module avail` over `run_command_on_cluster` (which runs on
the login node) will not show what a job sees. That's expected, not a
broken setup.

## Running on ROQUO itself

If the agent is running on a ROQUO login node, set
`{"ssh": {"host": "localhost"}}` — that selects direct local execution
with no SSH at all, so no key registration is involved.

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
   settings go in `~/.hpc-agent/roquo.json`, the endpoint in
   `~/.hpc-agent/embedding.json`; then `chmod 600` them.
4. **Validate**:
   ```bash
   uv tool run --quiet --from git+https://github.com/william-dawson/hpc-rookery.git@main hpc-doctor roquo
   ```
   (From a checkout of this repo: `.venv/bin/python -m hpc_mcp.doctor
   roquo` also works.)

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
