---
name: rikyu-reference
description: Use to answer questions about RIKYU (RIKEN AI4S / GB200) itself — hardware, partitions, storage, software, policies, or where to get help. Ground answers in the bundled guide and live tool output rather than prior knowledge.
---

# RIKYU (RIKEN AI4S / GB200) reference

**Do not answer questions about this machine from memory.** Ground every
answer in the bundled guide or live tool output. The orientation facts at
the bottom of this skill are a fallback for when the tools are
unavailable — not the authoritative source.

## Workflow

1. `search_docs(facility="rikyu", query=...)` on the `hpc-docs` server,
   with the user's question. Cite the section breadcrumb it returns (e.g.
   "Running jobs"), not a URL.
2. If results look incomplete,
   `list_doc_sections(facility="rikyu")` shows the full table of
   contents and `read_doc_section(facility="rikyu", breadcrumb=...)`
   reads one section in full.
3. **For anything that changes over time — queue occupancy, node counts,
   installed software versions, your project's balance — check live state
   instead**, since the guide deliberately doesn't freeze these:
   `get_facility(facility="rikyu")` for static facts,
   `get_resources(facility="rikyu")` for occupancy,
   `get_projects(facility="rikyu")` for accounts, or
   `run_command_on_cluster(facility="rikyu", command="module avail")`.
4. If the guide doesn't cover it and no tool answers it, say so plainly
   rather than guessing.

**Search results carry no "Source:" URL unless this facility registered
one, and most don't. That's deliberate — never invent a URL to send the
user to.**

## Facility-specific reference

RIKYU has been in **production since October 2026**. Answer from the
bundled guide and live tools first; for anything they don't cover, the
official user guide is https://docs.r-ccs.riken.jp/rikyu/en/.

### Orientation facts (fallback only — prefer the tools)

- Nodes are **NVIDIA GB200 NVL4**: aarch64 Grace CPUs + B200 GPUs, 4 GPUs
  per node, ~400 nodes.
- A single `gpu` partition. A job takes **1, 2, or 3 GPUs, or any multiple
  of 4** (`--gpus=N`; no fixed maximum, Slurm enforces the partition
  limit). CPU/memory follow the count: 32 cores and ~400 GB per GPU on a
  partial node, all 144 cores and ~1,600 GB on a whole node. Even a CPU-only
  job must request GPUs (`--gpus=4N` for N nodes).
- Max wall time **96 h** regardless of GPU count.
- Storage: `/home/<user>` (plan for 5 GB: quota errors have been hit far
  below the documented 50 GB), group area `/data1/<group>` (1 TB,
  PI-adjustable up to 100 TB in the portal), and node-local `/tmp` (1.5 TB
  per requested GPU, wiped when the job ends). **Nothing is backed up.**
- x86_64 binaries, containers, and Python wheels will not run — the whole
  machine is aarch64.

### Getting help

If neither the guide nor the tools answer it, point the user at RIKYU
support: the R-CCS ticket service (https://support.r-ccs.riken.jp/), or
`rikyu-support [at] r-ccs.zendesk.com`. Support hours are 9:00-17:00 on
weekdays, excluding RIKEN holidays.

## Keeping the guide fresh

The docs index is built from this facility's bundled guide
(`facilities/<dir>/data/`), an original hand-written write-up — never
re-scraped from a live site. If it goes stale, edit the guide and rebuild:
`python -m hpc_mcp.ingest rikyu` (it falls back to a BM25-only index
when no embedding key is configured), then commit the regenerated
`docs_index/`.
