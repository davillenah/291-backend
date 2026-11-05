import { useEffect, useRef, useState } from "react";
import { BoardRow, JSON_HEADERS, State, api, errorText, useApi, useI18n } from "@epc/ui";

type Mode = "circuit" | "all" | "symbol";
interface Typical { id: string; name: { es: string; en: string }; count: number; max: number; load: number; unit: string; length_m: number; group: boolean }
interface Sym { id: string; name_es: string; name_en: string; tags: string[] }
interface Picked { tag: string; idx: number; shown: string }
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

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** A single-line diagram (SVG) that can be moved by hand: each circuit that hangs from the bar sideways and the whole set in both directions. Save keeps the positions (a text a git follows) and the diagram is drawn
 *  again with them, the DXF and the PDF included; Cancel goes back to where it was. */
export default function SldEditor({ client, code, path, name, canWrite }: { client: string; code: string; path: string; name: string; canWrite: boolean }) {
  const { t, lang } = useI18n();
  const base = `/projects/${client}/${code}`;
  const boards = useApi<BoardRow[]>(`${base}/sld/boards`);
  const board = boards.data?.find((b) => b.file && b.file === name.replace(/^SLD_/, "").replace(/_H\d+$/, ""));
  const host = useRef<HTMLDivElement>(null);
  const drag = useRef<{ g: Element; tag: string; x: number; y: number; at: [number, number]; kx: number; ky: number } | null>(null);
  const [mode, setMode] = useState<Mode>("circuit");
  const [text, setText] = useState("");
  const [rev, setRev] = useState(0);
  const [nonce, setNonce] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [zoom, setZoom] = useState(0);                       // 0 = fit to width
  const [adding, setAdding] = useState(false);              // the panel to add a standardized circuit
  const [form, setForm] = useState({ id: "", count: "", load: "", length: "" });
  const [picked, setPicked] = useState<Picked | null>(null);          // the device of the drawing whose symbol is being changed
  const [filter, setFilter] = useState("");
  const [choice, setChoice] = useState("");
  const typicals = useApi<Typical[]>(adding ? `${base}/sld/typicals` : null);
  const library = useApi<Sym[]>(mode === "symbol" ? `${base}/sld/symbols` : null);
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
    if (svg) { svg.removeAttribute("width"); svg.removeAttribute("height"); el.appendChild(svg); }
    setPieces(svg ? svg.querySelectorAll("g[data-circuit]").length : -1);
    setDirty(false);
  }, [text, nonce]);

  const scaleOf = (g: Element): [number, number] => {          // millimetres of the sheet per pixel of the screen where the group lives
    const m = (g.parentNode as SVGGraphicsElement | null)?.getScreenCTM?.();
    return m && m.a && m.d ? [1 / m.a, 1 / m.d] : [1, 1];
  };
  const start = (e: React.MouseEvent) => {
    if (!canWrite || e.button !== 0) return;
    const target = e.target as Element;
    if (mode === "symbol") {                                    // a click on a device of a circuit: its symbol can be changed for another of the library
      const sym = target.closest("g.sym[data-tag]");
      if (sym) { setPicked({ tag: sym.getAttribute("data-tag") ?? "", idx: Number(sym.getAttribute("data-idx") ?? 0), shown: sym.getAttribute("data-sid") ?? "" }); setChoice(""); }
      return;
    }
    const g = mode === "circuit" ? target.closest("g[data-circuit]") : target.closest("g[data-block]");
    if (!g) return;
    e.preventDefault();
    const [kx, ky] = scaleOf(g);
    drag.current = { g, tag: g.getAttribute("data-circuit") ?? "", x: e.clientX, y: e.clientY, at: translateOf(g), kx, ky };
  };
  const move = (e: React.MouseEvent) => {
    const d = drag.current;
    if (!d) return;
    const dx = round(d.at[0] + (e.clientX - d.x) * d.kx);
    const dy = mode === "all" ? round(d.at[1] + (e.clientY - d.y) * d.ky) : 0;
    const apply = (el: Element) => el.setAttribute("transform", `translate(${dx.toFixed(2)},${dy.toFixed(2)})`);
    if (mode === "all") apply(d.g);
    else Array.from(host.current?.querySelectorAll("g[data-circuit]") ?? []).filter((g) => g.getAttribute("data-circuit") === d.tag).forEach(apply);          // a circuit may have several pieces (the branch and its output): they move together
    setDirty(true);
  };
  const end = () => { drag.current = null; };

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
  };
  const run = async (work: () => Promise<void>, done: string) => {
    setBusy(true); setMsg("");
    try { await work(); setMsg(done); } catch (e) { setMsg(errorText(e)); }
    setBusy(false);
  };
  const keepMoves = async () => {                              // what was moved is kept before anything else changes the drawing
    const svg = host.current?.querySelector("svg");
    if (dirty && svg && board) await api(`${base}/sld/layout?board=${encodeURIComponent(board.id)}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(layoutOf(svg)) });
  };
  const save = () => run(async () => { await keepMoves(); await redraw(); }, t("eng.sld.saved"));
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
    if (!picked || !board) return;
    await keepMoves();
    await api(`${base}/sld/symbol?board=${encodeURIComponent(board.id)}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ circuit: picked.tag, index: picked.idx, had: picked.shown, symbol }) });
    setPicked(null);
    await redraw();
  }, t("eng.sld.changed"));

  if (!boards.data && boards.loading) return <State loading />;
  const editable = canWrite && !!board;
  return (
    <>
      <div className="sldtools row" role="toolbar" aria-label={t("eng.sld.tools")}>
        {editable && (
          <div className="segmented" role="group" aria-label={t("eng.sld.mode")}>
            <button className={mode === "circuit" ? "on" : ""} aria-pressed={mode === "circuit"} onClick={() => setMode("circuit")}>{t("eng.sld.moveCircuits")}</button>
            <button className={mode === "all" ? "on" : ""} aria-pressed={mode === "all"} onClick={() => setMode("all")}>{t("eng.sld.moveAll")}</button>
            <button className={mode === "symbol" ? "on" : ""} aria-pressed={mode === "symbol"} onClick={() => setMode("symbol")}>{t("eng.sld.changeSymbol")}</button>
          </div>
        )}
        {editable && <button className={adding ? "on" : ""} aria-pressed={adding} onClick={() => setAdding(!adding)} disabled={busy}>{t("eng.sld.addTypical")}</button>}
        <button onClick={() => setZoom((z) => (z || 100) + 25)}>{t("eng.zoomIn")}</button>
        <button onClick={() => setZoom((z) => Math.max(25, (z || 100) - 25))}>{t("eng.zoomOut")}</button>
        <button onClick={() => setZoom(0)}>{t("eng.fit")}</button>
        <span className="grow" />
        {editable && <>
          {msg && <span className="muted small" role="status">{msg}</span>}
          {dirty && !busy && <span className="muted small">{t("eng.sld.unsaved")}</span>}
          <button onClick={cancel} disabled={!dirty || busy}>{t("projects.cancel")}</button>
          <button className="primary" onClick={save} disabled={!dirty || busy}>{busy ? t("eng.sld.drawing") : t("eng.documents.save")}</button>
        </>}
      </div>
      {editable && adding && (
        <div className="sldpanel" role="group" aria-label={t("eng.sld.addTypical")}>
          <b>{t("eng.sld.typical")}</b>
          <select value={form.id || typicals.data?.[0]?.id || ""} onChange={(e) => setForm({ ...form, id: e.target.value })} aria-label={t("eng.sld.typical")}>
            {(typicals.data ?? []).map((x) => <option key={x.id} value={x.id}>{x.name[lang === "en" ? "en" : "es"]}</option>)}
          </select>
          <label className="small">{t("eng.sld.typCount")} <input value={form.count} placeholder={String(typicals.data?.find((x) => x.id === (form.id || typicals.data?.[0]?.id))?.count ?? "")} inputMode="numeric" onChange={(e) => setForm({ ...form, count: e.target.value })} aria-label={t("eng.sld.typCount")} style={{ width: 70 }} /></label>
          <label className="small">{t("eng.sld.typLoad")} <input value={form.load} placeholder={String(typicals.data?.find((x) => x.id === (form.id || typicals.data?.[0]?.id))?.load ?? "")} inputMode="decimal" onChange={(e) => setForm({ ...form, load: e.target.value })} aria-label={t("eng.sld.typLoad")} style={{ width: 80 }} /></label>
          <label className="small">{t("eng.sld.typLength")} <input value={form.length} placeholder={String(typicals.data?.find((x) => x.id === (form.id || typicals.data?.[0]?.id))?.length_m ?? "")} inputMode="decimal" onChange={(e) => setForm({ ...form, length: e.target.value })} aria-label={t("eng.sld.typLength")} style={{ width: 80 }} /></label>
          <button className="primary" onClick={addTypical} disabled={busy || !typicals.data}>{t("eng.sld.typAdd")}</button>
        </div>
      )}
      {editable && picked && mode === "symbol" && (
        <div className="sldpanel" role="group" aria-label={t("eng.sld.changeSymbol")}>
          <b>{picked.tag} · {picked.idx + 1}</b> <span className="mono small">{picked.shown}</span>
          <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder={t("eng.sld.search")} aria-label={t("eng.sld.search")} style={{ width: 160 }} />
          <select size={6} value={choice} onChange={(e) => setChoice(e.target.value)} aria-label={t("eng.sld.newSymbol")} style={{ minWidth: 260 }}>
            {(library.data ?? []).filter((x) => `${x.id} ${x.name_es} ${x.name_en} ${x.tags.join(" ")}`.toLowerCase().includes(filter.toLowerCase())).map((x) => <option key={x.id} value={x.id}>{x[lang === "en" ? "name_en" : "name_es"]} ({x.id})</option>)}
          </select>
          <button className="primary" onClick={() => changeSymbol(choice)} disabled={busy || !choice}>{t("eng.sld.apply")}</button>
          <button onClick={() => changeSymbol("")} disabled={busy}>{t("eng.sld.standard")}</button>
          <button onClick={() => setPicked(null)}>{t("eng.sld.close")}</button>
        </div>
      )}
      {editable && pieces === 0 && <div className="alert warn">{t("eng.sld.old")} <button onClick={() => run(redraw, t("eng.sld.saved"))} disabled={busy}>{busy ? t("eng.sld.drawing") : t("eng.sld.redraw")}</button></div>}
      {editable && pieces !== 0 && <p className="muted small" style={{ margin: "2px 0 6px" }}>{t(mode === "circuit" ? "eng.sld.helpCircuits" : mode === "all" ? "eng.sld.helpAll" : "eng.sld.helpSymbol")}</p>}
      <div className={"sldcanvas" + (editable ? " " + mode : "")} ref={host} style={zoom ? { width: `${zoom}%` } : undefined}
        onMouseDown={start} onMouseMove={move} onMouseUp={end} onMouseLeave={end} aria-label={name} />
    </>
  );
}
