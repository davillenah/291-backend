import { FormEvent, useEffect, useMemo, useState } from "react";
import { ApiError, Badge, DocumentCatalog, InputItem, Key, RequirementItem, State, api, useApi, useI18n } from "@epc/ui";
import { DELIVERABLES, Filter, byFilter, countBy, typeKey } from "./requirementFilters";
import { systemOn, tick, tickSystem } from "./documentsModel";

const JSON_HEADERS = { "Content-Type": "application/json" };
const TYPES = ["funcional", "no funcional", "restricción", "documental"];

interface Draft { statement: string; type: string; priority: string; discipline: string; deliverable: string; documents: string[]; description: string; acceptance: string[]; checklist: { text: string; done: boolean }[]; open_questions: string[]; source_intake: string[] }
const blank = (discipline: string): Draft => ({ statement: "", type: "funcional", priority: "media", discipline, deliverable: "", documents: [], description: "", acceptance: [], checklist: [], open_questions: [], source_intake: [] });
const draftOf = (r: RequirementItem): Draft => ({ statement: r.statement, type: r.type, priority: r.priority, discipline: r.discipline, deliverable: r.deliverable ?? "", documents: r.documents ?? [], description: r.description ?? "", acceptance: r.acceptance, checklist: r.checklist ?? [], open_questions: r.open_questions, source_intake: r.source_intake ?? [] });

/** The requirements of a project: the disciplines on the left, the requirement being read or written in the middle (its description, its checklist, how it is verified, its open questions) and the kinds of requirement
 *  on the right (functional, constraints, and the deliverables: analysis, drawings, calculation memos...). A requirement can be written by hand: when the analysis is not left to Claude, or to add what nobody sent. */
