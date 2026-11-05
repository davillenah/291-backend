import { useEffect, useState } from "react";
import { JSON_HEADERS, Key, State, api, errorText, useApi, useI18n } from "@epc/ui";

interface Text { es: string; en: string }
interface Typical { name: Text; count: number; max: number; parent?: { description: Text }; child: { description: Text; system: string; topology: string; load: number; unit: string; length_m: number } }
interface View { typicals: Record<string, Typical>; default: Record<string, Typical>; inherits: string; changed: string[]; options: { units: string[]; systems: string[]; topologies: string[] } }

const blank = (): Typical => ({ name: { es: "", en: "" }, count: 1, max: 10, child: { description: { es: "Circuito", en: "Circuit" }, system: "receptacles", topology: "SINGLE", load: 2.2, unit: "kW", length_m: 15 } });

/** The standardized circuits of the organization (a group behind a differential and its circuit breakers, a motor...): the ones the drawing of every project offers to add. They start as the platform's and the organization
 *  changes, adds or removes its own. */
export default function TypicalsEditor({ write }: { write: boolean }) {
  const { t } = useI18n();
  const [rev, setRev] = useState(0);
  const view = useApi<View>(`/data/typical-circuits?r=${rev}`);
  const [items, setItems] = useState<Record<string, Typical>>({});
  const [msg, setMsg] = useState("");
  useEffect(() => { if (view.data) setItems(structuredClone(view.data.typicals)); }, [view.data]);
  if (!view.data) return <State loading={view.loading} error={view.error} />;
  const o = view.data.options;
  const set = (id: string, patch: (x: Typical) => Typical) => setItems({ ...items, [id]: patch(items[id]) });
  const num = (v: string) => (v.trim() === "" ? 0 : Number(v.replace(",", ".")) || 0);
  const save = async () => {
    const removed = Object.fromEntries(Object.keys(view.data!.typicals).filter((k) => !(k in items)).map((k) => [k, null]));
    try { await api("/data/typical-circuits", { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ typicals: { ...items, ...removed } }) }); setMsg(t("data.typ.saved")); setRev((r) => r + 1); } catch (e) { setMsg(errorText(e)); }
  };
  const reset = async () => { try { await api("/data/typical-circuits", { method: "DELETE" }); setMsg(t("data.typ.reset")); setRev((r) => r + 1); } catch (e) { setMsg(errorText(e)); } };
  const add = () => { let id = "custom", n = 1; while (id in items) id = `custom-${++n}`; setItems({ ...items, [id]: blank() }); };
  const text = (id: string, label: Key, get: (x: Typical) => Text, put: (x: Typical, v: Text) => Typical) => (
    <>
      <label className="field"><span>{t(label)} (es)</span><input value={get(items[id]).es} readOnly={!write} onChange={(e) => set(id, (x) => put(x, { ...get(x), es: e.target.value }))} aria-label={`${t(label)} es ${id}`} /></label>
      <label className="field"><span>{t(label)} (en)</span><input value={get(items[id]).en} readOnly={!write} onChange={(e) => set(id, (x) => put(x, { ...get(x), en: e.target.value }))} aria-label={`${t(label)} en ${id}`} /></label>
    </>
  );
  return (
    <div className="card">
      <p className="muted">{t("data.typ.help")}</p>
      {Object.keys(items).map((id) => {
        const x = items[id];
        return (
          <fieldset key={id} className="typical" style={{ border: "1px solid var(--line)", borderRadius: 8, margin: "0 0 10px", padding: 10 }}>
            <legend className="mono small">{id}{view.data!.changed.includes(id) ? " ●" : ""}</legend>
            <div className="fgrid">
              {text(id, "data.typ.name", (v) => v.name, (v, n) => ({ ...v, name: n }))}
              <label className="field"><span>{t("data.typ.count")}</span><input value={x.count} readOnly={!write} inputMode="numeric" onChange={(e) => set(id, (v) => ({ ...v, count: num(e.target.value) }))} aria-label={`${t("data.typ.count")} ${id}`} /></label>
              <label className="field"><span>{t("data.typ.max")}</span><input value={x.max} readOnly={!write} inputMode="numeric" onChange={(e) => set(id, (v) => ({ ...v, max: num(e.target.value) }))} aria-label={`${t("data.typ.max")} ${id}`} /></label>
              <label className="field"><span>{t("data.typ.group")}</span><input type="checkbox" checked={!!x.parent} disabled={!write} onChange={(e) => set(id, (v) => { const { parent, ...rest } = v; return e.target.checked ? { ...rest, parent: { description: { es: "Grupo con diferencial", en: "Group with differential" } } } : rest; })} aria-label={`${t("data.typ.group")} ${id}`} /></label>
              {x.parent && text(id, "data.typ.parent", (v) => v.parent!.description, (v, n) => ({ ...v, parent: { description: n } }))}
              {text(id, "data.typ.child", (v) => v.child.description, (v, n) => ({ ...v, child: { ...v.child, description: n } }))}
              <label className="field"><span>{t("data.typ.system")}</span><select value={x.child.system} disabled={!write} onChange={(e) => set(id, (v) => ({ ...v, child: { ...v.child, system: e.target.value } }))} aria-label={`${t("data.typ.system")} ${id}`}>{o.systems.map((s) => <option key={s} value={s}>{s}</option>)}</select></label>
              <label className="field"><span>{t("data.typ.topology")}</span><select value={x.child.topology} disabled={!write} onChange={(e) => set(id, (v) => ({ ...v, child: { ...v.child, topology: e.target.value } }))} aria-label={`${t("data.typ.topology")} ${id}`}>{o.topologies.map((s) => <option key={s} value={s}>{s}</option>)}</select></label>
              <label className="field"><span>{t("data.typ.load")}</span><input value={x.child.load} readOnly={!write} inputMode="decimal" onChange={(e) => set(id, (v) => ({ ...v, child: { ...v.child, load: num(e.target.value) } }))} aria-label={`${t("data.typ.load")} ${id}`} /></label>
              <label className="field"><span>{t("data.typ.unit")}</span><select value={x.child.unit} disabled={!write} onChange={(e) => set(id, (v) => ({ ...v, child: { ...v.child, unit: e.target.value } }))} aria-label={`${t("data.typ.unit")} ${id}`}>{o.units.map((s) => <option key={s} value={s}>{s}</option>)}</select></label>
              <label className="field"><span>{t("data.typ.length")}</span><input value={x.child.length_m} readOnly={!write} inputMode="decimal" onChange={(e) => set(id, (v) => ({ ...v, child: { ...v.child, length_m: num(e.target.value) } }))} aria-label={`${t("data.typ.length")} ${id}`} /></label>
            </div>
            {write && <div className="row" style={{ marginTop: 6 }}><button onClick={() => { const { [id]: _gone, ...rest } = items; setItems(rest); }}>{t("data.typ.remove")}</button></div>}
          </fieldset>
        );
      })}
      {write && (
        <div className="row" style={{ gap: 8 }}>
          <button onClick={add}>{t("data.typ.add")}</button>
          <button className="primary" onClick={save}>{t("data.typ.save")}</button>
          <button onClick={reset}>{t("data.typ.restore")}</button>
          {msg && <span className="muted small" role="status">{msg}</span>}
        </div>
      )}
    </div>
  );
}
