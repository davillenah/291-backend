"""The table the electrical work goes on with after the load list (an input of the project): the analysis, which puts each load in a group and says how it is protected and operated (its topology). Plain text a
git can follow: CSV with `;`. The analysis only says that: what the load is comes from the list (one source of each fact)."""
from typing import Dict, List

from epc.core import csvtable

ANALYSIS_HEADER = ["tag", "group", "topology"]
CIRCUIT_HEADER = ["circuit", "board", "parent", "description", "load", "unit", "group", "topology", "length_m"]
BOARD_HEADER = ["board", "status", "voltage_v", "system", "icc_ka", "supplied_from", "circuits", "circuit_tags"]          # each board names its circuits and each circuit names its board
CABLE_HEADER = ["cable", "board", "from", "to", "system", "cable_type", "section_mm2", "conductor", "insulation", "method", "length_m", "in_a", "ib_a", "du_pct", "complies"]          # one row per cable
LOAD_SCHEDULE_HEADER = ["board", "circuit", "parent", "description", "load", "unit", "phases", "voltage_v", "ib_a", "in_a", "kva", "r_kva", "s_kva", "t_kva"]          # one row per circuit; closing each board: TOTAL (per phase and unbalance), DEMAND (total x simultaneity)
CABLE_LISTS = ("cable_list", "lighting_cables", "receptacles_cables", "hvac_power_cables", "power_cables")
HEADERS = {"load_analysis": ANALYSIS_HEADER, "board_list": BOARD_HEADER, "circuit_list": CIRCUIT_HEADER, "load_schedule": LOAD_SCHEDULE_HEADER, **{k: CABLE_HEADER for k in CABLE_LISTS}}
NOT_APPLICABLE = "NA"                                    # a load that has no topology (a sensor)
parse = csvtable.parse

# the topologies a kind of load may have (always in capitals); the first is the one it starts with
_MOTOR = ("DOL", "DOL_OL", "STAR_DELTA", "SOFTSTARTER", "VFD")
_PLAIN = ("SINGLE", "DOL_RCD")
TOPOLOGIES = {"power": _MOTOR, "hvac_power": ("DOL", "DOL_OL", "SOFTSTARTER", "VFD"), "lighting": _PLAIN, "receptacles": _PLAIN, "general": _PLAIN + ("MANUAL",), "instrumentation": (NOT_APPLICABLE,)}


def options_of(system: str) -> List[str]:
    """The topologies a load of this kind may have."""
    return list(TOPOLOGIES.get(system, _PLAIN))


def default_of(system: str) -> str:
    return options_of(system)[0]


def engine_topology(value: str) -> str:
    """What the calculation engine calls it (lowercase; a load with none is a single device)."""
    return "single" if value in ("", NOT_APPLICABLE) else value.lower()


def template(doc_key: str, rows: List[List[str]] = ()) -> str:
    """A table document of the electrical work with its header (and the rows it starts with)."""
    return csvtable.dump(HEADERS[doc_key], [list(r) for r in rows])


def assignments(text: str) -> Dict[str, Dict[str, str]]:
    """What the analysis says about each load, by tag."""
    return {x["tag"]: x for x in parse(text) if x.get("tag")}