export default function Requirements({ canWrite, base, rev, onChange, disciplines, startFrom }: { canWrite: boolean; base: string; rev: number; onChange: () => void; disciplines: string[]; startFrom?: string }) {
  const { t } = useI18n();
  const { data, loading, error } = useApi<RequirementItem[]>(base + "/requirements?r=" + rev);
  const inputs = useApi<InputItem[]>(startFrom ? base + "/inputs?r=" + rev : null);
  const [disc, setDisc] = useState("");
  const [filter, setFilter] = useState<Filter>({ type: "", deliverable: "" });
  const [sel, setSel] = useState<string>("");                          // the id of the requirement open, or "new"
  const [from, setFrom] = useState<InputItem | null>(null);
  useEffect(() => {                                                   // coming from an input to analyze it by hand: a new requirement that points at it
    const it = startFrom ? inputs.data?.find((x) => x.id === startFrom) : undefined;
    if (it && canWrite) { setFrom(it); setSel("new"); }
  }, [startFrom, inputs.data, canWrite]);
  const all = data ?? [];
  const rows = useMemo(() => byFilter(all, disc, filter), [all, disc, filter]);
  const current = sel === "new" ? null : all.find((r) => r.id === sel) ?? null;
  const tabs = [...disciplines, "general"];

  return (
    <>
      <p className="help">{t("u.r.help")}</p>
      <State loading={loading} error={error} />
      <div className="reqwork">
        <nav className="card reqnav" aria-label={t("u.r.byDiscipline")}>
          <h3>{t("u.r.byDiscipline")}</h3>
          <button className={disc === "" ? "on" : ""} onClick={() => setDisc("")}><span>{t("u.r.all")}</span><span className="muted">{all.length}</span></button>
          {tabs.map((x) => (
            <button key={x} className={disc === x ? "on" : ""} onClick={() => setDisc(x)}>
              <span>{x === "general" ? t("u.r.general") : t(("projects.disc." + x) as Key)}</span><span className="muted">{all.filter((r) => r.discipline === x).length}</span>
            </button>
          ))}
        </nav>

        <div className="grid" style={{ gap: 12 }}>
          {canWrite && <div><button className="primary" onClick={() => { setFrom(null); setSel("new"); }}>{t("u.r.new")}</button></div>}
          <div className="reqrows">
            {rows.length === 0 && <div className="state">{all.length === 0 ? t("u.r.none") : t("u.r.noneHere")}</div>}
            {rows.map((r) => (
              <button key={r.id} className={"reqrow" + (sel === r.id ? " on" : "")} onClick={() => setSel(r.id)}>
                <span className="mono muted">{r.id}</span>
                <span>{r.statement}</span>
                <span className="row">
                  <Badge tone={r.priority === "alta" ? "bad" : r.priority === "media" ? "warn" : undefined}>{t(("u.r.prio." + r.priority) as Key)}</Badge>
                  <Badge tone={r.status === "abierto" ? "warn" : "ok"}>{t(("u.r.status." + r.status) as Key)}</Badge>
                </span>
              </button>
            ))}
          </div>
          {sel === "new" && canWrite && <Editor key="new" base={base} disciplines={tabs} initial={{ ...blank(disc || tabs[0]), source_intake: from ? [from.id] : [], description: from?.text ?? "" }} from={from} onDone={(id) => { setSel(id); onChange(); }} onCancel={() => { setSel(""); setFrom(null); }} />}
          {current && <Detail key={current.id + (current.open_questions.length) + (current.answered_questions?.length ?? 0)} r={current} canWrite={canWrite} base={base} disciplines={tabs} onChange={onChange} onDeleted={() => { setSel(""); onChange(); }} />}
          {!current && sel !== "new" && <div className="state">{t("u.r.pick")}</div>}
        </div>

        <nav className="card reqnav" aria-label={t("u.r.kinds")}>
          <h3>{t("u.r.kinds")}</h3>
          <button className={filter.type === "" ? "on" : ""} onClick={() => setFilter({ type: "", deliverable: "" })}><span>{t("u.r.all")}</span><span className="muted">{all.length}</span></button>
          {TYPES.map((ty) => (
            <div key={ty} style={{ display: "contents" }}>
              <button className={filter.type === ty && !filter.deliverable ? "on" : ""} onClick={() => setFilter({ type: ty, deliverable: "" })}><span>{t(typeKey(ty) as Key)}</span><span className="muted">{countBy(all, disc, { type: ty, deliverable: "" })}</span></button>
              {ty === "documental" && DELIVERABLES.map((dl) => (
                <button key={dl} className={"sub" + (filter.type === ty && filter.deliverable === dl ? " on" : "")} onClick={() => setFilter({ type: ty, deliverable: dl })}><span>{t(("u.r.del." + dl) as Key)}</span><span className="muted">{countBy(all, disc, { type: ty, deliverable: dl })}</span></button>
              ))}
            </div>
          ))}
        </nav>
      </div>
    </>
  );
}

/** A requirement as it is: read it, and, for who may write, change it in place, tick its checklist, answer its open questions. */
function Detail({ r, canWrite, base, disciplines, onChange, onDeleted }: { r: RequirementItem; canWrite: boolean; base: string; disciplines: string[]; onChange: () => void; onDeleted: () => void }) {
  const { t } = useI18n();
  if (canWrite) return <Editor base={base} id={r.id} disciplines={disciplines} initial={draftOf(r)} requirement={r} onDone={onChange} onDeleted={onDeleted} />;
  return (
    <div className="card">
      <div className="row between"><span className="mono muted">{r.id}</span><Badge tone={r.status === "abierto" ? "warn" : "ok"}>{t(("u.r.status." + r.status) as Key)}</Badge></div>
      <p style={{ margin: "8px 0", fontWeight: 600 }}>{r.statement}</p>
      {r.description && <p style={{ whiteSpace: "pre-wrap" }}>{r.description}</p>}
      {(r.checklist ?? []).length > 0 && <><h4>{t("u.r.checklist")}</h4><ul>{r.checklist!.map((c, i) => <li key={i}>{c.done ? "☑" : "☐"} {c.text}</li>)}</ul></>}
      {r.acceptance.length > 0 && <><h4>{t("u.r.acceptance")}</h4><ul>{r.acceptance.map((a) => <li key={a}>{a}</li>)}</ul></>}
      {r.open_questions.length > 0 && <><h4 className="warnh">{t("u.r.questions")}</h4><ul className="qlist">{r.open_questions.map((q) => <li key={q}>{q}</li>)}</ul></>}
    </div>
  );
}

