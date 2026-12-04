"""RIKEN Octopus registration for the unified hub.

Its Slurm dialect is straightforward; the important local behavior is the
partition-selected GPU vendor and the machine's small, fixed resource
envelope.

Partition node caps, GPU and core counts and the per-GPU defaults were
re-read from the live Slurm configuration on 2026-12-02, read-only
(``scontrol``, ``sinfo`` and ``sbatch --test-only``; nothing was submitted).
On the same day one tiny H200 job and one tiny MI300X job ran end to end
through the hub, and on 2026-12-03 a two-node H200 job did too, so
submission is live-validated on both vendors and across nodes.
"""
import os
from pathlib import Path

from hpc_agent_core import config
from hpc_agent_core.compute.slurm import SlurmBackend
from hpc_agent_core.models import JobSpec
from facilities.registry import register_backend

SLUG = "octopus"
_PARTITIONS = frozenset({"h200", "h200-long", "mi300x", "mi300x-long"})
_SHORT_PARTITIONS = frozenset({"h200", "mi300x"})
_MAX_MEMORY_BYTES = 2_317_610 * 1024**2
# Slurm MaxNodes per partition (live, 2026-12-02): the three H200 nodes can be
# combined in one job, the single MI300X node cannot.
_MAX_NODES = {"h200": 3, "h200-long": 3, "mi300x": 1, "mi300x-long": 1}
_GPUS_PER_NODE = 8
_CORES_PER_NODE = 192

FACILITY = config.register_facility(
    slug=SLUG,
    display_name="Octopus (RIKEN R-CCS)",
    description="RIKEN R-CCS dual-vendor GPU cluster: three NVIDIA H200 "
                "nodes and one AMD MI300X node, Slurm with accounting, "
                "job-total --gpus requests, multi-node H200 jobs "
                "(up to 3 nodes).",
    default_host="octopus",
    data_dir=Path(__file__).parent / "data",
    embed_base_url="http://llm.ai.r-ccs.riken.jp:11434/v1",
    embed_model="bge-m3:567m",
    docs_cite_url="",
    config_example={"ssh": {"host": "octopus"}},
    setup_help=(
        "Octopus accepts non-interactive, key-based SSH; the MCP server cannot\n"
        "answer a password prompt. Add an 'octopus' alias to ~/.ssh/config\n"
        "using the management-node hostname and username issued to you by\n"
        "the site, or set ssh.host to that user@host value directly.\n"
        "No account is normally required in the config: Slurm applies the\n"
        "user's DefaultAccount. If you belong to several projects and want\n"
        "a persistent override, add defaults.account after get_projects has\n"
        "shown the real account names; never copy another user's account.\n"
        "Running on an Octopus front end? Use host=localhost instead."
    ),
)


def _default_account() -> str | None:
    """Optional account override; Slurm's DefaultAccount is the fallback."""
    cfg = config.file_config(SLUG)
    return (os.environ.get(f"{FACILITY.env_prefix}_ACCOUNT")
            or (cfg.get("defaults") or {}).get("account")
            or cfg.get("account")
            or None)


def _duration_seconds(value: int | str) -> int:
    if isinstance(value, int):
        return value
    days = 0
    clock = value
    if "-" in value:
        day_text, clock = value.split("-", 1)
        days = int(day_text)
    hours, minutes, seconds = (int(part) for part in clock.split(":"))
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


