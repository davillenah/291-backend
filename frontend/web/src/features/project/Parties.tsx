import { useEffect, useState } from "react";
import ProjectNaming from "./ProjectNaming";
import { api, ApiError, Badge, JSON_HEADERS, Key, PartiesView, State, TeamRow, useApi, useI18n } from "@epc/ui";

const ROLES: (keyof TeamRow)[] = ["drawn_by", "checked_by", "approved_by"];
const FUNCTION: Record<keyof TeamRow, string> = { drawn_by: "designer", checked_by: "checker", approved_by: "approver" };           // who may be suggested for each

/** Who signs the project, per discipline: set once here, every board's title block uses it. The issuing company and the client are chosen when the project is created, so they are not asked again here. */
export default function Parties({ client, code }: { client: string; code: string }) {
  const { t } = useI18n();
  const [rev, setRev] = useState(0);
  const v = useApi<PartiesView>(`/projects/${client}/${code}/parties?r=${rev}`);
  const [issuer, setIssuer] = useState("");                                   // the issuing company of the project: kept as it is when the team is saved
  const [team, setTeam] = useState<Record<string, TeamRow>>({});
  const [msg, setMsg] = useState("");
  const [dirty, setDirty] = useState(false);
  useEffect(() => { if (v.data) { setIssuer(v.data.issuer_id); setTeam(v.data.team); setDirty(false); } }, [v.data]);
  if (!v.data) return <State loading={v.loading} error={v.error} />;
  const d = v.data;
  const setCell = (disc: string, k: keyof TeamRow, val: string) => { setTeam({ ...team, [disc]: { ...team[disc], [k]: val } }); setDirty(true); setMsg(""); };
  const save = async () => {
    try {
      await api(`/projects/${client}/${code}/parties`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ issuer, team }) });
      setRev((n) => n + 1); setMsg(t("parties.saved"));
    } catch (x) { setMsg(x instanceof ApiError ? Object.values(x.fieldErrors).join(" · ") || String(x) : String(x)); }
  };
  return (
    <div className="grid" style={{ gap: 14 }}>
      <p className="muted small" style={{ margin: 0 }}>{t("parties.help")}</p>
      <div className="card">
        <h2>{t("parties.team")}</h2>
        <p className="muted small" style={{ margin: "2px 0 8px" }}>{t("parties.teamHelp")}</p>
        {ROLES.map((r) => <datalist key={r} id={"parties-people-" + r}>{d.people.filter((p) => p.roles.length === 0 || p.roles.includes(FUNCTION[r])).map((p) => <option key={p.name} value={p.name} />)}</datalist>)}
        <div style={{ overflowX: "auto" }}>
          <table className="sldtable">
            <thead><tr><th>{t("u.f.discipline")}</th>{ROLES.map((r) => <th key={r}>{t(("parties.role." + r) as Key)}</th>)}</tr></thead>
            <tbody>
              {d.disciplines.map((disc) => (
                <tr key={disc}>
                  <td><b>{t(("projects.disc." + disc) as Key)}</b></td>
                  {ROLES.map((r) => <td key={r}><input list={"parties-people-" + r} className="w-desc" value={team[disc]?.[r] ?? ""} onChange={(e) => setCell(disc, r, e.target.value)} aria-label={`${disc} ${r}`} /></td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <ProjectNaming client={client} code={code} />
      <div className="row">
        <button className="primary" onClick={save} disabled={!dirty}>{t("data.save")}</button>
        {dirty && <Badge tone="warn">{t("sld.unsaved")}</Badge>}
        {msg && <span className="muted small">{msg}</span>}
      </div>
    </div>
  );
}