function Editor({ base, id, disciplines, initial, requirement, from, onDone, onCancel, onDeleted }: { base: string; id?: string; disciplines: string[]; initial: Draft; requirement?: RequirementItem; from?: InputItem | null; onDone: (id: string) => void; onCancel?: () => void; onDeleted?: () => void }) {
  const { t, lang } = useI18n();
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  const [d, setD] = useState<Draft>(initial);
  const spec = catalog.data?.[d.discipline];                          // the documents of the discipline of the requirement, and its systems
  const docs = spec?.documents ?? [];
  const systems = spec?.systems ?? [];
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [mark, setMark] = useState(!!from);
  const set = (patch: Partial<Draft>) => { setD((x) => ({ ...x, ...patch })); setSaved(false); };
  const list = (key: "acceptance" | "open_questions", i: number, v: string) => set({ [key]: d[key].map((x, j) => (j === i ? v : x)) } as Partial<Draft>);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setErrs({});
    try {
      const body = JSON.stringify({ ...d, deliverable: d.type === "documental" ? d.deliverable : "", documents: d.type === "documental" ? d.documents : [] });
      const out = await api<RequirementItem>(id ? `${base}/requirements/${id}` : `${base}/requirements`, { method: id ? "PUT" : "POST", headers: JSON_HEADERS, body });
      if (!id && from && mark) { try { await api(`${base}/inputs/${from.id}/status`, { method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ status: "structured" }) }); } catch { /* the requirement is saved: the input can be marked from its list */ } }
      setSaved(true); onDone(out.id);
    } catch (x) {
      setErrs(x instanceof ApiError ? x.fieldErrors : { statement: "error" });
    } finally { setBusy(false); }
  };
  const remove = async () => {
    if (!id || !window.confirm(t("u.r.confirmDelete"))) return;
    try { await api(`${base}/requirements/${id}`, { method: "DELETE" }); onDeleted?.(); } catch { setErrs({ statement: "error" }); }
  };

  return (
    <form className="card reqedit" onSubmit={save} noValidate>
      <div className="row between">
        <span className="mono muted">{id ?? t("u.r.new")}</span>
        <span className="row">
          {requirement && <Badge>{requirement.origin === "manual" ? t("u.r.manual") : t("u.r.byClaude")}</Badge>}
          {requirement && <Badge tone={requirement.status === "abierto" ? "warn" : "ok"}>{t(("u.r.status." + requirement.status) as Key)}</Badge>}
        </span>
      </div>
      {from && <p className="muted small">{t("u.r.fromInput")}: <b>{from.title}</b></p>}
      <label className="field"><span>{t("u.r.statement")}</span>
        <textarea rows={2} value={d.statement} onChange={(e) => set({ statement: e.target.value })} aria-label={t("u.r.statement")} />
        {errs.statement ? <small className="err">{errs.statement}</small> : <small className="muted">{t("u.r.statementHelp")}</small>}
      </label>
      <div className="fields">
        <label className="field"><span>{t("u.r.type")}</span>
          <select value={d.type} onChange={(e) => set({ type: e.target.value })}>{TYPES.map((ty) => <option key={ty} value={ty}>{t(typeKey(ty) as Key)}</option>)}</select>
        </label>
        {d.type === "documental" && (
          <label className="field"><span>{t("u.r.deliverable")}</span>
            <select value={d.deliverable} onChange={(e) => set({ deliverable: e.target.value })}>
              <option value="" />{DELIVERABLES.map((dl) => <option key={dl} value={dl}>{t(("u.r.del." + dl) as Key)}</option>)}
            </select>
            {errs.deliverable && <small className="err">{errs.deliverable}</small>}
          </label>
        )}
        <label className="field"><span>{t("u.r.priority")}</span>
          <select value={d.priority} onChange={(e) => set({ priority: e.target.value })}>{["alta", "media", "baja"].map((p) => <option key={p} value={p}>{t(("u.r.prio." + p) as Key)}</option>)}</select>
        </label>
        <label className="field"><span>{t("u.r.discipline")}</span>
          <select value={d.discipline} onChange={(e) => set({ discipline: e.target.value, documents: [] })}>{disciplines.map((x) => <option key={x} value={x}>{x === "general" ? t("u.r.general") : t(("projects.disc." + x) as Key)}</option>)}</select>
          {errs.discipline && <small className="err">{errs.discipline}</small>}
        </label>
      </div>
      {d.type === "documental" && d.discipline !== "general" && (
        <fieldset className="field docpick">
          <legend>{t("u.r.documents")}</legend>
          <small className="muted">{t("u.r.documentsHelp")}</small>
          {systems.length > 1 && (
            <div className="docgroup">
              <h5>{t("u.r.systems")}</h5>
              <div className="row" style={{ flexWrap: "wrap", gap: 12 }}>
                {systems.filter((s) => s.key !== "general").map((s) => (
                  <label key={s.key} className="checkrow"><input type="checkbox" checked={systemOn(docs, d.documents, s.key)} onChange={(e) => set({ documents: tickSystem(docs, d.documents, s.key, e.target.checked) })} /><span>{s[lang]}</span></label>
                ))}
              </div>
            </div>
          )}
          {DELIVERABLES.map((g) => {
            const inGroup = docs.filter((x) => x.group === g);
            return inGroup.length === 0 ? null : (
              <div key={g} className="docgroup">
                <h5>{t(("u.r.del." + g) as Key)}</h5>
                {inGroup.map((doc) => (
                  <label key={doc.key} className="checkrow">
                    <input type="checkbox" checked={d.documents.includes(doc.key)} onChange={(e) => set({ documents: tick(docs, d.documents, doc.key, e.target.checked) })} />
                    <span>{doc[lang]}</span>
                    {systems.length > 1 && doc.system !== "general" && <span className="badge">{systems.find((s) => s.key === doc.system)?.[lang]}</span>}
                    <span className="muted small mono">.{doc.format}</span>
                    {doc.after.length > 0 && <span className="muted small">{t("u.r.requires")}: {doc.after.map((k) => docs.find((x) => x.key === k)?.[lang] ?? k).join(", ")}</span>}
                  </label>
                ))}
              </div>
            );
          })}
          {errs.documents && <small className="err">{errs.documents}</small>}
        </fieldset>
      )}
      <label className="field"><span>{t("u.r.description")}</span>
        <textarea rows={5} value={d.description} onChange={(e) => set({ description: e.target.value })} />
      </label>

      <h4>{t("u.r.checklist")}</h4>
      {d.checklist.map((c, i) => (
        <div key={i} className={"checkrow" + (c.done ? " done" : "")}>
          <input type="checkbox" checked={c.done} onChange={(e) => set({ checklist: d.checklist.map((x, j) => (j === i ? { ...x, done: e.target.checked } : x)) })} aria-label={c.text} />
          <input type="text" value={c.text} onChange={(e) => set({ checklist: d.checklist.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)) })} />
          <button type="button" onClick={() => set({ checklist: d.checklist.filter((_, j) => j !== i) })} aria-label={t("u.r.delete")}>×</button>
        </div>
      ))}
      <button type="button" onClick={() => set({ checklist: [...d.checklist, { text: "", done: false }] })}>{t("u.r.addItem")}</button>

      <h4>{t("u.r.acceptance")}</h4>
      {d.acceptance.map((a, i) => (
        <div key={i} className="checkrow"><span>•</span><input type="text" value={a} placeholder={t("u.r.acceptancePlaceholder")} onChange={(e) => list("acceptance", i, e.target.value)} /><button type="button" onClick={() => set({ acceptance: d.acceptance.filter((_, j) => j !== i) })} aria-label={t("u.r.delete")}>×</button></div>
      ))}
      <button type="button" onClick={() => set({ acceptance: [...d.acceptance, ""] })}>{t("u.r.addAcceptance")}</button>

      <h4 className="warnh">{t("u.r.questions")}</h4>
      {d.open_questions.map((q, i) => (
        <div key={i} className="checkrow"><span>?</span><input type="text" value={q} placeholder={t("u.r.questionPlaceholder")} onChange={(e) => list("open_questions", i, e.target.value)} /><button type="button" onClick={() => set({ open_questions: d.open_questions.filter((_, j) => j !== i) })} aria-label={t("u.r.delete")}>×</button></div>
      ))}
      <button type="button" onClick={() => set({ open_questions: [...d.open_questions, ""] })}>{t("u.r.addQuestion")}</button>
      {requirement && requirement.open_questions.length > 0 && <ul className="qlist">{requirement.open_questions.map((q) => <OpenQuestion key={q} base={base} reqId={requirement.id} question={q} onAnswered={() => onDone(requirement.id)} />)}</ul>}
      {(requirement?.answered_questions ?? []).length > 0 && (
        <>
          <h4 className="okh">{t("u.r.answered")}</h4>
          <ul className="qlist">
            {requirement!.answered_questions!.map((a, i) => (
              <li key={i}><div>{a.question}</div><div className="answer">{a.answer}</div><div className="muted small">{t("u.r.answeredBy")} {a.by} · {new Date(a.at).toLocaleString()}</div></li>
            ))}
          </ul>
        </>
      )}
      {requirement && <div className="muted small">{t("u.r.origin")}: {requirement.source_titles.join(", ") || "—"}</div>}
      {from && <label className="small" style={{ display: "block", marginTop: 8 }}><input type="checkbox" checked={mark} onChange={(e) => setMark(e.target.checked)} /> {t("u.r.markAnalyzed")}</label>}
      <div className="row" style={{ marginTop: 12 }}>
        <button className="primary" type="submit" disabled={busy || !d.statement.trim()}>{t("u.r.save")}</button>
        {onCancel && <button type="button" onClick={onCancel}>{t("u.r.cancel")}</button>}
        {id && <button type="button" onClick={remove}>{t("u.r.delete")}</button>}
        {saved && <span className="muted small" role="status">{t("u.r.saved")}</span>}
      </div>
    </form>
  );
}