class OctopusBackend(SlurmBackend):
    def apply_defaults(self, spec: JobSpec) -> None:
        """Default a request that names no GPU count to one H200 GPU.

        Only an omitted GPU request is defaulted: an explicit ``gpus: 0`` is
        a CPU-only job and is kept (Slurm accepts it on every partition).
        An explicit account remains optional: Octopus configures a Slurm
        DefaultAccount for every user.
        """
        if not spec.attributes.queue_name:
            spec.attributes.queue_name = "h200"
        resources = spec.resources
        # A JSON client may send gpu_cores_per_process as an explicit null;
        # that is still "no GPU count named".
        named = ("gpus" in resources.model_fields_set
                 or resources.gpu_cores_per_process is not None)
        if not named:
            resources.gpus = 1
        if spec.attributes.account is None:
            spec.attributes.account = _default_account()

    def validate_spec(self, spec: JobSpec) -> None:
        attrs, resources = spec.attributes, spec.resources
        queue = attrs.queue_name
        if queue not in _PARTITIONS:
            raise ValueError(
                f"Octopus has four GPU partitions: {sorted(_PARTITIONS)}. "
                f"Set spec.attributes.queue_name to one of them; got {queue!r}."
            )

        if ("gpus" in resources.model_fields_set and resources.gpus == 0
                and resources.gpu_cores_per_process):
            raise ValueError(
                "resources.gpus=0 asks for no GPU, but "
                f"gpu_cores_per_process={resources.gpu_cores_per_process} "
                "asks for some. Drop one: gpus=0 alone is a CPU-only job."
            )
        nodes = resources.node_count
        cap = _MAX_NODES[queue]
        if nodes > cap:
            raise ValueError(
                f"Octopus partition {queue!r} allows at most {cap} node(s) "
                f"per job; got resources.node_count={nodes}."
            )

        # 0 is a valid CPU-only request.
        gpus = resources.gpus or resources.gpu_cores_per_process or 0
        max_gpus = _GPUS_PER_NODE * nodes
        if gpus > max_gpus:
            raise ValueError(
                f"Octopus nodes hold {_GPUS_PER_NODE} GPUs each, so "
                f"node_count={nodes} gives at most {max_gpus}; got "
                f"resources.gpus={gpus}. Reduce resources.gpus."
            )
        if 0 < gpus < nodes:
            hint = (" (an omitted gpus defaults to 1)"
                    if gpus == 1 else "")
            raise ValueError(
                f"Slurm refuses a job-total GPU count below the node count: "
                f"resources.gpus={gpus}{hint} with node_count={nodes}. Set "
                "resources.gpus to at least node_count, or gpus=0 for a "
                "CPU-only job."
            )

        cores_per_task = resources.cpu_cores_per_process or 1
        limits = []     # (requested cores, allowed cores, what is bounded)
        if resources.process_count is not None:
            limits.append((resources.process_count * cores_per_task,
                           _CORES_PER_NODE * nodes,
                           f"{nodes} node(s)"))
            if "processes_per_node" in resources.model_fields_set:
                limits.append((resources.processes_per_node * cores_per_task,
                               _CORES_PER_NODE, "each node"))
        else:
            limits.append((resources.processes_per_node * cores_per_task,
                           _CORES_PER_NODE, "each node"))
        for requested_cores, max_cores, bounded in limits:
            if requested_cores > max_cores:
                raise ValueError(
                    f"An Octopus node has {_CORES_PER_NODE} CPU cores, so "
                    f"{bounded} can use at most {max_cores}, but this shape "
                    f"requests {requested_cores}. Reduce process_count/"
                    "processes_per_node or cpu_cores_per_process."
                )
        if resources.memory and resources.memory > _MAX_MEMORY_BYTES:
            raise ValueError(
                "The recorded usable memory limit is 2,317,610 MiB per "
                "Octopus node. Reduce resources.memory."
            )
        if queue in _SHORT_PARTITIONS and _duration_seconds(attrs.duration) > 8 * 3600:
            vendor = "h200-long" if queue == "h200" else "mi300x-long"
            raise ValueError(
                f"Octopus partition {queue!r} has an 8-hour limit. Reduce "
                f"attributes.duration or use {vendor!r} for a genuinely "
                "longer job."
            )


BACKEND = OctopusBackend(
    facility=SLUG,
    has_accounting=True,
    gpu_request_style="gpus_total",
    gpu_vendor_map={"h200": "--nv", "mi300x": "--rocm"},
)
register_backend(SLUG, BACKEND)
