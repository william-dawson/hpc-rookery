---
name: adastra-reference
description: Use to answer questions about Adastra (CINES) itself — hardware, partitions, storage, software, policies, or where to get help. Ground answers in the bundled guide and live tool output rather than prior knowledge.
---

# Adastra (CINES) reference

**Do not answer questions about this machine from memory.** Ground every
answer in the bundled guide or live tool output. The orientation facts at
the bottom of this skill are a fallback for when the tools are
unavailable — not the authoritative source.

## Workflow

1. `search_docs(facility="adastra", query=...)` on the `hpc-docs` server,
   with the user's question. Cite the section breadcrumb it returns (e.g.
   "Running jobs"), not a URL.
2. If results look incomplete,
   `list_doc_sections(facility="adastra")` shows the full table of
   contents and `read_doc_section(facility="adastra", breadcrumb=...)`
   reads one section in full.
3. **For anything that changes over time — queue occupancy, node counts,
   installed software versions, your project's balance — check live state
   instead**, since the guide deliberately doesn't freeze these:
   `get_facility(facility="adastra")` for static facts,
   `get_resources(facility="adastra")` for occupancy,
   `get_projects(facility="adastra")` for accounts, or
   `run_command_on_cluster(facility="adastra", command="module avail")`.
4. If the guide doesn't cover it and no tool answers it, say so plainly
   rather than guessing.

**Search results carry no "Source:" URL unless this facility registered
one, and most don't. That's deliberate — never invent a URL to send the
user to.**

## Facility-specific reference

Use `get_facility` for the node layout and `get_resources` for current
availability. Use `get_projects` to identify base project names. For balances,
expiry and filesystem quotas, check `myproject --state <project>` and the
CINES storage documentation. Keep large build trees and intermediate job
files in project Scratch when inode counts are high. Move results you need
to retain to project Work or archive them before Scratch purges.

## Keeping the guide fresh

The docs index is built from this facility's bundled guide
(`facilities/<dir>/data/`), an original hand-written write-up — never
re-scraped from a live site. If it goes stale, edit the guide and rebuild:
`python -m hpc_mcp.ingest adastra` (it falls back to a BM25-only index
when no embedding key is configured), then commit the regenerated
`docs_index/`.
