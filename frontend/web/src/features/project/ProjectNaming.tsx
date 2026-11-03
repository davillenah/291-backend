import { useEffect, useState } from "react";
import { api, ApiError, Badge, JSON_HEADERS, Key, ProjectNaming as View, State, errorText, useApi, useI18n } from "@epc/ui";

/** The data of the project that its client's naming asks for (task, area, order): entered once, the documents are named with them when they are issued. A client with the standard naming asks for none. */
export default function ProjectNaming({ client, code }: { client: string; code: string }) {
  const { t } = useI18n();
  const [rev, setRev] = useState(0);
  const path = `/projects/${client}/${code}/naming`;
  const view = useApi<View>(`${path}?r=${rev}`);
  const [values, setValues] = useState<Record<string, string>>({});
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");
  useEffect(() => { if (view.data) setValues(view.data.values); }, [view.data]);
  if (!view.data) return <State loading={view.loading} error={view.error} />;
  const v = view.data;
  const save = async () => {
    setErrs({}); setMsg("");
    try { await api(path, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ values }) }); setRev((n) => n + 1); setMsg(t("parties.saved")); } catch (x) { setErrs(x instanceof ApiError ? x.fieldErrors : {}); setMsg(errorText(x)); }
  };
  return (
    <div className="card">
      <h2>{t("naming.project.title")}</h2>
      <p className="muted small" style={{ margin: "2px 0 8px" }}>{t("naming.project.help")}</p>
      {!v.custom ? <p className="muted small">{t("naming.project.standard")}</p> : (
        <>
          <div className="fields">
            {v.fields.map((f) => (
              <label key={f} className="field"><span>{t(("naming.f." + f) as Key)}</span>
                <input className="mono" value={values[f] ?? ""} onChange={(e) => setValues({ ...values, [f]: e.target.value })} aria-label={t(("naming.f." + f) as Key)} />
                {errs[f] && <small className="err">{errs[f]}</small>}
              </label>
            ))}
          </div>
          <p style={{ margin: "8px 0" }}>{t("naming.example")}: <b className="mono">{v.example}</b> <small className="muted">({v.template})</small></p>
          {v.missing.length > 0 && <Badge tone="warn">{t("naming.project.missing")}</Badge>}
          <div className="row" style={{ marginTop: 8 }}>
            <button className="primary" onClick={save}>{t("naming.project.save")}</button>
            {msg && <span className="muted small">{msg}</span>}
          </div>
        </>
      )}
    </div>
  );
}
