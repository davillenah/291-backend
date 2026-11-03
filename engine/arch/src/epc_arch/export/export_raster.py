"""PNG and PDF from the common drawing, with the same style as the SVG and the DXF. The PNG is grey, `dpi` dots per inch (300 by default); the PDF is vector (lines, fills and dashes as
PDF operators) with the base-14 Helvetica, the metric twin of Arial, so no font file is embedded or redistributed."""
import io
import math
import os
import zlib
from pathlib import Path
from typing import List, Optional

from PIL import Image, ImageDraw, ImageFont

from epc_arch.drawing import PAPER, ArcItem, Drawing, Poly, Style, TextItem, arc_points, dashes, hex_grey, load_style, text_width

FONT_DIRS = (os.environ.get("WINDIR", "C:/Windows") + "/Fonts", "/usr/share/fonts/truetype/msttcorefonts", "/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/dejavu", "/Library/Fonts")
PT = 72.0 / 25.4


def font_path(style: Style) -> Optional[str]:
    for d in FONT_DIRS:
        for f in style.font["files"]:
            p = Path(d) / f
            if p.exists():
                return str(p)
    return None


def _pieces(it, style: Style) -> List[List]:
    """The outline of an item as pieces of polyline, dashed by its linetype (a closed polygon's outline closes on itself)."""
    spec = style.layers[it.layer]
    pattern = style.linetypes[it.linetype or spec.linetype]
    if isinstance(it, ArcItem):
        return list(dashes(arc_points(it.c, it.r, it.start, it.end), pattern))
    return list(dashes(list(it.points), pattern, it.closed))


def _grey(hex_colour: str) -> int:
    return int(round(hex_grey(hex_colour) * 255))


def _stroke(draw: ImageDraw.ImageDraw, pieces, spec, ppm: float) -> None:
    w = max(1, int(round(spec.width * ppm)))
    for piece in pieces:
        if len(piece) > 1:
            draw.line([(p[0] * ppm, p[1] * ppm) for p in piece], fill=_grey(spec.hex), width=w, joint="curve")


def _paint_poly(draw: ImageDraw.ImageDraw, it: Poly, style: Style, ppm: float) -> None:
    spec = style.layers[it.layer]
    if it.fill:
        draw.polygon([(p[0] * ppm, p[1] * ppm) for p in it.points], fill=_grey(spec.hex if it.fill == "layer" else it.fill))
    if it.stroke and spec.width:
        _stroke(draw, _pieces(it, style), spec, ppm)


def _paint_text(draw: ImageDraw.ImageDraw, it: TextItem, style: Style, ppm: float, path: Optional[str]) -> None:
    spec = style.layers[it.layer]
    size = max(6, int(round(style.text_styles[it.style] * ppm)))
    font = ImageFont.truetype(path, size) if path else ImageFont.load_default()
    anchor = {"start": "ls", "middle": "ms", "end": "rs"}[it.anchor] if path else None
    draw.text((it.at[0] * ppm, it.at[1] * ppm), it.value, font=font, fill=_grey(spec.hex), anchor=anchor)


def to_png(d: Drawing, style: Optional[Style] = None, dpi: int = 300) -> bytes:
    style = style or load_style()
    ppm = dpi / 25.4
    img = Image.new("L", (int(round(d.size[0] * ppm)), int(round(d.size[1] * ppm))), _grey(PAPER))
    draw = ImageDraw.Draw(img)
    path = font_path(style)
    for name in d.layers_used():
        for it in d.of(name):
            if isinstance(it, Poly):
                _paint_poly(draw, it, style, ppm)
            elif isinstance(it, ArcItem):
                _stroke(draw, _pieces(it, style), style.layers[name], ppm)
            else:
                _paint_text(draw, it, style, ppm, path)
    buf = io.BytesIO()
    img.save(buf, "PNG", dpi=(dpi, dpi))
    return buf.getvalue()