/** An open question: click "Responder", write the answer; it is stored with who answered and when. */
function OpenQuestion({ base, reqId, question, onAnswered }: { base: string; reqId: string; question: string; onAnswered: () => void }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const save = async () => {
    setBusy(true); setErr("");
    try {
      await api(`${base}/requirements/${reqId}/answer`, { method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ question, answer: text }) });
      onAnswered();
    } catch (x) { setErr(x instanceof ApiError ? Object.values(x.fieldErrors).join(", ") || String(x.status) : "error"); } finally { setBusy(false); }
  };
  return (
    <li>
      {!open ? (
        <button type="button" className="qbtn" onClick={() => setOpen(true)} title={t("u.r.answer")}>{question} <span className="qhint">{t("u.r.answer")} →</span></button>
      ) : (
        <div>
          <div>{question}</div>
          <textarea autoFocus rows={3} value={text} onChange={(e) => setText(e.target.value)} placeholder={t("u.r.answerPlaceholder")} style={{ width: "100%", marginTop: 6 }} />
          {err && <div className="small" style={{ color: "var(--bad)" }}>{err}</div>}
          <div className="row" style={{ marginTop: 6 }}>
            <button type="button" className="primary" onClick={save} disabled={busy || !text.trim()}>{t("u.r.saveAnswer")}</button>
            <button type="button" onClick={() => { setOpen(false); setText(""); }}>{t("common.close")}</button>
          </div>
        </div>
      )}
    </li>
  );
}
