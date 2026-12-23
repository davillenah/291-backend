from fastapi import APIRouter

from epc.modules.projects import public as projects
from epc.modules.sld import auto, chain, edits, history, layout, service
from epc.modules.sld.models import BoardIn, CircuitPropsIn, ConfirmIn, LayoutIn, SldIn, SymbolIn, TypicalIn

# Internal engineering surface: admin/engineer role only (never under /api/app).
router = APIRouter(prefix="/api/projects/{client}/{code}/sld")


# Every route works on one board of the project: `?board=<id>` (without it, the first board).
@router.get("/boards")
def list_boards(client: str, code: str):
    return service.boards(projects.get_project_dir(client, code))


@router.post("/boards", status_code=201)
def add_board(client: str, code: str, body: BoardIn):
    return service.create_board(projects.get_project_dir(client, code), body.name, body.supplied_from, body.supply_tag, body.level, body.location)


@router.delete("/boards/{board}")
def delete_board(client: str, code: str, board: str):
    return service.remove_board(projects.get_project_dir(client, code), board)


@router.get("/typicals")
def get_typicals(client: str, code: str):
    """The standardized circuits that can be added from the drawing."""
    return edits.listing(projects.get_project_dir(client, code))


@router.post("/typicals", status_code=201)
def add_typical(client: str, code: str, body: TypicalIn, board: str = ""):
    return edits.add_typical(projects.get_project_dir(client, code), body.model_dump(), board)


@router.put("/circuit")
def put_circuit(client: str, code: str, body: CircuitPropsIn, board: str = ""):
    """Change the cable (type, method of installation, insulation, conductor, length) or the kind of protection of a circuit."""
    return edits.change_circuit(projects.get_project_dir(client, code), body.model_dump(exclude_none=True), board)


@router.get("/symbols")
def get_symbols(client: str, code: str):
    """The devices of the symbol library a symbol of a chain can be changed for."""
    return edits.symbols()


@router.put("/symbol")
def put_symbol(client: str, code: str, body: SymbolIn, board: str = ""):
    return edits.change_symbol(projects.get_project_dir(client, code), body.model_dump(), board)


@router.get("/history")
def get_history(client: str, code: str, board: str = ""):
    """The changes made from the drawing: the pending ones (not confirmed yet) and the confirmed ones."""
    return history.view(projects.get_project_dir(client, code), board)


@router.post("/history/undo")
def undo_last(client: str, code: str, board: str = ""):
    return history.undo(projects.get_project_dir(client, code), board)


@router.post("/history/confirm")
def confirm_changes(client: str, code: str, body: ConfirmIn, board: str = ""):
    """Confirm the pending changes with a message, like a commit (and a git commit when the project works with git locally)."""
    return history.confirm(projects.get_project_dir(client, code), body.message, board)


@router.get("/layout")
def get_layout(client: str, code: str, board: str = ""):
    """Where the diagram of the board was moved to by hand: the set ({all}) and the circuits that hang from the bar."""
    return layout.view(projects.get_project_dir(client, code), board)


@router.put("/layout")
def put_layout(client: str, code: str, body: LayoutIn, board: str = ""):
    return layout.save(projects.get_project_dir(client, code), body.model_dump(), board)


@router.post("/boards/sync")
def sync_boards(client: str, code: str):
    """Make the boards the load list declared (new or existing) and refresh the board list."""
    return service.sync_declared(projects.get_project_dir(client, code))


@router.get("")
def get_sld(client: str, code: str, board: str = ""):
    return service.view(projects.get_project_dir(client, code), board)


@router.put("")
def put_sld(client: str, code: str, body: SldIn, board: str = ""):
    return service.save(projects.get_project_dir(client, code), body, board)


@router.get("/example")
def get_example(client: str, code: str):
    projects.get_project_dir(client, code)
    return service.example()


@router.post("/generate", status_code=202)
def generate(client: str, code: str, diagrams: str = "sld", board: str = "", refresh: bool = False):
    """diagrams: sld (default), mld or sld,mld. The calculation, governed by the design criteria, is redone every time."""
    return service.generate(projects.get_project_dir(client, code), diagrams=diagrams, bid=board, refresh=refresh)


@router.post("/auto", status_code=202)
def run_auto(client: str, code: str):
    """Start the calculation, memo and summary of the boards that fell behind, if all the information is there (they also start by themselves when something changes)."""
    return auto.schedule(projects.get_project_dir(client, code))


@router.post("/chain", status_code=202)
def run_chain(client: str, code: str):
    """From the load list and the analysis: the boards and circuits, the calculation, the memos and the diagrams, one after the other."""
    return chain.run(projects.get_project_dir(client, code))


@router.get("/calculation")
def get_calculation(client: str, code: str, board: str = ""):
    return service.calculation(projects.get_project_dir(client, code), board)


@router.get("/memo")
def get_memo(client: str, code: str, board: str = ""):
    return service.memo(projects.get_project_dir(client, code), board)


@router.get("/status")
def get_status(client: str, code: str, board: str = ""):
    return service.status(projects.get_project_dir(client, code), board)
