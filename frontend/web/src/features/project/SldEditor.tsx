import { useEffect, useRef, useState } from "react";
import { BoardRow, JSON_HEADERS, State, api, errorText, useApi, useI18n } from "@epc/ui";

type Mode = "circuit" | "all";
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
  const { t } = useI18n();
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
    await api(`${base}/sld/generate?diagrams=sld&board=${encodeURIComponent(board.id)}`, { method: "POST" });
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
  const save = () => run(async () => {
    const svg = host.current?.querySelector("svg");
    if (!svg || !board) return;
    await api(`${base}/sld/layout?board=${encodeURIComponent(board.id)}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(layoutOf(svg)) });
    await redraw();
  }, t("eng.sld.saved"));

  if (!boards.data && boards.loading) return <State loading />;
  const editable = canWrite && !!board;
  return (
    <>
      <div className="sldtools row" role="toolbar" aria-label={t("eng.sld.tools")}>
        {editable && (
          <div className="segmented" role="group" aria-label={t("eng.sld.mode")}>
            <button className={mode === "circuit" ? "on" : ""} aria-pressed={mode === "circuit"} onClick={() => setMode("circuit")}>{t("eng.sld.moveCircuits")}</button>
            <button className={mode === "all" ? "on" : ""} aria-pressed={mode === "all"} onClick={() => setMode("all")}>{t("eng.sld.moveAll")}</button>
          </div>
        )}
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
      {editable && pieces === 0 && <div className="alert warn">{t("eng.sld.old")} <button onClick={() => run(redraw, t("eng.sld.saved"))} disabled={busy}>{busy ? t("eng.sld.drawing") : t("eng.sld.redraw")}</button></div>}
      {editable && pieces !== 0 && <p className="muted small" style={{ margin: "2px 0 6px" }}>{t(mode === "circuit" ? "eng.sld.helpCircuits" : "eng.sld.helpAll")}</p>}
      <div className={"sldcanvas" + (editable ? " " + mode : "")} ref={host} style={zoom ? { width: `${zoom}%` } : undefined}
        onMouseDown={start} onMouseMove={move} onMouseUp={end} onMouseLeave={end} aria-label={name} />
    </>
  );
}
