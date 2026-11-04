import { useEffect, useState } from "react";
import { DeliverableItem, DocumentCatalog, JSON_HEADERS, Key, State, api, errorText, useApi, useI18n } from "@epc/ui";
import AnalysisEditor from "./AnalysisEditor";
import CsvGrid from "./CsvGrid";
import EngineeringFiles from "./EngineeringFiles";
import Memos from "./Memos";

type Panel = "" | "memos" | "files";
interface Source { id: string; name: string; doc?: string; kind: "" | "markdown" | "csv"; text: string; ready: boolean; generated?: boolean; path: string }

const READY = ["in_review", "delivered"];
const TOOL_ICON: Record<string, string> = { memos: "📄", files: "🗂", layout: "📐", sld: "⚡" };

/** The documents of a discipline as they were registered (from a deliverable requirement): the list of the ones that can be worked on now (the ones that wait for another are not shown; the ready ones are checked),
 *  the editor of the one chosen (plain text a git can follow: Markdown or CSV, rendered when it is issued) and a bar of tools; the memos and the files of the project open below. */
export default function Documents({ client, code, discipline, canWrite, panel, onPanel, onWork }: { client: string; code: string; discipline: string; canWrite: boolean; panel: Panel | string; onPanel: (p: Panel) => void; onWork: (tool: string) => void }) {
  const { t, lang } = useI18n();
  const [rev, setRev] = useState(0);
  const [picked, setPicked] = useState("");
  const list = useApi<DeliverableItem[]>(`/app/projects/${client}/${code}/deliverables?r=${rev}`);
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  if (!list.data || !catalog.data) return <State loading={list.loading || catalog.loading} error={list.error || catalog.error} />;
  const known = catalog.data[discipline]?.documents ?? [];
  const order = (x: DeliverableItem) => known.findIndex((k) => k.key === x.doc);
  const all = list.data.filter((x) => x.discipline === discipline && x.doc);
  const rows = all.filter((x) => (x.blocked_by ?? []).length === 0).sort((a, b) => order(a) - order(b));          // what is not yet enabled stays out of the list
  const current = rows.find((x) => x.id === picked) ?? rows[0];
  const tool = known.find((k) => k.key === current?.doc)?.tool ?? "";
  const toggle = (p: Panel) => onPanel(panel === p ? "" : p);
  return (
    <>
      {all.length === 0 ? <div className="state">{t("eng.documents.none")}</div> : (
        <div className="docwork">
          <nav className="doclist" aria-label={t("eng.sub.documents")}>
            {rows.map((x) => (
              <button key={x.id} className={"docitem" + (current?.id === x.id ? " on" : "") + (READY.includes(x.status) ? " ready" : "")} title={x.code} onClick={() => setPicked(x.id)}>
                <span className="tick" aria-hidden>{READY.includes(x.status) ? "✓" : ""}</span>
                <span>{known.find((k) => k.key === x.doc)?.[lang] ?? x.name}</span>
              </button>
            ))}
          </nav>
          <div className="docedit">
            {current ? <Editor key={current.id} client={client} code={code} item={current} tool={tool} canWrite={canWrite} onWork={onWork} onChanged={() => setRev((r) => r + 1)} /> : <div className="state">{t("eng.documents.pick")}</div>}
          </div>
          <div className="doctools" role="toolbar" aria-label={t("eng.documents.tools")}>
            {(["memos", "files"] as const).map((p) => <button key={p} className={panel === p ? "on" : ""} title={t(("eng.sub." + p) as Key)} aria-label={t(("eng.sub." + p) as Key)} onClick={() => toggle(p)}>{TOOL_ICON[p]}</button>)}
            {["layout", ...(discipline === "electrical" ? ["sld"] : [])].map((x) => <button key={x} title={t(("eng.sub." + x) as Key)} aria-label={t(("eng.sub." + x) as Key)} onClick={() => onWork(x)}>{TOOL_ICON[x]}</button>)}
          </div>
        </div>
      )}
      {panel === "memos" && <><h3>{t("eng.sub.memos")}</h3><Memos client={client} code={code} canWrite={canWrite} onOpenFiles={() => onPanel("files")} /></>}
      {panel === "files" && <><h3>{t("eng.sub.files")}</h3><EngineeringFiles client={client} code={code} discipline={discipline} /></>}
    </>
  );
}

/** The editor of one document: its text (what git follows), saved by hand, and the mark that it is ready to issue. A drawing is made with its own tool. */
function Editor({ client, code, item, tool, canWrite, onWork, onChanged }: { client: string; code: string; item: DeliverableItem; tool: string; canWrite: boolean; onWork: (tool: string) => void; onChanged: () => void }) {
  const { t } = useI18n();
  const url = `/projects/${client}/${code}/engineering/documents/${item.id}/source`;
  const [rev, setRev] = useState(0);
  const src = useApi<Source>(`${url}?r=${rev}`);
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { if (src.data) setText(src.data.text); }, [src.data]);
  if (!src.data) return <State loading={src.loading} error={src.error} />;
  const s = src.data;
  const put = (ready?: boolean) => api(url, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ text, ready }) });
  const save = async (ready?: boolean) => {
    try {
      await put(ready);
      setMsg(t("eng.documents.saved"));
      setRev((r) => r + 1);
      onChanged();
    } catch (e) { setMsg(errorText(e)); }
  };
  return (
    <>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <b>{s.name}</b>
        <span className="muted mono small">{s.path || item.code}</span>
      </div>
      {s.doc === "load_analysis" ? <AnalysisEditor client={client} code={code} canWrite={canWrite} onChanged={onChanged} />
      : s.generated ? <><p className="muted small">{t("eng.documents.generated")}</p><CsvGrid text={s.text} readOnly onChange={() => undefined} /></>
      : s.kind === "" ? (
        <div className="state">{t("eng.documents.drawing")} <button onClick={() => onWork(tool)}>{t("eng.documents.work")}</button></div>
      ) : (
        <>
          {s.kind === "csv" ? <CsvGrid text={text} readOnly={!canWrite} onChange={setText} />
            : <textarea className="docarea" value={text} readOnly={!canWrite} spellCheck aria-label={s.name} onChange={(e) => setText(e.target.value)} />}
          {canWrite && (
            <div className="row" style={{ gap: 8 }}>
              <button className="primary" onClick={() => save()}>{t("eng.documents.save")}</button>
              <button onClick={() => save(!s.ready)}>{s.ready ? t("eng.documents.reopen") : t("eng.documents.markReady")}</button>
              {s.ready && <span className="ok">✓ {t("eng.documents.readyToIssue")}</span>}
              {msg && <span className="muted small" role="status">{msg}</span>}
            </div>
          )}
        </>
      )}
    </>
  );
}
