import { FormEvent, useEffect, useState } from "react";
import { ApiError, ClientRecord, DisciplineCatalog, NewProjectBody, Project, ProjectOptions, api, useApi } from "./api";
import { Badge, State } from "./components";
import { Key, useI18n } from "./i18n";

/** A client is complete when it has what the title blocks and documents need from it: its name and its tax id. */
const complete = (c: ClientRecord) => !!c.name.trim() && !!(c.tax_id ?? "").trim();

/** The data of the project that the naming of the client's documents asks for (task, area, order): only a client with a naming of its own asks for them. */
const NAMING_FIELDS = ["task", "area", "so"] as const;
const namingFieldsOf = (c?: ClientRecord): string[] => (c?.naming_custom && c.naming ? NAMING_FIELDS.filter((f) => c.naming!.template.includes(`{${f}}`)) : []);

/** Fills the {name} marks of a text (the dictionary holds plain strings). */
const fill = (text: string, values: Record<string, string>) => text.replace(/\{(\w+)\}/g, (_, k: string) => values[k] ?? "");

/** Keeps the scope only for the disciplines still chosen, and never an unknown subdiscipline. */
export function scopeFor(disciplines: string[], scope: Record<string, string[]>, catalog: DisciplineCatalog[]): Record<string, string[]> {
  const out: Record<string, string[]> = {};
  for (const d of disciplines) {
    const known = new Set(catalog.find((c) => c.discipline === d)?.subdisciplines.map((s) => s.id) ?? []);
    const kept = (scope[d] ?? []).filter((s) => known.has(s));
    if (kept.length) out[d] = kept;
  }
  return out;
}

/** Keeps the element types only under the subdisciplines still chosen, and never an unknown type. */
export function kindsFor(kinds: Record<string, Record<string, string[]>>, scope: Record<string, string[]>, catalog: DisciplineCatalog[]): Record<string, Record<string, string[]>> {
  const out: Record<string, Record<string, string[]>> = {};
  for (const [d, bySub] of Object.entries(kinds)) {
    for (const [sub, codes] of Object.entries(bySub)) {
      const known = new Set(catalog.find((c) => c.discipline === d)?.subdisciplines.find((s) => s.id === sub)?.types.map((x) => x.id) ?? []);
      const kept = codes.filter((c) => known.has(c));
      if (!(scope[d] ?? []).includes(sub) || kept.length === 0) continue;
      out[d] = { ...(out[d] ?? {}), [sub]: kept };
    }
  }
  return out;
}

