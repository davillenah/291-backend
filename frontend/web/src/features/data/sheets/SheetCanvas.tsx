import { PointerEvent as ReactPointerEvent, useMemo, useRef, useState } from "react";
import { bboxOf, Geometry, moveElement, moveEndpoint, penWidth, SheetConfig, SheetElement, snap, symbolBox } from "./sheetModel";

type Drag = { id: string; mode: "move" | "p1" | "p2" | "size"; from: [number, number]; orig: SheetElement };

const HIT = 3;                                   // mm: how near a click has to be to a line to take it
const ACCENT = "#2563eb";

/** The sheet as the engine draws it (the picture) with, over the title block, a hit area for each of its elements: click to select, drag to move, drag the handles to change an end or a size. */
export default function SheetCanvas({ svg, geometry, config, selected, view, onSelect, onChange, onCommit }: {
  svg: string; geometry: Geometry; config: SheetConfig; selected: string | null; view: "block" | "sheet";
  onSelect: (id: string | null) => void; onChange: (el: SheetElement) => void; onCommit: () => void;
}) {
  const ref = useRef<SVGSVGElement>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const [W, H] = geometry.size;
  const [bx, by] = geometry.block;
  const [bw, bh, mh] = geometry.block_size;
  const href = useMemo(() => "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg), [svg]);
  const box = view === "block" ? [bx - 8, by - mh - 8, bw + 16, bh + mh + 16] : [0, 0, W, H];
  const inBlock = (e: { clientX: number; clientY: number }): [number, number] => {
    const el = ref.current;
    const m = el?.getScreenCTM();
    if (!el || !m) return [0, 0];
    const p = el.createSVGPoint();
    p.x = e.clientX; p.y = e.clientY;
    const q = p.matrixTransform(m.inverse());
    return [q.x - bx, q.y - by];
  };
  const down = (el: SheetElement, mode: Drag["mode"]) => (e: ReactPointerEvent) => {
    e.stopPropagation();
    (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
    onSelect(el.id);
    setDrag({ id: el.id, mode, from: inBlock(e), orig: el });
  };
  const move = (e: ReactPointerEvent) => {
    if (!drag) return;
    const [x, y] = inBlock(e);
    const { orig } = drag;
    if (drag.mode === "move") onChange(moveElement(orig, snap(x - drag.from[0]), snap(y - drag.from[1])));
    else if (drag.mode === "size") onChange({ ...orig, w: Math.max(1, snap(x - (orig.x ?? 0))), h: Math.max(1, snap(y - (orig.y ?? 0))) });
    else onChange(moveEndpoint(orig, drag.mode === "p1" ? 1 : 2, x, y));
  };
  const up = () => { if (drag) { setDrag(null); onCommit(); } };
  const els = config.block.elements;
  const order = [...els.filter((e) => e.kind === "rect" || e.kind === "line"), ...els.filter((e) => e.kind !== "rect" && e.kind !== "line")];      // the small things on top, so they can be taken
  const picked = els.find((e) => e.id === selected) ?? null;
  return (
    <svg ref={ref} className="sheet-canvas" viewBox={box.join(" ")} role="img" aria-label="sheet" onPointerMove={move} onPointerUp={up} onPointerCancel={up} onPointerDown={() => onSelect(null)}>
      <image href={href} x={0} y={0} width={W} height={H} />
      <g transform={`translate(${bx} ${by})`}>
        {order.map((e) => <Hit key={e.id} e={e} on={e.id === selected} pens={config.pens} onDown={down(e, "move")} />)}
        {picked && <Selection e={picked} onHandle={(mode) => down(picked, mode)} />}
      </g>
    </svg>
  );
}

function Hit({ e, on, pens, onDown }: { e: SheetElement; on: boolean; pens: SheetConfig["pens"]; onDown: (ev: ReactPointerEvent) => void }) {
  const mark = on ? { stroke: ACCENT, strokeOpacity: 0.9 } : { stroke: "transparent" };
  const common = { onPointerDown: onDown, style: { cursor: "move" } as const, vectorEffect: "non-scaling-stroke" as const };
  if (e.kind === "line") return <line x1={e.x1} y1={e.y1} x2={e.x2} y2={e.y2} {...mark} strokeWidth={on ? Math.max(penWidth(e, pens), 0.5) + 0.4 : HIT} pointerEvents="stroke" {...common} />;
  if (e.kind === "rect") return <rect x={e.x} y={e.y} width={e.w} height={e.h} fill="none" {...mark} strokeWidth={on ? 1 : HIT} pointerEvents="stroke" {...common} />;
  if (e.kind === "symbol") {
    const b = symbolBox(e.svg ?? "");
    return <rect x={b.x + (e.dx ?? 0) - 1} y={b.y + (e.dy ?? 0) - 1} width={b.w + 2} height={b.h + 2} fill="transparent" {...mark} strokeWidth={on ? 0.4 : 0} strokeDasharray="1 1" {...common} />;
  }
  const b = bboxOf(e);
  return <rect x={b.x} y={b.y} width={Math.max(b.w, 1)} height={Math.max(b.h, 1)} fill={on ? "rgba(37,99,235,0.08)" : "transparent"} {...mark} strokeWidth={on ? 0.3 : 0} strokeDasharray={e.kind === "logo" ? "1 1" : undefined} {...common} />;
}

/** The handles of the selected element: the ends of a line, the corner of a rectangle or of a logo box. */
function Selection({ e, onHandle }: { e: SheetElement; onHandle: (mode: Drag["mode"]) => (ev: ReactPointerEvent) => void }) {
  const dot = (x: number, y: number, mode: Drag["mode"], key: string, cursor: string) => (
    <circle key={key} cx={x} cy={y} r={1.1} fill="#fff" stroke={ACCENT} strokeWidth={0.4} style={{ cursor }} onPointerDown={onHandle(mode)} data-handle={key} />
  );
  if (e.kind === "line") return <>{dot(e.x1 ?? 0, e.y1 ?? 0, "p1", "p1", "crosshair")}{dot(e.x2 ?? 0, e.y2 ?? 0, "p2", "p2", "crosshair")}</>;
  if ((e.kind === "rect" || e.kind === "logo") && e.w != null && e.h != null) return dot((e.x ?? 0) + e.w, (e.y ?? 0) + e.h, "size", "size", "nwse-resize");
  return null;
}
