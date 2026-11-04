import { KeyboardEvent, useCallback, useEffect, useRef, useState } from "react";
import { api, Badge, errorText, JSON_HEADERS, Key, useI18n } from "@epc/ui";
import { ElementInspector, GeneralInspector } from "./Inspector";
import SheetCanvas from "./SheetCanvas";
import { addElement, configEqual, duplicateElement, Geometry, moveElement, newElement, nextId, Pen, replaceElement, SheetConfig, SheetElement, SheetView, setPenRole, withElement, withoutElement } from "./sheetModel";

const FORMATS = ["A0", "A1", "A2", "A3", "A4"];

/** The IRAM sheet of the organization, edited on the sheet itself: the picture is what the engine draws; over its title block each line, box, text and logo box can be taken, moved and changed in mm. */
export default function SheetEditor({ write }: { write: boolean }) {
  const { t } = useI18n();
  const tl = (k: string) => t(("sheets." + k) as Key);
  const [fmt, setFmt] = useState("A1");
  const [custom, setCustom] = useState<Record<string, boolean>>({});
  const [saved, setSaved] = useState<SheetView | null>(null);                     // what the server has
  const [draft, setDraft] = useState<SheetConfig | null>(null);                    // what is being edited
  const [svg, setSvg] = useState("");
  const [geometry, setGeometry] = useState<Geometry | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [view, setView] = useState<"block" | "sheet">("block");
  const [past, setPast] = useState<SheetConfig[]>([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const lastRemembered = useRef(0);

  const load = useCallback(async (f: string) => {
    try {
      const [v, o] = await Promise.all([api<SheetView>(`/data/sheet-settings/${f}`), api<{ formats: { format: string; custom: boolean }[] }>("/data/sheet-settings")]);
      setSaved(v); setDraft(v.config); setSvg(v.svg); setGeometry(v.geometry); setSel(null); setPast([]); setErr("");
      setCustom(Object.fromEntries(o.formats.map((x) => [x.format, x.custom])));
    } catch (x) { setErr(errorText(x)); }
  }, []);
  useEffect(() => { void load(fmt); }, [fmt, load]);

  const dirty = !!draft && !!saved && !configEqual(draft, saved.config);
  useEffect(() => {                                                              // the picture follows the edit, a moment after the last change
    if (!draft || !saved || !dirty) return;
    const timer = setTimeout(() => {
      api<SheetView>(`/data/sheet-settings/${fmt}/preview`, { method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ config: draft }) })
        .then((p) => { setSvg(p.svg); setGeometry(p.geometry); setErr(""); })
        .catch((x) => setErr(errorText(x)));
    }, 350);
    return () => clearTimeout(timer);
  }, [draft, dirty, fmt, saved]);

  const remember = () => {                                                       // the state to go back to; one step for a burst of changes
    if (!draft || Date.now() - lastRemembered.current < 700) return;
    lastRemembered.current = Date.now();
    setPast((p) => [...p.slice(-49), draft]);
  };
  const edit = (next: SheetConfig) => { remember(); setMsg(""); setDraft(next); };
  const undo = () => setPast((p) => { if (!p.length) return p; setDraft(p[p.length - 1]); return p.slice(0, -1); });
  const picked = draft?.block.elements.find((e) => e.id === sel) ?? null;

  const change = (patch: Partial<SheetElement>) => picked && draft && edit(withElement(draft, picked.id, patch));
  const add = (kind: "line" | "rect" | "text") => {
    if (!draft) return;
    const id = nextId(draft.block.elements);
    edit(addElement(draft, newElement(kind, [10, 10], id)));
    setSel(id);
  };
  const remove = () => { if (draft && picked && picked.kind !== "logo") { edit(withoutElement(draft, picked.id)); setSel(null); } };
  const duplicate = () => { if (draft && picked) { const r = duplicateElement(draft, picked.id); edit(r.config); setSel(r.id); } };
  const onKey = (e: KeyboardEvent) => {
    if ((e.target as HTMLElement).tagName === "INPUT" || (e.target as HTMLElement).tagName === "SELECT") return;
    if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); remove(); }
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); undo(); }
    else if (picked && draft && e.key.startsWith("Arrow")) {
      e.preventDefault();
      const step = e.shiftKey ? 5 : 0.5;
      const d: Record<string, [number, number]> = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
      edit(replaceElement(draft, moveElement(picked, ...d[e.key])));
    }
  };

  const run = async (fn: () => Promise<unknown>, done: string) => {
    setBusy(true); setErr("");
    try { await fn(); setMsg(done); await load(fmt); } catch (x) { setErr(errorText(x)); } finally { setBusy(false); }
  };
  const save = () => run(() => api(`/data/sheet-settings/${fmt}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ config: draft }) }), tl("saved"));
  const reset = () => { if (window.confirm(tl("resetConfirm"))) void run(() => api(`/data/sheet-settings/${fmt}`, { method: "DELETE" }), tl("wasReset")); };

  return (
    <div className="card sheet-editor" style={{ marginTop: 12 }}>
      <div className="row between" style={{ flexWrap: "wrap", gap: 8 }}>
        <h3 style={{ margin: 0 }}>{tl("title")}</h3>
        <div className="row" role="tablist" aria-label={tl("formats")} style={{ gap: 4 }}>
          {FORMATS.map((f) => <button key={f} role="tab" aria-selected={fmt === f} className={fmt === f ? "on" : ""} onClick={() => !dirty || window.confirm(tl("discardConfirm")) ? setFmt(f) : undefined}>{f}{custom[f] ? " ●" : ""}</button>)}
        </div>
      </div>
      <p className="muted small">{tl("help")}</p>
      {err && <p className="err" role="alert">{err}</p>}
      {draft && geometry && (
        <>
          <div className="row sheet-toolbar" style={{ flexWrap: "wrap", gap: 6, margin: "6px 0" }}>
            <Badge tone={saved?.custom ? "accent" : undefined}>{saved?.custom ? tl("custom") : tl("standard")}</Badge>
            <button type="button" onClick={() => setView(view === "block" ? "sheet" : "block")}>{tl(view === "block" ? "zoom.sheet" : "zoom.block")}</button>
            {write && <>
              <button type="button" onClick={() => add("line")}>{tl("addLine")}</button>
              <button type="button" onClick={() => add("rect")}>{tl("addRect")}</button>
              <button type="button" onClick={() => add("text")}>{tl("addText")}</button>
              <button type="button" onClick={undo} disabled={!past.length}>{tl("undo")}</button>
              <span style={{ flex: 1 }} />
              {msg && !dirty && <span className="muted small" role="status">{msg}</span>}
              <button type="button" onClick={() => { if (saved) { setDraft(saved.config); setSvg(saved.svg); setGeometry(saved.geometry); setSel(null); setPast([]); } }} disabled={!dirty || busy}>{tl("discard")}</button>
              <button type="button" onClick={reset} disabled={!saved?.custom || busy}>{tl("reset")}</button>
              <button type="button" className="primary" onClick={save} disabled={!dirty || busy}>{tl("save")}</button>
            </>}
          </div>
          <div className="sheet-main">
            <div className="sheet-stage" tabIndex={0} onKeyDown={onKey} aria-label={tl("canvas")}>
              <SheetCanvas svg={svg} geometry={geometry} config={draft} selected={sel} view={view} onSelect={setSel} onChange={(el) => setDraft(replaceElement(draft, el))} onCommit={() => undefined} onFrame={write ? (patch) => { remember(); setMsg(""); setDraft({ ...draft, frame: { ...draft.frame, ...patch } }); } : undefined} />
            </div>
            <aside className="sheet-side" aria-label={tl("inspector")}>
              {write && picked ? <ElementInspector el={picked} pens={draft.pens} onChange={change} onRole={(r: Pen | null) => edit(setPenRole(draft, picked.id, r))} onDelete={remove} onDuplicate={duplicate} /> : <p className="muted small">{tl("selectHelp")}</p>}
              {write && <GeneralInspector config={draft} onChange={edit} />}
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
