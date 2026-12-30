---
name: summer-demo
description: Interactive demo of Summer (CEA) — walks through configuration, facility info, live cluster status, docs search, filesystem access, and a real job end to end.
user-invocable: true
---

# Summer (CEA) demo

Run each step in order — actually call the tools, don't just describe the
plan. Present results as a readable narrative, not raw JSON dumps. Use
markdown headers and tables to make it scannable. Pause after each step and
show the output before moving on. Every tool call uses `facility="summer"`.

## Step 1 — Confirm it's configured

Call `get_facility(facility="summer")` — it needs no SSH and returns this
machine's static facts, so a good result proves config parsing works.
Summarize the partitions, storage tiers, and modules.

Then call `get_projects(facility="summer")` to prove SSH is actually
reachable, and show which projects can be billed.

**If either call reports that the facility isn't configured, stop the demo
and switch to the `summer-configuring` skill.** The error itself contains
the full setup directions for this machine — walk the user through those
rather than continuing.

## Step 2 — Live cluster status

Call `get_resources(facility="summer")`. Show a table of partitions with
allocated/idle/total nodes, and point out where a job would start soonest.

## Step 3 — Documentation search

Call `search_docs(facility="summer", query="how do I submit a job")` on
the `hpc-docs` server. Show the top result and cite its section breadcrumb.

## Step 4 — Filesystem

Call `fs_ls(facility="summer", path=".")` to show the top of the user's
home directory on this machine.

## Step 5 — Recent jobs

Call `get_job_statuses(facility="summer", job_ids=[])` (an empty list
means "the last ~2 days"). If there are jobs, show them as a table: job ID,
name, state, partition, elapsed — and highlight any failed ones, offering to
investigate. If there are none, say so and move on.

## Step 6 — Submit a test job

Tell the user you'll submit a short test job to verify end-to-end
submission, then call `render_job_script(facility="summer", spec=...)` to
show exactly what will run, then `submit_job` with the same spec. Show the
returned job ID and script path. See the facility notes below for a spec
that suits this machine.

## Step 7 — Monitor and read the output

Poll `get_job_status(facility="summer", job_id=...)` every ~15 seconds —
use `run_command_on_cluster(facility="summer", command="sleep 15")` as the
wait, since there's no sleep tool. Stop when the state is terminal, or after
about five polls (tell the user to check back later if it's still queued).

Once it finishes, read the output: take `meta_data.workdir` from the final
status and call
`fs_tail(facility="summer", path="<workdir>/slurm-<job_id>.out")`. Don't
assume the home directory — a job that set `directory` writes its output
there instead.

## Closing

Summarize in four bullets: configuration and facility checked, live status
seen, a job submitted and monitored, and its output retrieved. Then invite
the user to submit real work via `/summer-submitting-jobs`, monitor
existing jobs via `/summer-monitoring-jobs`, or ask about the machine via
`/summer-reference`.

## Facility notes for this demo

Confirm the CEA VPN is up, then check `get_resources` for the `standard`
queue and its limits. Render a five-minute job on `standard` with one node,
one process and `custom_attributes.ppn` set to `"4"` (the queue needed four
slots in the verified run), running `hostname`. Show the rendered script,
submit it after confirmation, and poll to a terminal state. The output
arrives as `<name>.o<sequence>` in `~/agent/jobs` only when the job ends.

This port is still awaiting live validation, so tell the user that this is
also the first check of the Rookery TORQUE backend, and report any
difference between the status Rookery shows and what `qstat -f` prints.
