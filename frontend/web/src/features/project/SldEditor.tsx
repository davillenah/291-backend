import { useEffect, useRef, useState } from "react";
import { BoardRow, JSON_HEADERS, Key, SldView, State, api, errorText, useApi, useI18n } from "@epc/ui";

type Mode = "circuit" | "all";
type Look = "sheet" | "bare";                         // the sheet (frame, title block, table) or just the diagram
interface Typical { id: string; name: { es: string; en: string }; count: number; max: number; load: number; unit: string; length_m: number; group: boolean }
interface Sym { id: string; name_es: string; name_en: string; tags: string[] }
interface Box { x: number; y: number; w: number; h: number }
interface Entry { n: number; at: string; kind: string; summary: string; message: string; commit: string }
interface History { pending: Entry[]; done: Entry[]; git: boolean }
const CABLE_FIELDS = ["cable_type", "method", "insulation", "material"] as const;          // the selects of the cable of a circuit; its length is a number
/** What is selected in the drawing: a device of a circuit (`part` sym, at its place in the chain) or the cable of a circuit. */
interface Selected { tag: string; part: "sym" | "cable"; idx: number; shown: string }
interface Menu { x: number; y: number; sel: Selected | null }
export interface Layout { all: [number, number]; circuits: Record<string, [number, number]> }

/** The translation a group of the diagram carries (what the generator wrote, or what was dragged): [dx, dy] in millimetres of the sheet. */
export const translateOf = (el: Element | null): [number, number] => {
  const m = /translate\(\s*(-?[\d.]+)[\s,]+(-?[\d.]+)\s*\)/.exec(el?.getAttribute("transform") ?? "");
  return m ? [parseFloat(m[1]), parseFloat(m[2])] : [0, 0];
};

const round = (n: number) => Math.round(n * 100) / 100;

/** Where everything is now, read from the drawing itself: the set and every circuit that hangs from the bar. */
export function layoutOf(svg: Element): Layout {
  const circuits: Layout["circuits"] = {};
  svg.querySelectorAll("g[data-circuit]").forEach((g) => { circuits[g.getAttribute("data-circuit") ?? ""] = [translateOf(g)[0], 0]; });
  return { all: translateOf(svg.querySelector("g[data-block]")), circuits };
}

/** The SVG as text into a clean element: nothing that could run (scripts, handlers) is kept. */
export function parseSvg(text: string): SVGSVGElement | null {
  const doc = new DOMParser().parseFromString(text, "image/svg+xml");
  const root = doc.documentElement;
  if (!root || root.localName !== "svg" || doc.querySelector("parsererror")) return null;
  root.querySelectorAll("script, foreignObject").forEach((x) => x.remove());
  [root, ...Array.from(root.querySelectorAll("*"))].forEach((el) => { for (const a of Array.from(el.attributes)) if (/^on/i.test(a.name)) el.removeAttribute(a.name); });
  return document.importNode(root, true) as unknown as SVGSVGElement;
}

/** Whether a file of the engineering workspace is a diagram this editor works on: the single-line sheets of a board (not the table sheet). */
export const isEditableSld = (f: { name: string; ext: string; what: string }) => f.what === "diagram" && f.ext === ".svg" && /^SLD_/.test(f.name) && !f.name.endsWith("_TABLA");

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const MOVED = 3;                                       // pixels the mouse must go before a click becomes a drag

/** The viewBox of the drawing as a box: the one it has or, without it, its width and height. */
function boxOf(svg: SVGSVGElement): Box | null {
  const [x, y, w0, h0] = (svg.getAttribute("viewBox") ?? "").split(/[\s,]+/).map(parseFloat);
  if (w0 > 0 && h0 > 0) return { x: x || 0, y: y || 0, w: w0, h: h0 };
  const w = parseFloat(svg.getAttribute("width") ?? ""), h = parseFloat(svg.getAttribute("height") ?? "");
  return w > 0 && h > 0 ? { x: 0, y: 0, w, h } : null;
}

