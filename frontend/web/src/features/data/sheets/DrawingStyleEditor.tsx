import { useCallback, useEffect, useState } from "react";
import { api, Badge, errorText, JSON_HEADERS, Key, useI18n } from "@epc/ui";
import { Mm } from "./Inspector";

interface Style { pens: Record<string, number>; text_styles: Record<string, number>; layer_pens: Record<string, string> }
interface StyleView { custom: boolean; style: Style; standard: Style }

/** The line weights (the pens), the pen each layer draws with and the heights of the text styles of the drawings the engine makes (plans as DXF, SVG, PNG and PDF): the organization's own, from the standard. */
export default function DrawingStyleEditor({ write }: { write: boolean }) {
  const { t } = useI18n();
  const tl = (k: string) => t(("sheets." + k) as Key);
  const [saved, setSaved] = useState<StyleView | null>(null);
  const [draft, setDraft] = useState<Style | null>(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = useCallback(async () => {
    try { const v = await api<StyleView>("/data/drawing-style"); setSaved(v); setDraft(v.style); setErr(""); } catch (x) { setErr(errorText(x)); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const dirty = !!draft && !!saved && JSON.stringify(draft) !== JSON.stringify(saved.style);
  const run = async (fn: () => Promise<unknown>, done: string) => {
    setErr("");
    try { await fn(); setMsg(done); await load(); } catch (x) { setErr(errorText(x)); }
  };
  if (!draft || !saved) return err ? <p className="err">{err}</p> : null;
  const pens = Object.keys(draft.pens);
  const set = (part: "pens" | "text_styles", key: string, v: number) => { setMsg(""); setDraft({ ...draft, [part]: { ...draft[part], [key]: v } }); };
  return (
    <div className="card" style={{ marginTop: 12 }}>
      <div className="row between"><h3 style={{ margin: 0 }}>{tl("style.title")} <Badge tone={saved.custom ? "accent" : undefined}>{saved.custom ? tl("custom") : tl("standard")}</Badge></h3></div>
      <p className="muted small">{tl("style.help")}</p>
      {err && <p className="err" role="alert">{err}</p>}
      <div className="cols2">
        <fieldset className="sheet-group"><legend>{tl("style.pens")}</legend>
          {pens.map((p) => <Mm key={p} label={`${p} (${saved.standard.pens[p]} mm)`} value={draft.pens[p]} step={0.01} min={0.05} max={3} onChange={(v) => write && set("pens", p, v)} />)}
        </fieldset>
        <fieldset className="sheet-group"><legend>{tl("style.text")}</legend>
          {Object.keys(draft.text_styles).map((k) => <Mm key={k} label={`${k} (${saved.standard.text_styles[k]} mm)`} value={draft.text_styles[k]} step={0.1} min={0.8} max={10} onChange={(v) => write && set("text_styles", k, v)} />)}
        </fieldset>
      </div>
      <fieldset className="sheet-group"><legend>{tl("style.layers")}</legend>
        <table className="table small">
          <thead><tr><th>{tl("style.layer")}</th><th>{tl("style.pen")}</th><th>{tl("style.width")}</th></tr></thead>
          <tbody>
            {Object.keys(draft.layer_pens).map((layer) => (
              <tr key={layer}>
                <td className="mono">{layer}</td>
                <td><select value={draft.layer_pens[layer]} disabled={!write} aria-label={layer} onChange={(e) => { setMsg(""); setDraft({ ...draft, layer_pens: { ...draft.layer_pens, [layer]: e.target.value } }); }}>
                  {pens.map((p) => <option key={p} value={p}>{p}</option>)}</select></td>
                <td>{draft.pens[draft.layer_pens[layer]]} mm</td>
              </tr>
            ))}
          </tbody>
        </table>
      </fieldset>
      {write && (
        <div className="row" style={{ gap: 6, marginTop: 8 }}>
          <button type="button" className="primary" disabled={!dirty} onClick={() => run(() => api("/data/drawing-style", { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(draft) }), tl("saved"))}>{tl("save")}</button>
          <button type="button" disabled={!dirty} onClick={() => setDraft(saved.style)}>{tl("discard")}</button>
          <button type="button" disabled={!saved.custom} onClick={() => window.confirm(tl("resetConfirm")) && void run(() => api("/data/drawing-style", { method: "DELETE" }), tl("wasReset"))}>{tl("reset")}</button>
          {msg && !dirty && <span className="muted small" role="status">{msg}</span>}
        </div>
      )}
    </div>
  );
}
