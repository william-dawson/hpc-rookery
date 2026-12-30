"""CEA Summer registration for the unified hub.

Summer sits on the CEA intranet and is reached over SSH through the CEA
VPN. A direct two-rank TORQUE job has run there with the BigDFT
RemoteComputer catalog's template, but this Rookery port has not been run
against the live machine: keep it in the awaiting-validation group until
doctor, the read-only smoke tier and a tiny job pass, and until multi-node
rank and OpenMP placement under TORQUE has been checked.
"""
from pathlib import Path

from hpc_agent_core import config
from hpc_agent_core.models import JobSpec
from facilities.registry import register_backend
from facilities.summer.compute import TorqueBackend

SLUG = "summer"
DESCRIPTION = ("CEA intranet CPU cluster scheduled by TORQUE (qsub -l nodes=N:ppn=M), "
               "reached over SSH through the CEA VPN.")

FACILITY = config.register_facility(
    slug=SLUG,
    display_name="Summer (CEA)",
    description=DESCRIPTION,
    default_host="summer",
    data_dir=Path(__file__).parent / "data",
    # No embedding endpoint is known to be reachable from the CEA network;
    # docs search falls back to keyword ranking.
    embed_base_url="",
    embed_model="",
    # Summer's documentation is internal to CEA; no public page to cite.
    docs_cite_url="",
    config_example={
        "ssh": {"host": "summer"},
    },
    setup_help=(
        "Summer's login host is summer.intra.cea.fr on the CEA intranet:\n"
        "connect the CEA VPN before any call. Define a `summer` alias in\n"
        "~/.ssh/config with your CEA login as User and HostName\n"
        "summer.intra.cea.fr, check `ssh summer hostname` interactively once\n"
        "(it also records the host key), then keep ssh.host set to that alias.\n"
        "Key authentication needs no further settings. For password\n"
        "authentication, add \"computer\": {\"passfile\": \"<absolute path to a\n"
        "private password file>\"} and install sshpass locally.\n"
        "No project account is known to be required for TORQUE jobs here."
    ),
)


class SummerBackend(TorqueBackend):
    def apply_defaults(self, spec: JobSpec) -> None:
        """Fill the queue with `standard`, the only queue verified on Summer.

        No account default: the verified TORQUE template carries no -A line.
        """
        if not spec.attributes.queue_name:
            spec.attributes.queue_name = "standard"


BACKEND = SummerBackend(facility=SLUG)
register_backend(SLUG, BACKEND)
