import { useEffect, useState } from "react";
import { JSON_HEADERS, Key, State, api, errorText, useApi, useI18n } from "@epc/ui";

interface Load { tag: string; description: string; load: string; unit: string; system: string; length: string }
interface View { rows: Load[]; units: string[]; systems: string[] }

/** The load list of the electrical discipline: what each load asks for (its consumption, in the unit it is known) and what kind of load it is. It is an input of the project: the analysis of loads starts from it. */
export default function LoadList({ base, canWrite }: { base: string; canWrite: boolean }) {
  const { t } = useI18n();
  const [rev, setRev] = useState(0);
  const view = useApi<View>(`${base}/inputs/loads?r=${rev}`);
  const [rows, setRows] = useState<Load[]>([]);
  const [msg, setMsg] = useState("");
  useEffect(() => { if (view.data) setRows(view.data.rows); }, [view.data]);
  if (!view.data) return <State loading={view.loading} error={view.error} />;
  const { units, systems } = view.data;
  const set = (i: number, k: keyof Load, v: string) => setRows(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  const add = () => setRows([...rows, { tag: "", description: "", load: "", unit: units[2] ?? units[0], system: systems[0], length: "0" }]);
  const save = async () => {
    try {
      await api(`${base}/inputs/loads`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ rows }) });
      setMsg(t("u.load.saved"));
      setRev((r) => r + 1);
    } catch (e) { setMsg(errorText(e)); }
  };
  return (
    <div className="card" style={{ marginBottom: 12 }}>
      <h2>{t("u.load.title")}</h2>
      <p className="muted">{t("u.load.help")}</p>
      {rows.length === 0 && <p className="muted">{t("u.load.none")}</p>}
      {rows.length > 0 && (
        <div className="scroll">
          <table className="csvgrid">
            <thead><tr><th>{t("u.load.tag")}</th><th>{t("u.load.desc")}</th><th>{t("u.load.value")}</th><th>{t("u.load.unit")}</th><th>{t("u.load.system")}</th><th>{t("u.load.length")}</th><th /></tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <td className="mono small">{r.tag || "—"}</td>
                  <td><input value={r.description} readOnly={!canWrite} aria-label={`${t("u.load.desc")} ${i + 1}`} onChange={(e) => set(i, "description", e.target.value)} /></td>
                  <td><input value={r.load} readOnly={!canWrite} inputMode="decimal" aria-label={`${t("u.load.value")} ${i + 1}`} onChange={(e) => set(i, "load", e.target.value)} /></td>
                  <td><select value={r.unit} disabled={!canWrite} aria-label={`${t("u.load.unit")} ${i + 1}`} onChange={(e) => set(i, "unit", e.target.value)}>{units.map((u) => <option key={u} value={u}>{u}</option>)}</select></td>
                  <td><select value={r.system} disabled={!canWrite} aria-label={`${t("u.load.system")} ${i + 1}`} onChange={(e) => set(i, "system", e.target.value)}>{systems.map((s) => <option key={s} value={s}>{t(("u.load.sys." + s) as Key)}</option>)}</select></td>
                  <td><input value={r.length} readOnly={!canWrite} inputMode="decimal" aria-label={`${t("u.load.length")} ${i + 1}`} onChange={(e) => set(i, "length", e.target.value)} /></td>
                  <td>{canWrite && <button aria-label={`${t("u.load.remove")} ${i + 1}`} title={t("u.load.remove")} onClick={() => setRows(rows.filter((_, j) => j !== i))}>×</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {canWrite && (
        <div className="row" style={{ gap: 8, marginTop: 8 }}>
          <button onClick={add}>{t("u.load.add")}</button>
          <button className="primary" onClick={save}>{t("u.load.save")}</button>
          {msg && <span className="muted small" role="status">{msg}</span>}
        </div>
      )}
    </div>
  );
}
