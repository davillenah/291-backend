"""The plan as the person drew it, for a vector PDF: the picture of its page, cut to the frame of the recognized plan and put in an SVG of that frame, so that what is shown is the sheet itself (its fills, its colours, its tags)
and the walls, doors and windows found lie over it exactly. The page and the plan space are tied by the texts both have (a text that is once in the page and once in the plan says where a point of the page went);
when they cannot be tied well enough the plan is shown as the engine draws it."""
import base64
import io
from typing import Dict, List, Optional, Tuple

import numpy as np
import pypdfium2 as pdfium

from epc_arch.model import Architecture, Options, Text
from epc_arch.sources.pdf import page_texts

PIXELS_PER_POINT = 3.0                                    # of the page picture: 216 dpi
MIN_PAIRS = 4
MAX_MISFIT = 0.004                                        # of the side of the plan: how far a text may lie from where the fit puts it


def _once(texts: List[Text]) -> Dict[str, Text]:
    """The texts whose value is written once (the others cannot tell which is which)."""
    seen: Dict[str, List[Text]] = {}
    for t in texts:
        seen.setdefault(t.value.strip(), []).append(t)
    return {v: ts[0] for v, ts in seen.items() if len(ts) == 1 and v}


def _marks_texts(arch: Architecture) -> List[Text]:
    return [t for marks in arch.annotations.values() for t in marks.texts]


def fit(page: List[Text], plan: List[Text], side: float) -> Optional[Tuple[float, float, float]]:
    """`(k, tx, ty)` with `X = k·x + tx` and `Y = ty − k·y` from the page (y up) to the plan space (y down), or None when the texts do not agree on one."""
    a, b = _once(page), _once(plan)
    pairs = [(a[v].at, b[v].at) for v in a if v in b]
    if len(pairs) < MIN_PAIRS:
        return None
    rows, rhs = [], []
    for (x, y), (X, Y) in pairs:
        rows += [[x, 1.0, 0.0], [-y, 0.0, 1.0]]
        rhs += [X, Y]
    (k, tx, ty), *_ = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)
    if k <= 0:
        return None
    worst = max(max(abs(k * x + tx - X), abs(ty - k * y - Y)) for (x, y), (X, Y) in pairs)
    return (float(k), float(tx), float(ty)) if worst <= MAX_MISFIT * side else None


def _picture(page, tie: Tuple[float, float, float], size: Tuple[float, float]) -> bytes:
    """The PNG of the part of the page that the frame of the plan covers (paper white where the frame goes past the page)."""
    from PIL import Image

    k, tx, ty = tie
    W, H = size
    bitmap = page.render(scale=PIXELS_PER_POINT).to_pil().convert("RGB")
    s = PIXELS_PER_POINT
    left, right = (0.0 - tx) / k * s, (W - tx) / k * s
    top, bottom = (page.get_height() - ty / k) * s, (page.get_height() - (ty - H) / k) * s
    box = (int(round(left)), int(round(top)), int(round(right)), int(round(bottom)))
    canvas = Image.new("RGB", (max(box[2] - box[0], 1), max(box[3] - box[1], 1)), "white")
    canvas.paste(bitmap, (-box[0], -box[1]))
    out = io.BytesIO()
    canvas.save(out, "PNG", optimize=True)
    return out.getvalue()


def svg_of(arch: Architecture, data: bytes, options: Options) -> Optional[str]:
    """The SVG of the plan as drawn in the PDF (the frame of the plan, origin at 0,0), or None when it cannot be tied to the page."""
    try:
        page = pdfium.PdfDocument(data)[options.page]
        tie = fit(page_texts(page), _marks_texts(arch), max(arch.size))
        if tie is None:
            return None
        png = base64.b64encode(_picture(page, tie, arch.size)).decode("ascii")
    except Exception:                                      # noqa: BLE001 - whatever the page is, the plan is still shown as the engine draws it
        return None
    W, H = arch.size
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.2f}" height="{H:.2f}" viewBox="0 0 {W:.2f} {H:.2f}" data-source="{arch.source}">\n'
            f'<g id="ARQ-ORIGINAL" data-layer="arq.original"><image x="0" y="0" width="{W:.2f}" height="{H:.2f}" preserveAspectRatio="none" href="data:image/png;base64,{png}"/></g>\n</svg>\n')