def _pdf_path(pts, H: float, close: bool) -> str:
    ops = [f"{pts[0][0] * PT:.3f} {(H - pts[0][1]) * PT:.3f} m"] + [f"{p[0] * PT:.3f} {(H - p[1]) * PT:.3f} l" for p in pts[1:]]
    return " ".join(ops) + (" h" if close else "")


def _pdf_dash(pattern) -> str:
    return ("[" + " ".join(f"{v * PT:.3f}" for v in pattern) + "] 0 d") if pattern else "[] 0 d"


def _pdf_pen(it, style: Style) -> str:
    spec = style.layers[it.layer]
    return f"{hex_grey(spec.hex):.3f} G {spec.width * PT:.3f} w {_pdf_dash(style.linetypes[it.linetype or spec.linetype])}"


def _pdf_poly(it: Poly, style: Style, H: float) -> List[str]:
    spec = style.layers[it.layer]
    pts = list(it.points)
    out = []
    if it.fill:
        out.append(f"{hex_grey(spec.hex if it.fill == 'layer' else it.fill):.3f} g {_pdf_path(pts, H, True)} f")
    if it.stroke and spec.width:
        out += [_pdf_pen(it, style), f"{_pdf_path(pts, H, it.closed)} S"]
    return out


def _bezier_arc(it: ArcItem, H: float) -> str:
    """The arc as cubic Beziers of at most 90 degrees each, so that a PDF reader sees curves (as it does for any CAD export) and not a polyline."""
    span = (it.end - it.start) % 360.0 or 360.0
    n = max(1, int(math.ceil(span / 90.0)))
    step = math.radians(span / n)
    k = 4.0 / 3.0 * math.tan(step / 4.0)
    pt = lambda a, r=it.r: (it.c[0] + r * math.cos(a), it.c[1] + r * math.sin(a))                  # noqa: E731
    out = []
    for i in range(n):
        a0, a1 = math.radians(it.start) + i * step, math.radians(it.start) + (i + 1) * step
        p0, p3 = pt(a0), pt(a1)
        p1 = (p0[0] - k * it.r * math.sin(a0), p0[1] + k * it.r * math.cos(a0))
        p2 = (p3[0] + k * it.r * math.sin(a1), p3[1] - k * it.r * math.cos(a1))
        if i == 0:
            out.append(f"{p0[0] * PT:.3f} {(H - p0[1]) * PT:.3f} m")
        out.append(" ".join(f"{q[0] * PT:.3f} {(H - q[1]) * PT:.3f}" for q in (p1, p2, p3)) + " c")
    return " ".join(out)


def _pdf_arc(it: ArcItem, style: Style, H: float) -> List[str]:
    return [_pdf_pen(it, style), f"{_bezier_arc(it, H)} S"]


def _pdf_text(it: TextItem, style: Style, H: float) -> List[str]:
    spec = style.layers[it.layer]
    h = style.text_styles[it.style]
    w = text_width(it.value, h)
    x = it.at[0] - {"start": 0.0, "middle": w / 2, "end": w}[it.anchor]
    raw = it.value.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").decode("latin-1")
    font = "F2" if it.bold else "F1"
    return [f"{hex_grey(spec.hex):.3f} g BT /{font} {h * PT:.3f} Tf {x * PT:.3f} {(H - it.at[1]) * PT:.3f} Td ({raw}) Tj ET"]


def to_pdf(d: Drawing, style: Optional[Style] = None) -> bytes:
    style = style or load_style()
    W, H = d.size
    ops: List[str] = []
    for it in [i for n in d.layers_used() for i in d.of(n)]:
        if isinstance(it, Poly):
            ops += _pdf_poly(it, style, H)
        elif isinstance(it, ArcItem):
            ops += _pdf_arc(it, style, H)
        else:
            ops += _pdf_text(it, style, H)
    stream = zlib.compress(chr(10).join(ops).encode("latin-1"))
    page = f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W * PT:.3f} {H * PT:.3f}] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>"
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>", page.encode(),
            b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, o in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + o + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets))
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()