export default function NewProject({ onCreated, onCancel }: { onCreated: (p: Project & { plugins_locked?: number }) => void; onCancel: () => void }) {
  const { t, lang } = useI18n();
  const opts = useApi<ProjectOptions>("/projects/options");
  const saved = useApi<ClientRecord[]>("/data/clients");
  const issuers = useApi<{ id: string; legal_name: string; default: boolean }[]>("/data/issuers");      // staff only: for customers the list is just empty           // saved clients (master data); not available to end users: the list is ju
  const [f, setF] = useState<NewProjectBody>({
    client_name: "", client_code: "", project_code: "", project_name: "", jurisdiction: "AR", methodology: "pm2",
    locale: "es", disciplines: [], phase: "IC", end_phase: "ASB",
  });
  const [scope, setScope] = useState<Record<string, string[]>>({});
  const [kinds, setKinds] = useState<Record<string, Record<string, string[]>>>({});
  const [naming, setNaming] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // the disciplines and their questions come from the engine for the chosen jurisdiction
  const catalog = useApi<DisciplineCatalog[]>(`/projects/catalog?jurisdiction=${encodeURIComponent(f.jurisdiction)}`);
  const jurisdictionDisciplines = catalog.data?.map((c) => c.discipline) ?? [];

  useEffect(() => {
    if (!catalog.data) return;
    setF((x) => ({ ...x, disciplines: x.disciplines.filter((d) => catalog.data!.some((c) => c.discipline === d)) }));
    setScope((s) => scopeFor(Object.keys(s), s, catalog.data!));
    setKinds((k) => kindsFor(k, scopeFor(Object.keys(k), {}, catalog.data!), catalog.data!));
  }, [catalog.data]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (patch: Partial<NewProjectBody>) => setF((x) => ({ ...x, ...patch }));

  // choosing a discipline opens its questions; leaving it closes them and forgets its answers
  const toggle = (d: string) => {
    const on = f.disciplines.includes(d);
    set({ disciplines: on ? f.disciplines.filter((x) => x !== d) : [...f.disciplines, d] });
    if (on) {
      setScope((s) => { const { [d]: _gone, ...rest } = s; return rest; });
      setKinds((k) => { const { [d]: _gone, ...rest } = k; return rest; });
    }
  };
  const toggleSub = (d: string, id: string) => {
    if ((scope[d] ?? []).includes(id)) dropSubKinds(d, id);
    setScope((s) => {
      const cur = s[d] ?? [];
      return { ...s, [d]: cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id] };
    });
  };
  const toggleKind = (d: string, sub: string, code: string) => setKinds((k) => {
    const cur = k[d]?.[sub] ?? [];
    return { ...k, [d]: { ...(k[d] ?? {}), [sub]: cur.includes(code) ? cur.filter((x) => x !== code) : [...cur, code] } };
  });
  const dropSubKinds = (d: string, sub: string) => setKinds((k) => {
    if (!k[d]?.[sub]) return k;
    const { [sub]: _gone, ...rest } = k[d];
    return { ...k, [d]: rest };
  });

  const labelOf = (c: DisciplineCatalog) => {
    const key = "projects.disc." + c.discipline;
    const tr = t(key as Key);
    return tr === key ? c.name[lang === "en" ? "en" : "es"] : tr;
  };
  const subLabel = (s: { name: { es: string; en: string } }) => s.name[lang === "en" ? "en" : "es"];

  const summary = f.disciplines.map((d) => {
    const c = catalog.data?.find((x) => x.discipline === d);
    const picked = scope[d] ?? [];
    const names = picked.map((id) => c?.subdisciplines.find((s) => s.id === id)).filter(Boolean).map((s) => subLabel(s!));
    return `${c ? labelOf(c) : d}${names.length ? ` (${names.join(", ")})` : ""}`;
  });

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
      const { issuer, ...rest } = f;
      const chosen = scopeFor(f.disciplines, scope, catalog.data ?? []);
      const body = { ...rest, subdisciplines: chosen, element_types: kindsFor(kinds, chosen, catalog.data ?? []) };
      const created = await api<Project>("/projects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (namingFieldsOf(client).length) {                                // what the client's naming asks of the project, to name its documents
        try { await api(`/projects/${f.client_code}/${f.project_code}/naming`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ values: naming }) }); } catch { /* it can be entered later in the team s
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
          <section className="form-section">
            <h3>{t("projects.clientName")}</h3>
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
            </div>
          </section>

          <section className="form-section">
            <h3>{t("np.scopeTitle")}</h3>
            <p className="muted">{t("np.scopeHelp")}</p>
            <div className="discipline-grid" role="group" aria-label={t("np.scopeTitle")}>
              {catalog.data?.map((c) => {
                const on = f.disciplines.includes(c.discipline);
                return (
                  <button type="button" key={c.discipline} className={"discipline-card" + (on ? " on" : "")} aria-pressed={on}
                    onClick={() => toggle(c.discipline)}>
                    <span>{labelOf(c)}</span>
                    {c.subdisciplines.length > 0 && <small className="muted">{c.subdisciplines.length} {t("np.questions")}</small>}
                  </button>
                );
              })}
            </div>
            {errors.disciplines && <small className="err">{errors.disciplines}</small>}

            {catalog.data && f.disciplines.map((d) => {
              const c = catalog.data!.find((x) => x.discipline === d);
              if (!c) return null;
              const picked = scope[d] ?? [];
              return (
                <div key={d} className="scope-question">
                  <strong>{fill(t("np.scopeQuestion"), { discipline: labelOf(c) })}</strong>
                  {c.subdisciplines.length === 0 ? (
                    <small className="muted">{t("np.scopeAll")}</small>
                  ) : (
                    <div className="row chips" role="group" aria-label={fill(t("np.scopeQuestion"), { discipline: labelOf(c) })}>
                      {c.subdisciplines.map((s) => (
                        <label key={s.id} className={"row chip" + (picked.includes(s.id) ? " on" : "")}>
                          <input type="checkbox" checked={picked.includes(s.id)} onChange={() => toggleSub(d, s.id)} />
                          {subLabel(s)}
                        </label>
                      ))}
                    </div>
                  )}
                  {errors.subdisciplines && <small className="err">{errors.subdisciplines}</small>}
                  {c.subdisciplines.filter((s) => picked.includes(s.id) && s.types.length > 0).map((s) => {
                    const chosenKinds = kinds[d]?.[s.id] ?? [];
                    return (
                      <div key={s.id} className="kind-question">
                        <span>{fill(t("np.kindsQuestion"), { subdiscipline: subLabel(s) })}</span>
                        <div className="row chips" role="group" aria-label={fill(t("np.kindsQuestion"), { subdiscipline: subLabel(s) })}>
                          {s.types.map((x) => (
                            <label key={x.id} className={"row chip" + (chosenKinds.includes(x.id) ? " on" : "")}>
                              <input type="checkbox" checked={chosenKinds.includes(x.id)} onChange={() => toggleKind(d, s.id, x.id)} />
                              {x.name[lang === "en" ? "en" : "es"]}
                            </label>
                          ))}
                        </div>
                        {chosenKinds.length === 0 && <small className="muted">{t("np.kindsAll")}</small>}
                      </div>
                    );
                  })}
                  {errors.element_types && <small className="err">{errors.element_types}</small>}
                </div>
              );
            })}
            {f.disciplines.length === 0 && <small className="muted">{t("np.scopeEmpty")}</small>}
            {f.disciplines.length > 0 && <small className="muted">{fill(t("np.scopeSummary"), { summary: summary.join(" · ") })}</small>}
          </section>

          <details className="form-section">
            <summary>{t("np.advanced")}</summary>
            <div className="fields">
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
          </details>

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