/** The box (in the units of the drawing) that a screen rectangle of an element covers: where the diagram alone is, to fit the view to it. */
function boxOnScreen(svg: SVGSVGElement, el: Element): Box | null {
  const m = svg.getScreenCTM?.();
  const r = el.getBoundingClientRect();
  if (!m || !r.width || !r.height) return null;
  const inv = m.inverse(), a = new DOMPoint(r.left, r.top).matrixTransform(inv), b = new DOMPoint(r.right, r.bottom).matrixTransform(inv);
  const pad = Math.max(b.x - a.x, b.y - a.y) * 0.04;
  return { x: a.x - pad, y: a.y - pad, w: b.x - a.x + 2 * pad, h: b.y - a.y + 2 * pad };
}

/** A single-line diagram (SVG) worked on like the plans: zoom with the wheel, move the view by dragging the background, a right-click menu, the sheet or just the diagram. Each circuit that hangs from the bar can be
 *  dragged sideways and the whole set in both directions; a click on a device changes its symbol and a click on a cable its properties; a standardized circuit can be added. Save keeps the positions and the
 *  diagram is drawn again (calculation, memo, DXF and PDF too); Cancel goes back. */
export default function SldEditor({ client, code, path, name, canWrite, focused = false, onFocus }: { client: string; code: string; path: string; name: string; canWrite: boolean; focused?: boolean; onFocus?: (on: boolean) => void }) {
  const { t, lang } = useI18n();
  const base = `/projects/${client}/${code}`;
  const boards = useApi<BoardRow[]>(`${base}/sld/boards`);
  const board = boards.data?.find((b) => b.file && b.file === name.replace(/^SLD_/, "").replace(/_H\d+$/, ""));
  const host = useRef<HTMLDivElement>(null);
  const drag = useRef<{ kind: "circuit" | "all" | "pan"; g: Element | null; tag: string; x: number; y: number; at: [number, number]; kx: number; ky: number; from: Box | null; moved: boolean; hit: Selected | null } | null>(null);
  const sheet = useRef<Box | null>(null);               // the viewBox of the whole sheet
  const [view, setView] = useState<Box | null>(null);
  const [look, setLook] = useState<Look>("sheet");
  const [hrev, setHrev] = useState(0);                       // bumped when the history changes
  const [mode, setMode] = useState<Mode>("circuit");
  const [text, setText] = useState("");
  const [rev, setRev] = useState(0);
  const [nonce, setNonce] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [adding, setAdding] = useState(false);              // the panel to add a standardized circuit
  const [form, setForm] = useState({ id: "", count: "", load: "", length: "" });
  const [sel, setSel] = useState<Selected | null>(null);
  const [menu, setMenu] = useState<Menu | null>(null);
  const [filter, setFilter] = useState("");
  const [choice, setChoice] = useState("");
  const typicals = useApi<Typical[]>(adding ? `${base}/sld/typicals` : null);
  const library = useApi<Sym[]>(sel?.part === "sym" ? `${base}/sld/symbols` : null);
  const history = useApi<History>(board ? `${base}/sld/history?board=${encodeURIComponent(board.id)}&h=${hrev}` : null);
  const detail = useApi<SldView>(sel?.part === "cable" && board ? `${base}/sld?board=${encodeURIComponent(board.id)}&h=${hrev}` : null);
  const circuit = detail.data?.input.circuits.find((c) => c.tag === sel?.tag);
  useEffect(() => {                                              // the form of the cable starts with what the circuit has
    if (circuit) setProps({ cable_type: circuit.cable_type ?? "", method: circuit.method ?? "", insulation: circuit.insulation ?? "", material: circuit.material ?? "", kind: circuit.kind ?? "auto", length_m: String(circuit.length_m ?? "") });
  }, [circuit?.tag, detail.data]);          // eslint-disable-line react-hooks/exhaustive-deps
  const [confirming, setConfirming] = useState(false);            // the box that asks what was changed and why (like the message of a commit)
  const [note, setNote] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const [props, setProps] = useState<Record<string, string>>({});          // the cable of the circuit selected, as it is being edited
  const [pieces, setPieces] = useState(-1);                   // how many circuits the drawing can move (-1: not read yet; 0: it was drawn before they could be moved)

  useEffect(() => {
    let live = true;
    fetch(`/api${base}/engineering/svg?path=${encodeURIComponent(path)}`, { credentials: "same-origin", cache: "no-store" }).then((r) => r.text()).then((x) => live && setText(x)).catch(() => live && setMsg(t("eng.sld.loadFailed")));
    return () => { live = false; };
  }, [base, path, rev]);          // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {                                              // the drawing goes in as it came: a fresh copy each time (also what Cancel does)
    const el = host.current;
    if (!el) return;
    el.replaceChildren();
    const svg = text ? parseSvg(text) : null;
    if (svg) {
      sheet.current = boxOf(svg);
      svg.removeAttribute("width"); svg.removeAttribute("height");
      el.appendChild(svg);
    }
    setView(sheet.current);
    setLook("sheet");
    setSel(null); setMenu(null);
    setPieces(svg ? svg.querySelectorAll("g[data-circuit]").length : -1);
    setDirty(false);
  }, [text, nonce]);

  useEffect(() => {                                              // the view of the drawing: a viewBox
    const svg = host.current?.querySelector("svg");
    if (svg && view) svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
  }, [view, text, nonce]);

  useEffect(() => {                                              // what is selected is marked in the drawing
    host.current?.querySelectorAll(".sel").forEach((x) => x.classList.remove("sel"));
    if (!sel) return;
    const g = Array.from(host.current?.querySelectorAll("g.sym[data-tag]") ?? []).find((x) => x.getAttribute("data-tag") === sel.tag && x.getAttribute("data-idx") === String(sel.part === "cable" ? "cable" : sel.idx));
    g?.classList.add("sel");
  }, [sel, text, nonce]);

  const svgEl = () => host.current?.querySelector("svg") as SVGSVGElement | null;
  const toUser = (cx: number, cy: number): [number, number] => {
    const svg = svgEl(), m = svg?.getScreenCTM?.();
    if (!svg || !m) return [cx, cy];
    const p = new DOMPoint(cx, cy).matrixTransform(m.inverse());
    return [p.x, p.y];
  };
  const zoomBy = (f: number, at: [number, number]) => setView((v) => (v ? { x: at[0] - (at[0] - v.x) * f, y: at[1] - (at[1] - v.y) * f, w: v.w * f, h: v.h * f } : v));
  const fit = (to: Look = look) => {
    const svg = svgEl();
    const diagram = svg?.querySelector("g[data-block]");
    setView(to === "bare" && svg && diagram ? boxOnScreen(svg, diagram) ?? sheet.current : sheet.current);
  };
  const lookAt = (to: Look) => { setLook(to); window.setTimeout(() => fit(to), 0); };          // after the sheet is drawn (or hidden) the view fits what is left

  const wheel = useRef((e: WheelEvent) => { void e; });
  wheel.current = (e: WheelEvent) => { e.preventDefault(); zoomBy(e.deltaY > 0 ? 1.15 : 1 / 1.15, toUser(e.clientX, e.clientY)); };
  useEffect(() => {                                              // React's own wheel handler is passive and cannot stop the page scroll: this one is native
    const el = host.current;
    if (!el) return;
    const h = (e: WheelEvent) => wheel.current(e);
    el.addEventListener("wheel", h, { passive: false });
    return () => el.removeEventListener("wheel", h);
  }, [boards.data, boards.loading]);          // the canvas is there once the boards are read

  const scaleOf = (g: Element): [number, number] => {          // millimetres of the sheet per pixel of the screen where the group lives
    const m = (g.parentNode as SVGGraphicsElement | null)?.getScreenCTM?.();
    return m && m.a && m.d ? [1 / m.a, 1 / m.d] : [1, 1];
  };
  const hitOf = (target: Element): Selected | null => {
    const g = target.closest("g.sym[data-tag]");
    if (!g) return null;
    const idx = g.getAttribute("data-idx") ?? "0";
    return { tag: g.getAttribute("data-tag") ?? "", part: idx === "cable" ? "cable" : "sym", idx: idx === "cable" ? 0 : Number(idx), shown: g.getAttribute("data-sid") ?? "" };
  };
  const start = (e: React.MouseEvent) => {
    setMenu(null);
    if (e.button !== 0) return;
    const target = e.target as Element;
    const grab = canWrite ? (mode === "circuit" ? target.closest("g[data-circuit]") : target.closest("g[data-block]")) : null;
    e.preventDefault();
    const hit = hitOf(target);
    if (grab) {
      const [kx, ky] = scaleOf(grab);
      drag.current = { kind: mode, g: grab, tag: grab.getAttribute("data-circuit") ?? "", x: e.clientX, y: e.clientY, at: translateOf(grab), kx, ky, from: null, moved: false, hit };
    } else {
      const [kx, ky] = scaleOf(svgEl() as Element);                       // the background: the view is moved
      drag.current = { kind: "pan", g: null, tag: "", x: e.clientX, y: e.clientY, at: [0, 0], kx, ky, from: view, moved: false, hit: null };
    }
  };
  const move = (e: React.MouseEvent) => {
    const d = drag.current;
    if (!d) return;
    if (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) < MOVED) return;
    d.moved = true;
    if (d.kind === "pan" && d.from) { setView({ ...d.from, x: d.from.x - (e.clientX - d.x) * d.kx, y: d.from.y - (e.clientY - d.y) * d.ky }); return; }
    if (!d.g) return;
    const dx = round(d.at[0] + (e.clientX - d.x) * d.kx);
    const dy = d.kind === "all" ? round(d.at[1] + (e.clientY - d.y) * d.ky) : 0;
    const apply = (el: Element) => el.setAttribute("transform", `translate(${dx.toFixed(2)},${dy.toFixed(2)})`);
    if (d.kind === "all") apply(d.g);
    else Array.from(host.current?.querySelectorAll("g[data-circuit]") ?? []).filter((g) => g.getAttribute("data-circuit") === d.tag).forEach(apply);          // a circuit may have several pieces (the branch and its output): they move together
    setDirty(true);
  };
  const end = () => {
    const d = drag.current;
    drag.current = null;
    if (d && !d.moved && d.hit && canWrite) { setSel(d.hit); setChoice(""); }          // a click, not a drag: the device (or the cable) is selected
    else if (d && !d.moved && !d.hit) setSel(null);
  };
  const context = (e: React.MouseEvent) => {
    e.preventDefault();
    drag.current = null;
    const hit = hitOf(e.target as Element);
    if (hit && canWrite) setSel(hit);
    setMenu({ x: e.clientX, y: e.clientY, sel: hit });
  };
  useEffect(() => {
    if (!menu) return;
    const close = () => setMenu(null);
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    window.addEventListener("click", close); window.addEventListener("keydown", key);
    return () => { window.removeEventListener("click", close); window.removeEventListener("keydown", key); };
  }, [menu]);

  const cancel = () => { setNonce((n) => n + 1); setMsg(""); };
  /** Draw the diagram again (the DXF and the PDF too) and wait for it; the drawing on the screen is then the new one. */
  const redraw = async () => {
    if (!board) return;
    await api(`${base}/sld/generate?diagrams=sld&refresh=true&board=${encodeURIComponent(board.id)}`, { method: "POST" });          // the calculation, the memo and the diagram, from what the board has now
    for (let i = 0; i < 180; i++) {
      const s = await api<{ state: string }>(`${base}/sld/status?board=${encodeURIComponent(board.id)}`);
      if (s.state !== "running") break;
      await sleep(1000);
    }
    setRev((r) => r + 1);
    setHrev((n) => n + 1);
  };
  const run = async (work: () => Promise<void>, done: string) => {
    setBusy(true); setMsg("");
    try { await work(); if (done) setMsg(done); } catch (e) { setMsg(errorText(e)); }          // an empty `done`: the work said what happened itself
    setBusy(false);
  };
  const keepMoves = async () => {                              // what was moved is kept before anything else changes the drawing
    const svg = svgEl();
    if (dirty && svg && board) await api(`${base}/sld/layout?board=${encodeURIComponent(board.id)}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(layoutOf(svg)) });
  };
  const save = () => run(async () => { await keepMoves(); await redraw(); }, t("eng.sld.saved"));
  const undo = () => run(async () => {
    if (!board) return;
    const done = await api<{ undone: Entry }>(`${base}/sld/history/undo?board=${encodeURIComponent(board.id)}`, { method: "POST" });
    setSel(null);
    await redraw();
    setMsg(`${t("eng.sld.undone")}: ${done.undone.summary}`);
  }, "");
  const confirm = () => run(async () => {
    if (!board) return;
    await keepMoves();
    const done = await api<{ confirmed: number; commit: string }>(`${base}/sld/history/confirm?board=${encodeURIComponent(board.id)}`, { method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ message: note }) });
    setConfirming(false); setNote(""); setHrev((n) => n + 1);
    setMsg(done.commit ? `${t("eng.sld.confirmed")} (git ${done.commit})` : t("eng.sld.confirmed"));
  }, "");
  const applyCable = () => run(async () => {
    if (!sel || !board) return;
    await keepMoves();
    const body: Record<string, unknown> = { circuit: sel.tag, kind: props.kind };
    for (const k of CABLE_FIELDS) body[k] = props[k] ?? "";
    if (props.length_m !== "" && Number(props.length_m.replace(",", ".")) !== circuit?.length_m) body.length_m = Number(props.length_m.replace(",", "."));
    await api(`${base}/sld/circuit?board=${encodeURIComponent(board.id)}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(body) });
    await redraw();
  }, t("eng.sld.changed"));
  const addTypical = () => run(async () => {
    const chosen = typicals.data?.find((x) => x.id === form.id) ?? typicals.data?.[0];
    if (!chosen || !board) return;
    await keepMoves();
    const num = (v: string) => (v.trim() === "" ? undefined : Number(v.replace(",", ".")));
    await api(`${base}/sld/typicals?board=${encodeURIComponent(board.id)}`, { method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ id: chosen.id, count: num(form.count), load: num(form.load), length_m: num(form.length), lang }) });
    setAdding(false);
    await redraw();
  }, t("eng.sld.added"));
  const changeSymbol = (symbol: string) => run(async () => {
    if (!sel || sel.part !== "sym" || !board) return;
    await keepMoves();
    await api(`${base}/sld/symbol?board=${encodeURIComponent(board.id)}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ circuit: sel.tag, index: sel.idx, had: sel.shown, symbol }) });
    setSel(null);
    await redraw();
  }, t("eng.sld.changed"));

  if (!boards.data && boards.loading) return <State loading />;
  const editable = canWrite && !!board;
  const first = typicals.data?.find((x) => x.id === (form.id || typicals.data?.[0]?.id));
  return (
    <div className={"sldstage" + (focused ? " focused" : "")}>
      <div className="sldtools row" role="toolbar" aria-label={t("eng.sld.tools")}>
        {editable && (
          <div className="segmented" role="group" aria-label={t("eng.sld.mode")}>
            <button className={mode === "circuit" ? "on" : ""} aria-pressed={mode === "circuit"} onClick={() => setMode("circuit")}>{t("eng.sld.moveCircuits")}</button>
            <button className={mode === "all" ? "on" : ""} aria-pressed={mode === "all"} onClick={() => setMode("all")}>{t("eng.sld.moveAll")}</button>
          </div>
        )}
        <div className="segmented" role="group" aria-label={t("eng.sld.look")}>
          <button className={look === "sheet" ? "on" : ""} aria-pressed={look === "sheet"} onClick={() => lookAt("sheet")}>{t("eng.sld.sheet")}</button>
          <button className={look === "bare" ? "on" : ""} aria-pressed={look === "bare"} onClick={() => lookAt("bare")}>{t("eng.sld.bare")}</button>
        </div>
        {editable && <button className={adding ? "on" : ""} aria-pressed={adding} onClick={() => setAdding(!adding)} disabled={busy}>{t("eng.sld.addTypical")}</button>}
        <button onClick={() => { const svg = svgEl(), r = svg?.getBoundingClientRect(); zoomBy(1 / 1.25, view ? [view.x + view.w / 2, view.y + view.h / 2] : toUser(r?.left ?? 0, r?.top ?? 0)); }}>{t("eng.zoomIn")}</button>
        <button onClick={() => zoomBy(1.25, view ? [view.x + view.w / 2, view.y + view.h / 2] : [0, 0])}>{t("eng.zoomOut")}</button>
        <button onClick={() => fit()}>{t("eng.fit")}</button>
        {onFocus && <button className={focused ? "on" : ""} aria-pressed={focused} onClick={() => onFocus(!focused)}>{t(focused ? "eng.sld.shrink" : "eng.sld.enlarge")}</button>}
        <span className="grow" />
        {editable && <>
          {msg && <span className="muted small" role="status">{msg}</span>}
          {dirty && !busy && <span className="muted small">{t("eng.sld.unsaved")}</span>}
          <button onClick={cancel} disabled={!dirty || busy}>{t("projects.cancel")}</button>
          <button onClick={save} disabled={!dirty || busy}>{busy ? t("eng.sld.drawing") : t("eng.sld.applyDraw")}</button>
          <button onClick={undo} disabled={busy || !history.data?.pending.length} title={history.data?.pending[(history.data?.pending.length ?? 1) - 1]?.summary ?? ""}>{t("eng.sld.undo")}</button>
          <button className="primary" onClick={() => setConfirming(true)} disabled={busy || (!history.data?.pending.length && !dirty)}>{t("eng.sld.confirm")}{history.data?.pending.length ? ` (${history.data.pending.length})` : ""}</button>
          <button className={showHistory ? "on" : ""} aria-pressed={showHistory} onClick={() => setShowHistory(!showHistory)}>{t("eng.sld.history")}</button>
        </>}
      </div>
      {editable && adding && (
        <div className="sldpanel" role="group" aria-label={t("eng.sld.addTypical")}>
          <b>{t("eng.sld.typical")}</b>
          <select value={form.id || typicals.data?.[0]?.id || ""} onChange={(e) => setForm({ ...form, id: e.target.value })} aria-label={t("eng.sld.typical")}>
            {(typicals.data ?? []).map((x) => <option key={x.id} value={x.id}>{x.name[lang === "en" ? "en" : "es"]}</option>)}
          </select>
          <label className="small">{t("eng.sld.typCount")} <input value={form.count} placeholder={String(first?.count ?? "")} inputMode="numeric" onChange={(e) => setForm({ ...form, count: e.target.value })} aria-label={t("eng.sld.typCount")} style={{ width: 70 }} /></label>
          <label className="small">{t("eng.sld.typLoad")} <input value={form.load} placeholder={String(first?.load ?? "")} inputMode="decimal" onChange={(e) => setForm({ ...form, load: e.target.value })} aria-label={t("eng.sld.typLoad")} style={{ width: 80 }} /></label>
          <label className="small">{t("eng.sld.typLength")} <input value={form.length} placeholder={String(first?.length_m ?? "")} inputMode="decimal" onChange={(e) => setForm({ ...form, length: e.target.value })} aria-label={t("eng.sld.typLength")} style={{ width: 80 }} /></label>
          <button className="primary" onClick={addTypical} disabled={busy || !typicals.data}>{t("eng.sld.typAdd")}</button>
        </div>
      )}
      {editable && confirming && (
        <div className="sldpanel" role="group" aria-label={t("eng.sld.confirm")}>
          <b>{t("eng.sld.confirm")}</b>
          <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>{(history.data?.pending ?? []).map((e) => <li key={e.n}>{e.summary}</li>)}</ul>
          <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} placeholder={t("eng.sld.why")} aria-label={t("eng.sld.why")} style={{ flex: 1, minWidth: 260 }} />
          {history.data?.git && <span className="muted small">{t("eng.sld.gitNote")}</span>}
          <button className="primary" onClick={confirm} disabled={busy || note.trim().length < 3}>{t("eng.sld.confirm")}</button>
          <button onClick={() => setConfirming(false)}>{t("projects.cancel")}</button>
        </div>
      )}
      {editable && showHistory && (
        <div className="sldpanel" role="group" aria-label={t("eng.sld.history")}>
          <b>{t("eng.sld.history")}</b>
          {(history.data?.done ?? []).length === 0 ? <span className="muted small">{t("eng.sld.noHistory")}</span>
            : <ul className="small" style={{ margin: 0, paddingLeft: 18, maxHeight: 140, overflow: "auto", flexBasis: "100%" }}>{history.data!.done.map((e) => <li key={e.n}><b>{e.message}</b> · {e.summary} <span className="muted">{e.at}{e.commit ? ` · git ${e.commit}` : ""}</span></li>)}</ul>}
        </div>
      )}
      {editable && pieces === 0 && <div className="alert warn">{t("eng.sld.old")} <button onClick={() => run(redraw, t("eng.sld.saved"))} disabled={busy}>{busy ? t("eng.sld.drawing") : t("eng.sld.redraw")}</button></div>}
      <div className="sldwork">
        <div className={"sldcanvas " + look + (editable ? " " + mode : "")} ref={host} onMouseDown={start} onMouseMove={move} onMouseUp={end} onMouseLeave={end} onContextMenu={context} onDoubleClick={() => fit()} aria-label={name} />
        {editable && sel && (
          <aside className="sldinspector" aria-label={t("eng.sld.inspector")}>
            <div className="row" style={{ justifyContent: "space-between" }}><b>{sel.tag}{sel.part === "sym" ? ` · ${sel.idx + 1}` : ` · ${t("eng.sld.cable")}`}</b><button onClick={() => setSel(null)} aria-label={t("eng.sld.close")}>×</button></div>
            {sel.part === "sym" && <>
              <span className="mono small">{sel.shown}</span>
              <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder={t("eng.sld.search")} aria-label={t("eng.sld.search")} />
              <select size={9} value={choice} onChange={(e) => setChoice(e.target.value)} aria-label={t("eng.sld.newSymbol")}>
                {(library.data ?? []).filter((x) => `${x.id} ${x.name_es} ${x.name_en} ${x.tags.join(" ")}`.toLowerCase().includes(filter.toLowerCase())).map((x) => <option key={x.id} value={x.id}>{x[lang === "en" ? "name_en" : "name_es"]} ({x.id})</option>)}
              </select>
              <div className="row" style={{ gap: 6 }}>
                <button className="primary" onClick={() => changeSymbol(choice)} disabled={busy || !choice}>{t("eng.sld.apply")}</button>
                <button onClick={() => changeSymbol("")} disabled={busy}>{t("eng.sld.standard")}</button>
              </div>
            </>}
            {sel.part === "cable" && (detail.data ? (() => { const o = detail.data.options; return <>
              {CABLE_FIELDS.map((k) => {
                const list = (({ cable_type: o.cable_types, method: o.methods, insulation: o.insulations, material: o.materials }) as Record<string, string[] | undefined>)[k] ?? [];
                return <label key={k} className="small">{t(("eng.sld.f." + k) as Key)}<select value={props[k] ?? ""} onChange={(e) => setProps({ ...props, [k]: e.target.value })} aria-label={t(("eng.sld.f." + k) as Key)}>{k !== "cable_type" && <option value="">{t("eng.sld.byCriteria")}</option>}{list.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>;
              })}
              <label className="small">{t("eng.sld.f.kind")}<select value={props.kind ?? "auto"} onChange={(e) => setProps({ ...props, kind: e.target.value })} aria-label={t("eng.sld.f.kind")}>{(o.kinds ?? []).map((x: string) => <option key={x} value={x}>{x}</option>)}</select></label>
              <label className="small">{t("eng.sld.f.length_m")}<input value={props.length_m ?? ""} inputMode="decimal" onChange={(e) => setProps({ ...props, length_m: e.target.value })} aria-label={t("eng.sld.f.length_m")} /></label>
              <button className="primary" onClick={applyCable} disabled={busy}>{t("eng.sld.apply")}</button>
            </>; })() : <State loading />)}
          </aside>
        )}
        {menu && (
          <div className="sldmenu" role="menu" style={{ left: menu.x, top: menu.y }} onClick={(e) => e.stopPropagation()}>
            {editable && menu.sel?.part === "sym" && <button role="menuitem" onClick={() => { setSel(menu.sel); setMenu(null); }}>{t("eng.sld.changeSymbol")}</button>}
            {editable && menu.sel?.part === "cable" && <button role="menuitem" onClick={() => { setSel(menu.sel); setMenu(null); }}>{t("eng.sld.cableProps")}</button>}
            {editable && <button role="menuitem" onClick={() => { setAdding(true); setMenu(null); }}>{t("eng.sld.addTypical")}</button>}
            <button role="menuitem" onClick={() => { setMenu(null); fit(); }}>{t("eng.fit")}</button>
            <button role="menuitem" onClick={() => { setMenu(null); lookAt(look === "sheet" ? "bare" : "sheet"); }}>{t(look === "sheet" ? "eng.sld.bare" : "eng.sld.sheet")}</button>
          </div>
        )}
      </div>
    </div>
  );
}
