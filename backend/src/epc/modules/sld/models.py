from typing import Dict, List, Optional

from pydantic import BaseModel


class Board(BaseModel):
    name: str = ""
    voltage_v: float = 380
    system: str = "TN-S"                    # TN-S | TN-C-S | TT | IT
    icc_ka: float = 10
    fp_default: float = 0.85
    net_sk_mva: float = 0                   # short-circuit power of the utility network feeding the head board (MVA; 0: not given)
    trafo_kva: float = 0                    # transformer feeding the head board (kVA; 0: none)
    trafo_uk_pct: float = 6                 # its short-circuit voltage (%)
    earth_ohm: float = 0                    # resistance of the earth electrode (ohm; 0: not given): the earthing study checks it against what the differential asks for
    soil_rho: float = 0                     # resistivity of the soil (ohm.m; 0: not given): without the resistance, the study proposes rods from it
    lightning_l_m: float = 0                # structure for the lightning study: length, width, height (m; 0: not given) and ground flash density Ng (1/km2.year)
    lightning_w_m: float = 0
    lightning_h_m: float = 0
    lightning_ng: float = 0
    lightning_env: str = ""                 # surroundings and risk factors by the keys of the norms page (empty: the typical ones)
    lightning_structure: str = ""
    lightning_content: str = ""
    lightning_occupancy: str = ""
    lightning_consequences: str = ""
    pf_target: float = 0                    # power factor the reactive compensation aims at (0: the one of the tables)
    ups_minutes: float = 15                 # autonomy of the UPS of the board (minutes)
    demand_factor: float = 1.0              # simultaneity of the loads of the board (maximum demand / installed power): the load schedule gives the demand with it
    frequency_hz: float = 50
    project: str = ""
    feeder_length_m: float = 20             # supply cable length (acometida)
    supplied_from: str = ""                 # id of the upstream board that feeds this one (empty: fed from the utility or a source outside the project)
    supply_tag: str = ""                    # circuit of the upstream board that is this board's supply
    supply_name: str = ""                   # optional: the name of the board or source that feeds this one when it is not a board of the project (the memo says "fed from: ...")
    level: str = ""                         # the level of the building the board is on (`L-1`, `L0`, `L2`...): the plenum of the building starts there


class Segment(BaseModel):
    """One stretch of the real route of a cable: how it is installed there decides its capacity."""
    kind: str                               # see epc_aea90364.aea_route.KINDS
    length_m: float
    label: str = ""
    ambient_c: Optional[float] = None       # air stretches (project value when empty)
    soil_c: Optional[float] = None          # buried stretches
    rho_kmw: Optional[float] = None         # soil thermal resistivity, buried stretches
    circuits: int = 1                       # circuits sharing the stretch, this one included
    depth_m: Optional[float] = None


class Circuit(BaseModel):
    tag: str
    description: str = ""
    load: Optional[float] = None            # empty for a parent that sums its children
    unit: str = "kW"                        # A | W | kW | MW | VA | kVA | MVA | HP
    destination: str = ""
    parent_tag: str = ""
    topology: str = "single"
    phase: str = "3F"                       # 3F | 1F | 3F+N
    length_m: float = 0
    length_source: str = "auto"             # auto | plan | data: where the length comes from (see lengths.py)
    fp: Optional[float] = None
    efficiency: Optional[float] = None
    kind: str = "auto"
    notes: str = ""
    cable_type: str = "tetra_sep"
    method: str = ""                        # method of installation of the tables (B1, B2, C, E, F, G, D1, D2); empty = the one of the criteria
    insulation: str = ""                    # pvc | xlpe; empty = the one of the design criteria
    material: str = ""                      # cu | al; empty = the one of the design criteria
    backup: str = ""                        # essential service: "gen" (on the generator set) or "ups" (on the UPS, which the set also feeds); empty: not essential. A circuit takes the one of the nearest group above it
    grouped: Optional[int] = None           # circuits laid together with this one (lowers Iz); empty = the ones the plan counts on its busiest stretch, or alone when it has no plan
    route: List[Segment] = []               # real route of the outgoing cable; empty = installed as the circuit says; its total is the length
    symbols: Dict[str, str] = {}            # symbols of its chain the person changed by hand: "<place in the chain>:<symbol it had>" -> the symbol it has now


class Titleblock(BaseModel):
    """The sheet's title block. Company, client and people come from the project (issuer, client, team of the discipline) and are not stored here;
    what a board owns is its description, location, scale, revision and status."""
    company: str = ""
    company_cuit: str = ""
    client: str = ""
    client_cuit: str = ""
    drawn_by: str = ""
    checked_by: str = ""
    approved_by: str = ""
    description: str = ""
    location: str = ""
    scale: str = "1:50"
    revision: str = "A"
    status: str = "Emitido"
    drawing_type: str = ""                  # "Tipo de plano" of the title block
    replaces: str = ""                      # client code this drawing replaces
    replaced_by: str = ""                   # client code that replaces it
    internal_code: str = ""                 # the drawing's internal code (plano N°)


class Feeder(BaseModel):
    """An acometida: a cable that feeds the board (a board may have several, from the utility and from a generator, for example). It is sized like any circuit."""
    name: str = ""                          # empty: ACOMETIDA-1, -2...
    source: str = ""                        # what feeds it (the utility, a generator, a board outside the project): free text, optional
    phase: str = "3F"                       # 3F | 1F | 3F+N
    length_m: float = 0
    load_a: Optional[float] = None          # the current it carries; empty = what the circuits at the head of the board draw
    together: bool = False                  # feeds together with the others marked so (cables in parallel): they split the current of the head; unmarked ones each carry all of it
    method: str = ""                        # method of installation; empty = the one of the design criteria
    insulation: str = ""                    # pvc | xlpe; empty = the design criteria
    material: str = ""                      # cu | al; empty = the design criteria


class SldIn(BaseModel):
    board: Board
    circuits: List[Circuit]
    feeders: List[Feeder] = []
    titleblock: Titleblock = Titleblock()


class LayoutIn(BaseModel):
    all: List[float] = [0, 0]                      # the whole set: [sideways, up/down] in mm
    circuits: Dict[str, List[float]] = {}          # each circuit that hangs from the bar: [sideways, 0]


class TypicalIn(BaseModel):
    id: str
    count: Optional[int] = None
    load: Optional[float] = None
    unit: Optional[str] = None
    length_m: Optional[float] = None
    description: str = ""
    lang: str = "es"


class SymbolIn(BaseModel):
    circuit: str
    index: int = 0
    had: str = ""                       # the symbol that place has in the standard chain
    symbol: str = ""                    # the one it should have; empty = the standard one back


class CircuitPropsIn(BaseModel):
    circuit: str
    cable_type: Optional[str] = None
    method: Optional[str] = None
    insulation: Optional[str] = None
    material: Optional[str] = None
    length_m: Optional[float] = None
    kind: Optional[str] = None


class ConfirmIn(BaseModel):
    message: str = ""                    # what was changed and why


class BoardIn(BaseModel):
    name: str
    supplied_from: str = ""
    supply_tag: str = ""
    level: str = ""                         # where the board is: a level of the building (`L-1`, `L0`...)
    location: str = ""                      # where in the building (room, floor area...), for the title block
