"""python -m epc_arch.cli_v2 PLAN --out DIR [--formats svg,dxf,png,pdf] [--sheet A1] [--scale 100] [--dpi 300]

Reads the plan with the current engine and writes it with the v2 exporters, one set of files per floor: `<stem>.<level>.plan.<ext>`. Also writes `run_manifest.json`."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from epc_arch import ArchError, Options
from epc_arch.drawing import build_drawing
from epc_arch.export.export_dxf import to_dxf
from epc_arch.export.export_raster import to_pdf, to_png
from epc_arch.export.export_svg import to_svg
from epc_arch.pipeline import recognize_sheet

WRITERS = {"svg": lambda d, a: to_svg(d).encode("utf-8"), "dxf": lambda d, a: to_dxf(d).encode("utf-8"), "png": lambda d, a: to_png(d, dpi=a.dpi), "pdf": lambda d, a: to_pdf(d)}


def _tag(result, position: int) -> str:
    level = result.architecture.level
    return f"L{level.index}" if level and level.index is not None else f"plan{position}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="epc_arch.cli_v2")
    ap.add_argument("plan")
    ap.add_argument("--out", default="out/v2")
    ap.add_argument("--formats", default="svg,dxf,png,pdf")
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--scale", type=int, default=None)
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--page", type=int, default=0)
    a = ap.parse_args(argv)
    src, out = Path(a.plan), Path(a.out)
    formats = [f.strip() for f in a.formats.split(",") if f.strip()]
    if any(f not in WRITERS for f in formats):
        print("ERROR formats must be among " + ",".join(WRITERS), file=sys.stderr)
        return 1
    data = src.read_bytes()
    try:
        sheet = recognize_sheet(data, src.name, Options(page=a.page, background=False))
    except ArchError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for i, r in enumerate(sheet.levels, 1):
        d = build_drawing(r.architecture, sheet=a.sheet, scale=a.scale)
        for f in formats:
            name = f"{src.stem}.{_tag(r, i)}.plan.{f}"
            (out / name).write_bytes(WRITERS[f](d, a))
            written.append(name)
    manifest = {"engine": "epc_arch v2", "input": src.name, "input_sha256": hashlib.sha256(data).hexdigest(), "formats": formats, "sheet": a.sheet, "scale": a.scale, "outputs": written}
    (out / "run_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"OK {len(sheet.levels)} plan(s) -> {out}: {', '.join(written)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
