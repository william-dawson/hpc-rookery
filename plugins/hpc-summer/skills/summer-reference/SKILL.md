---
name: summer-reference
description: Use to answer questions about Summer (CEA) itself — hardware, partitions, storage, software, policies, or where to get help. Ground answers in the bundled guide and live tool output rather than prior knowledge.
---

# Summer (CEA) reference

**Do not answer questions about this machine from memory.** Ground every
answer in the bundled guide or live tool output. The orientation facts at
the bottom of this skill are a fallback for when the tools are
unavailable — not the authoritative source.

## Workflow

1. `search_docs(facility="summer", query=...)` on the `hpc-docs` server,
   with the user's question. Cite the section breadcrumb it returns (e.g.
   "Running jobs"), not a URL.
2. If results look incomplete,
   `list_doc_sections(facility="summer")` shows the full table of
   contents and `read_doc_section(facility="summer", breadcrumb=...)`
   reads one section in full.
3. **For anything that changes over time — queue occupancy, node counts,
   installed software versions, your project's balance — check live state
   instead**, since the guide deliberately doesn't freeze these:
   `get_facility(facility="summer")` for static facts,
   `get_resources(facility="summer")` for occupancy,
   `get_projects(facility="summer")` for accounts, or
   `run_command_on_cluster(facility="summer", command="module avail")`.
4. If the guide doesn't cover it and no tool answers it, say so plainly
   rather than guessing.

**Search results carry no "Source:" URL unless this facility registered
one, and most don't. That's deliberate — never invent a URL to send the
user to.**

## Facility-specific reference

- `get_facility(facility="summer")` returns the recorded facts. Values
  marked `UNCONFIRMED` (cores and memory per node, walltime ceilings,
  storage) still need a live check; do not quote them as limits.
- `get_resources` reports every queue from `qstat -Qf`, with its job counts
  and its `resources_max.*`, `resources_min.*` and `resources_default.*`
  limits. Use it for queue names and walltime ceilings.
- `get_drained_nodes` reads `pbsnodes -l`.
- `get_projects` is not supported: TORQUE has no project listing here.
- For the node shape, `pbsnodes -a` (through the remote-command skill)
  shows `np` (slots) and `properties` for every node.
- The BigDFT RemoteComputer catalog record `summer` holds the TORQUE
  template, the verified module stack and the native CPU build recipe
  (`bigdft_devel_cpu` on the `frontend` platform).

## Keeping the guide fresh

The docs index is built from this facility's bundled guide
(`facilities/<dir>/data/`), an original hand-written write-up — never
re-scraped from a live site. If it goes stale, edit the guide and rebuild:
`python -m hpc_mcp.ingest summer` (it falls back to a BM25-only index
when no embedding key is configured), then commit the regenerated
`docs_index/`.
