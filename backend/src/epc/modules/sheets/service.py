"""The sheets of an organization: the IRAM sheet of each format as the organization changed it (frame, pens, text heights and the title block element by element) and the pens and text heights of its drawings.

The standard is what the norm draws; an organization starts from it, changes what it needs and can go back. What it saves is the whole configuration of the format (so that it reads the same later even if the
standard changes), and a configuration equal to the standard is not kept. The drawing and the preview are made by the engine (`epc_titleblock`, `epc_arch`), which also says what is not valid."""
from typing import Any, Dict, Optional

from epc.core.errors import Invalid
from epc.modules.identity import public as identity
from epc.modules.sheets import repository

FORMATS = ("A0", "A1", "A2", "A3", "A4")
SAMPLE = {"empresa": "EMPRESA S.A.", "empresa_cuit": "30-00000000-0", "empresa_email": "info@empresa.com", "empresa_web": "www.empresa.com", "cliente": "CLIENTE S.A.", "cliente_cuit": "30-11111111-1",
          "cliente_email": "obras@cliente.com", "cliente_web": "www.cliente.com", "proyecto": "NOMBRE DEL PROYECTO", "descripcion": "DESCRIPCIÓN", "ubicacion": "UBICACIÓN", "tipo_plano": "ARQUITECTURA",
          "denominacion": "PLANTA BAJA", "denominacion_2": "NIVEL ±0,00", "escala": "1:100", "reemplaza": "-", "reemplazado_por": "-", "plano_n": "A-101", "estado": "EMITIDO", "revision": "A",
          "proy_nombre": "DIBUJANTE", "ver_nombre": "REVISOR", "val_nombre": "APROBADOR", "proy_fecha": "01/01/2026", "ver_fecha": "01/01/2026", "val_fecha": "01/01/2026"}


def _engine():
    from epc_titleblock import layout, service, sheet_generator
    return layout, service, sheet_generator


def _slug() -> str:
    return identity.active_org_slug()


def _format(fmt: str) -> str:
    fmt = (fmt or "").upper()
    if fmt not in FORMATS:
        raise Invalid({"format": "one of " + ", ".join(FORMATS)})
    return fmt


def _section(standard: dict, given: Optional[dict]) -> dict:
    return {**standard, **(given or {})}


def _full(fmt: str, config: Optional[dict]) -> dict:
    """The configuration with everything it did not say taken from the standard of the format."""
    standard = _engine()[2].standard_config(fmt)
    given = config or {}
    block = given.get("block") or {}
    plain = lambda d: {k: v for k, v in d.items() if k != "elements"}                    # noqa: E731
    elements = block.get("elements")
    return {"frame": _section(standard["frame"], given.get("frame")), "pens": _section(standard["pens"], given.get("pens")), "text": _section(standard["text"], given.get("text")),
            "block": {**plain(standard["block"]), **plain(block), "elements": standard["block"]["elements"] if elements is None else elements}}


def preview(fmt: str, config: Optional[dict]) -> dict:
    """The sheet drawn with a configuration (not saved) and sample values in the title block, with the places an editor needs: the frame, the useful zone and the title block."""
    fmt = _format(fmt)
    layout, tb, gen = _engine()
    full = _full(fmt, config)
    errors = layout.validate(full)
    if errors:
        raise Invalid({f"config.{k}": v for k, v in errors.items()})
    request = {"schema_version": "1.0", "common": SAMPLE, "sheets": [{"name": "PLN-001", "format": fmt, "fields": {"pagina": "1 / 1"}}], "sheet_config": {fmt: full}}
    built = gen.build(fmt, False, None, False, full)
    return {"format": fmt, "svg": tb.render(request)["sheets"][0]["svg"], "geometry": built["geometry"], "config": full}


def view(fmt: str) -> dict:
    fmt = _format(fmt)
    saved = repository.read(_slug())["formats"].get(fmt)
    shown = preview(fmt, saved)
    return {"format": fmt, "custom": saved is not None, "config": shown["config"], "standard": _engine()[2].standard_config(fmt), "geometry": shown["geometry"], "svg": shown["svg"]}


def overview() -> dict:
    data = repository.read(_slug())
    return {"formats": [{"format": f, "custom": f in data["formats"]} for f in FORMATS], "style": style_view()}


def save(fmt: str, config: dict) -> dict:
    fmt = _format(fmt)
    shown = preview(fmt, config)                                    # raises when it is not valid
    data = repository.read(_slug())
    if shown["config"] == _engine()[2].standard_config(fmt):
        data["formats"].pop(fmt, None)                              # the standard is not kept: it follows the norm
    else:
        data["formats"][fmt] = shown["config"]
    repository.write(_slug(), data)
    identity.audit_event("sheet_settings_save", target=fmt, org_slug=_slug(), detail={"custom": fmt in data["formats"]})
    return view(fmt)


def reset(fmt: str) -> dict:
    fmt = _format(fmt)
    data = repository.read(_slug())
    data["formats"].pop(fmt, None)
    repository.write(_slug(), data)
    identity.audit_event("sheet_settings_reset", target=fmt, org_slug=_slug(), detail={})
    return view(fmt)


# ---- pens and text heights of the drawings (arch) ----------------------------------------------------------------------------------------------------
def _standard_style() -> dict:
    from epc_arch.drawing import load_style
    st = load_style()
    return {"pens": dict(st.pens), "text_styles": dict(st.text_styles), "layer_pens": {n: s.pen for n, s in st.layers.items() if s.pen}}


def style_view() -> dict:
    standard = _standard_style()
    saved = repository.read(_slug())["style"]
    effective = {k: {**standard[k], **((saved or {}).get(k) or {})} for k in standard}
    return {"custom": saved is not None, "style": effective, "standard": standard}


def _style_changes(body: Dict[str, Any], standard: dict) -> dict:
    """Only what differs from the standard (an organization keeps its changes, not a copy of the standard)."""
    changes = {k: {n: v for n, v in (body.get(k) or {}).items() if standard[k].get(n) != v} for k in standard if k in body}
    return {k: v for k, v in changes.items() if v}


def style_save(body: Dict[str, Any]) -> dict:
    from epc_arch.drawing import style_errors
    changes = _style_changes(body, _standard_style())
    errors = style_errors(changes or None)
    if errors:
        raise Invalid({f"style.{k}": v for k, v in errors.items()})
    data = repository.read(_slug())
    data["style"] = changes or None
    repository.write(_slug(), data)
    identity.audit_event("drawing_style_save", target="style", org_slug=_slug(), detail={"custom": bool(changes)})
    return style_view()


def style_reset() -> dict:
    data = repository.read(_slug())
    data["style"] = None
    repository.write(_slug(), data)
    return style_view()


# ---- what the engines read -----------------------------------------------------------------------------------------------------------------------------
def sheet_config(org_slug: str) -> Dict[str, dict]:
    """The sheets the organization changed, by format (those it did not are the standard): goes in the requests to the title block service."""
    return repository.read(org_slug)["formats"]


def drawing_style(org_slug: str) -> Optional[dict]:
    """What the organization changed of the pens and text heights of its drawings (only the changes), or None."""
    return repository.read(org_slug)["style"]
