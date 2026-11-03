import { FormEvent, useEffect, useState } from "react";
import { ApiError, ClientRecord, NewProjectBody, Project, ProjectOptions, api, useApi } from "./api";
import { Badge, State } from "./components";
import { Key, useI18n } from "./i18n";

/** A client is complete when it has what the title blocks and documents need from it: its name and its tax id. */
const complete = (c: ClientRecord) => !!c.name.trim() && !!(c.tax_id ?? "").trim();

/** The data of the project that the naming of the client's documents asks for (task, area, order): only a client with a naming of its own asks for them. */
const NAMING_FIELDS = ["task", "area", "so"] as const;
const namingFieldsOf = (c?: ClientRecord): string[] => (c?.naming_custom && c.naming ? NAMING_FIELDS.filter((f) => c.naming!.template.includes(`{${f}}`)) : []);

export default function NewProject({ onCreated, onCancel }: { onCreated: (p: Project & { plugins_locked?: number }) => void; onCancel: () => void }) {
  const { t } = useI18n();
  const opts = useApi<ProjectOptions>("/projects/options");
  const saved = useApi<ClientRecord[]>("/data/clients");
  const issuers = useApi<{ id: string; legal_name: string; default: boolean }[]>("/data/issuers");      // staff only: for customers the list is just empty           // saved clients (master data); not available to end users: the list is just empty
  const [f, setF] = useState<NewProjectBody>({
    client_name: "", client_code: "", project_code: "", project_name: "", jurisdiction: "AR", methodology: "pm2",
    locale: "es", disciplines: ["architecture"], phase: "IC", end_phase: "ASB",
  });
  const [naming, setNaming] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const jur = opts.data?.jurisdictions.find((j) => j.id === f.jurisdiction);
  useEffect(() => {
    if (jur) setF((x) => ({ ...x, disciplines: x.disciplines.filter((d) => jur.disciplines.includes(d)) }));        // the language of the documents does not depend on the country
  }, [jur?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (patch: Partial<NewProjectBody>) => setF((x) => ({ ...x, ...patch }));
  const toggle = (d: string) => set({ disciplines: f.disciplines.includes(d) ? f.disciplines.filter((x) => x !== d) : [...f.disciplines, d] });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const local: Record<string, string> = {};
    const client = saved.data?.find((c) => c.id === f.client_code);
    if (!client) local.client_code = t("np.clientRequired");
    else if (!complete(client)) local.client_code = t("np.clientIncomplete");
    for (const k of namingFieldsOf(client)) if (!(naming[k] ?? "").trim()) local["naming." + k] = t("projects.required");
    if (!f.project_code.trim()) local.project_code = t("projects.required");
    if (f.disciplines.length === 0) local.disciplines = t("projects.required");
    setErrors(local);
    setGeneral(null);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      const { issuer, ...body } = f;
      const created = await api<Project>("/projects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (namingFieldsOf(client).length) {                                // what the client's naming asks of the project, to name its documents
        try { await api(`/projects/${f.client_code}/${f.project_code}/naming`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ values: naming }) }); } catch { /* it can be entered later in the team screen */ }
      }
      if (issuer) {                                                    // the company this project issues in the name of (the default one when not chosen)
        try { await api(`/projects/${f.client_code}/${f.project_code}/parties`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ issuer, team: {} }) }); } catch { /* the default issuer stays */ }
      }
      onCreated(created);
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors);
      else setGeneral(t("projects.error.generic"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={submit} noValidate>
      <div className="row between">
        <h2 style={{ margin: 0 }}>{t("projects.new")}</h2>
        <button type="button" onClick={onCancel}>{t("projects.cancel")}</button>
      </div>
      <State loading={opts.loading} error={opts.error} />
      {opts.data && (
        <>
          <div className="fields">
            <Field label={t("projects.clientName")} error={errors.client_code} hint={saved.data && saved.data.length === 0 ? undefined : t("np.clientHelp")}>
              <select value={f.client_code} onChange={(e) => { const c = saved.data?.find((x) => x.id === e.target.value); set({ client_code: c?.id ?? "", client_name: c?.name ?? "" }); }}>
                <option value="">{t("np.pickClient")}</option>
                {saved.data?.map((c) => <option key={c.id} value={c.id}>{c.id} · {c.name}{complete(c) ? "" : ` (${t("np.incomplete")})`}</option>)}
              </select>
              {saved.data && saved.data.length === 0 && <small className="err">{t("np.noClients")}</small>}
              <a className="muted" href="/data">{t("np.registerClient")}</a>
            </Field>
            {namingFieldsOf(saved.data?.find((c) => c.id === f.client_code)).map((k) => (
              <Field key={k} label={t(("naming.f." + k) as Key)} error={errors["naming." + k]} hint={t("np.namingHelp")}>
                <input className="mono" value={naming[k] ?? ""} onChange={(e) => setNaming({ ...naming, [k]: e.target.value })} />
              </Field>
            ))}
            {issuers.data && issuers.data.length > 0 && (
              <Field label={t("np.issuer")} hint={t("np.issuerHelp")}>
                <select value={f.issuer ?? ""} onChange={(e) => set({ issuer: e.target.value })}>
                  {issuers.data.map((i) => <option key={i.id} value={i.default ? "" : i.id}>{i.legal_name}{i.default ? ` · ${t("data.default")}` : ""}</option>)}
                </select>
              </Field>
            )}
            <Field label={t("projects.projectCode")} error={errors.project_code}>
              <input className="mono" value={f.project_code} onChange={(e) => set({ project_code: e.target.value })} />
            </Field>
            <Field label={t("projects.projectName")} error={errors.project_name}>
              <input value={f.project_name} onChange={(e) => set({ project_name: e.target.value })} />
            </Field>
            <Field label={t("projects.jurisdiction")} error={errors.jurisdiction}>
              <select value={f.jurisdiction} onChange={(e) => set({ jurisdiction: e.target.value })}>
                {opts.data.jurisdictions.map((j) => <option key={j.id} value={j.id}>{j.id} · {j.name}</option>)}
              </select>
            </Field>
            <Field label={t("projects.methodology")} error={errors.methodology}>
              <select value={f.methodology} onChange={(e) => set({ methodology: e.target.value })}>
                {opts.data.methodologies.map((m) => (
                  <option key={m.id} value={m.id} disabled={!m.available}>{m.name}{m.available ? "" : ` (${t("projects.soon")})`}</option>
                ))}
              </select>
            </Field>
            <Field label={t("projects.locale")} error={errors.locale}>
              <select value={f.locale} onChange={(e) => set({ locale: e.target.value })}>
                {opts.data.locales.map((l) => <option key={l} value={l}>{t(("locale." + l) as Key) === ("locale." + l) ? l : t(("locale." + l) as Key)}</option>)}
              </select>
            </Field>
            <Field label={t("projects.phase")} error={errors.phase}>
              <select value={f.phase} onChange={(e) => set({ phase: e.target.value, end_phase: opts.data!.phases.indexOf(f.end_phase ?? "ASB") < opts.data!.phases.indexOf(e.target.value) ? e.target.value : f.end_phase })}>
                {opts.data.phases.map((p) => <option key={p} value={p}>{t(("phase.full." + p) as Key)}</option>)}
              </select>
            </Field>
            <Field label={t("projects.phaseEnd")} error={errors.end_phase}>
              <select value={f.end_phase ?? "ASB"} onChange={(e) => set({ end_phase: e.target.value })}>
                {opts.data.phases.filter((p) => opts.data!.phases.indexOf(p) >= opts.data!.phases.indexOf(f.phase)).map((p) => <option key={p} value={p}>{t(("phase.full." + p) as Key)}</option>)}
              </select>
            </Field>
          </div>
          <Field label={t("projects.disciplines")} error={errors.disciplines}>
            <div className="row">
              {jur?.disciplines.map((d) => (
                <label key={d} className="row chip">
                  <input type="checkbox" checked={f.disciplines.includes(d)} onChange={() => toggle(d)} />
                  {t(("projects.disc." + d) as Key) === ("projects.disc." + d) ? d : t(("projects.disc." + d) as Key)}
                </label>
              ))}
            </div>
          </Field>
          {general && <div className="alert bad">{general}</div>}
          <div className="row" style={{ marginTop: 14 }}>
            <button className="primary" type="submit" disabled={busy}>{t("projects.create")}</button>
            <Badge>{f.client_code || "…"} / {f.project_code || "…"}</Badge>
          </div>
        </>
      )}
    </form>
  );
}

function Field({ label, error, hint, children }: { label: string; error?: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && !error && <small className="muted">{hint}</small>}
      {error && <small className="err">{error}</small>}
    </label>
  );
}
