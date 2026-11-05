import { useEffect, useState } from "react";
import { JSON_HEADERS, Key, State, api, errorText, useApi, useI18n } from "@epc/ui";

interface Row { origin?: string; board?: string; tag: string; description: string; load: string; unit: string; system: string; length: string; group: string; topology: string; options: string[]; circuit: string }
interface View { rows: Row[]; groups: string[]; ready: boolean }

const NA = "NA";                                         // a load with no topology (a sensor)

/** The analysis of loads: every load of the load list goes in a group (or stays on the board itself) and gets its topology, chosen among the ones its kind of load may have. The circuits (C01, C01-01...) come out of it. */
export default function AnalysisEditor({ client, code, canWrite, onChanged }: { client: string; code: string; canWrite: boolean; onChanged: () => void }) {
  const { t } = useI18n();
  const url = `/projects/${client}/${code}/engineering/analysis`;
  const [rev, setRev] = useState(0);
  const view = useApi<View>(`${url}?r=${rev}`);
  const [rows, setRows] = useState<Row[]>([]);
  const [extra, setExtra] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { if (view.data) setRows(view.data.rows); }, [view.data]);
  if (!view.data) return <State loading={view.loading} error={view.error} />;
  const groups = Array.from(new Set([...rows.map((r) => r.group).filter(Boolean), ...extra]));
  const body = (ready?: boolean) => JSON.stringify({ rows: rows.map((r) => ({ tag: r.tag, group: r.group, topology: r.topology })), ready });
  const put = (ready?: boolean) => api(url, { method: "PUT", headers: JSON_HEADERS, body: body(ready) });
  const done = async (message: string) => { setMsg(message); setRev((n) => n + 1); onChanged(); };
  const save = async () => { try { await put(); await done(t("eng.documents.saved")); } catch (e) { setMsg(errorText(e)); } };
  const ready = async () => {
    try {
      await put();
      await api(`/projects/${client}/${code}/sld/chain`, { method: "POST" });           // the circuit list, the boards, the calculation, the memos and the diagrams follow
      await put(true);
      await done(t("eng.documents.chain"));
    } catch (e) { setMsg(errorText(e)); }
  };
  const set = (tag: string, k: "group" | "topology", v: string) => setRows(rows.map((r) => (r.tag === tag ? { ...r, [k]: v } : r)));
  const addGroup = () => { const g = name.trim(); if (g && !groups.includes(g)) setExtra([...extra, g]); setName(""); };
  const section = (group: string) => rows.filter((r) => r.group === group);
  const table = (group: string) => (
    <table className="csvgrid" key={group || "-"}>
      <caption style={{ textAlign: "left", fontWeight: 600 }}>{group || t("eng.analysis.noGroup")}</caption>
      <thead><tr><th>{t("u.load.tag")}</th><th>{t("u.load.board")}</th><th>{t("u.load.desc")}</th><th>{t("u.load.value")}</th><th>{t("u.load.system")}</th><th>{t("eng.analysis.topology")}</th><th>{t("eng.analysis.group")}</th><th>{t("eng.analysis.circuit")}</th></tr></thead>
      <tbody>
        {section(group).map((r) => (
          <tr key={r.tag}>
            <td className="mono small">{r.tag}{r.origin === "engineering" && <span className="badge accent" title={t("eng.analysis.engineeringHint")} style={{ marginLeft: 6 }}>{t("eng.analysis.engineering")}</span>}</td><td className="mono small muted">{r.board}</td><td>{r.description}</td><td>{r.load} {r.unit}</td><td>{t(("u.load.sys." + r.system) as Key)}</td>
            <td><select value={r.topology} disabled={!canWrite || r.options.length < 2} aria-label={`${t("eng.analysis.topology")} ${r.tag}`} onChange={(e) => set(r.tag, "topology", e.target.value)}>
              {r.options.map((o) => <option key={o} value={o}>{o === NA ? t("eng.analysis.na") : o}</option>)}</select></td>
            <td><select value={r.group} disabled={!canWrite} aria-label={`${t("eng.analysis.group")} ${r.tag}`} onChange={(e) => set(r.tag, "group", e.target.value)}>
              <option value="">{t("eng.analysis.noGroup")}</option>{groups.map((g) => <option key={g} value={g}>{g}</option>)}</select></td>
            <td className="mono small">{r.circuit}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
  return (
    <>
      <p className="muted small">{t("eng.analysis.help")}</p>
      {rows.length === 0 ? <div className="state">{t("eng.analysis.none")}</div> : <div className="scroll grid" style={{ gap: 14 }}>{["", ...groups].map((g) => (g === "" && section("").length === 0 ? null : table(g)))}</div>}
      {canWrite && (
        <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
          <input value={name} placeholder={t("eng.analysis.newGroup")} aria-label={t("eng.analysis.newGroup")} onChange={(e) => setName(e.target.value)} />
          <button onClick={addGroup}>{t("eng.analysis.addGroup")}</button>
          <button className="primary" onClick={save}>{t("eng.documents.save")}</button>
          <button onClick={ready}>{t("eng.documents.markReady")}</button>
          {view.data.ready && <span className="ok">✓ {t("eng.documents.readyToIssue")}</span>}
          {msg && <span className="muted small" role="status">{msg}</span>}
        </div>
      )}
    </>
  );
}
