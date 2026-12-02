Ground Octopus-specific answers in the bundled guide. It records three
eight-GPU H200 nodes, one eight-GPU MI300X node, 192 CPU cores and about
2.3 TB usable memory per node, four vendor-specific partitions, and shared
Lustre storage.

Partition limits, QOS, GPU defaults and module versions were re-read live
(read-only) on 2026-12-02; storage facts are older recorded values, and the
hub's submit path has run single-node jobs on both vendors but no multi-node
job yet. Say so when a dated partition,
module, storage, or accounting fact matters, and use typed live tools where possible. Any raw module or scheduler
inspection follows the remote-command permission workflow.
