"""CINES Adastra Slurm facility."""
import os
from pathlib import Path

from facilities.registry import register_backend
from hpc_agent_core import config
from hpc_agent_core.compute.slurm import SlurmBackend
from hpc_agent_core.models import Job, JobSpec

SLUG = "adastra"
DESCRIPTION = "CINES Slurm system with AMD Genoa CPU, MI250X and MI300A GPU nodes."
CONSTRAINTS = {
    "genoa": "GENOA",
    "genoa-shared": "GENOA",
    "mi250": "MI250",
    "mi250-shared": "MI250",
    "mi300": "MI300",
    "mi300-shared": "MI300",
    "hpda": "HPDA",
    "hpda-shared": "HPDA",
}
GPU_CAPACITY = {"MI250": 8, "MI300": 4, "HPDA": 2}
ACCOUNT_SUFFIXES = ("_genoa", "_mi250", "_mi300", "_hpda")

FACILITY = config.register_facility(
    slug=SLUG,
    display_name="Adastra (CINES)",
    description=DESCRIPTION,
    default_host="adastra.cines.fr",
    data_dir=Path(__file__).parent / "data",
    docs_cite_url="https://dci.dci-gitlab.cines.fr/webextranet/user_support/index.html",
    config_example={
        "ssh": {"host": "adastra.cines.fr"},
        "computer": {
            "user": "<CINES login>",
            "passfile": "<absolute path to your private password file>",
        },
    },
    setup_help=(
        "CINES requires password authentication. Confirm an interactive SSH login "
        "and the server host key first. Set computer.user to your CINES login, "
        "set computer.passfile to a private password file, and install sshpass "
        "locally. Job submissions require an account from "
        "get_projects, supplied in attributes.account or defaults.account."
    ),
)


class AdastraBackend(SlurmBackend):
    def get_projects(self) -> list[dict]:
        # CINES accepts the base project and derives the Slurm charge account.
        return [project for project in super().get_projects()
                if not project["account"].endswith(ACCOUNT_SUFFIXES)]

    def apply_defaults(self, spec: JobSpec) -> None:
        attrs = spec.attributes
        if not attrs.queue_name:
            has_gpu_request = spec.resources.gpus or spec.resources.gpu_cores_per_process
            attrs.queue_name = "mi300" if has_gpu_request else "genoa"
        if attrs.account is None:
            defaults = config.file_config(SLUG).get("defaults") or {}
            attrs.account = os.environ.get("ADASTRA_ACCOUNT") or defaults.get("account")

    def validate_spec(self, spec: JobSpec) -> None:
        attrs = spec.attributes
        resources = spec.resources
        queue = attrs.queue_name
        if queue not in CONSTRAINTS:
            raise ValueError(f"Set attributes.queue_name to one of: {', '.join(CONSTRAINTS)}.")
        if not attrs.account:
            raise ValueError("Set attributes.account to an Adastra project returned by get_projects.")
        if attrs.account.endswith(ACCOUNT_SUFFIXES):
            raise ValueError("Set attributes.account to the base CINES project from get_projects, without a partition suffix.")
        constraint = CONSTRAINTS[queue]
        if attrs.custom_attributes.get("constraint", constraint) != constraint:
            raise ValueError(f"Use constraint {constraint} with Adastra partition {queue}.")
        gpus = resources.gpus or resources.gpu_cores_per_process
        if gpus and gpus > GPU_CAPACITY.get(constraint, 0):
            raise ValueError(f"Set the GPU count per node to at most {GPU_CAPACITY.get(constraint, 0)} on {queue}.")
        if queue.endswith("-shared") and resources.exclusive_node_use:
            raise ValueError("Set exclusive_node_use to false for an Adastra shared partition.")
        if queue in {"mi250-shared", "mi300-shared"} and not gpus:
            raise ValueError(f"Set resources.gpus to request GPUs on {queue}.")
        overlapping_flags = {"partition", "gres", "gpus", "gpus-per-node"} & attrs.custom_attributes.keys()
        if overlapping_flags:
            raise ValueError("Use attributes.queue_name and resources.gpus instead of custom partition or GPU flags.")

    def update(self, job_id: str, spec: JobSpec) -> Job:
        attrs = spec.attributes
        if "queue_name" in attrs.model_fields_set and attrs.queue_name:
            raise ValueError(
                "Adastra chooses the partition from the node constraint and resources "
                "at submission. Omit attributes.queue_name to update this job, or "
                "submit a new job to change the node type."
            )
        return super().update(job_id, spec)

    def _header(self, spec: JobSpec) -> list[str]:
        # CINES routes jobs from the node constraint and resource request.
        lines = [line for line in super()._header(spec)
                 if not line.startswith("#SBATCH --partition=")]
        if "constraint" not in spec.attributes.custom_attributes:
            lines.append(f"#SBATCH --constraint={CONSTRAINTS[spec.attributes.queue_name]}")
        if spec.attributes.queue_name.endswith("-shared") and "threads-per-core" not in spec.attributes.custom_attributes:
            lines.append("#SBATCH --threads-per-core=1")
        return [line.replace("--gpus=", "--gpus-per-node=", 1)
                if line.startswith("#SBATCH --gpus=") else line for line in lines]


BACKEND = AdastraBackend(
    facility=SLUG,
    has_accounting=True,
    nodes_always_explicit=True,
    gpu_vendor_map={"mi250": "--rocm", "mi300": "--rocm"},
)
register_backend(SLUG, BACKEND)
