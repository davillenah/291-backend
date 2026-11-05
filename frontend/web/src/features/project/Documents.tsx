import { useEffect, useState } from "react";
import { DeliverableItem, DocumentCatalog, CatalogDoc, JSON_HEADERS, Key, State, api, errorText, useApi, useI18n } from "@epc/ui";
import AnalysisEditor from "./AnalysisEditor";
import CsvGrid from "./CsvGrid";
import EngineeringFiles from "./EngineeringFiles";
import Memos from "./Memos";
import SldInput from "./SldInput";

export type Panel = "" | "sld" | "memos" | "files";
export const PANELS = ["sld", "memos", "files"] as const;
interface Source { id: string; name: string; doc?: string; kind: "" | "markdown" | "csv"; text: string; ready: boolean; generated?: boolean; path: string }

const READY = ["in_review", "delivered"];

/** The documents of a discipline as they were registered (from a deliverable requirement): the ones that can be worked on now (the ones that wait for another are not shown), in the order of the catalog. */
export function useDocuments(client: string, code: string, discipline: string, rev: number) {
  const list = useApi<DeliverableItem[]>(`/app/projects/${client}/${code}/deliverables?r=${rev}`);
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  const known: CatalogDoc[] = catalog.data?.[discipline]?.documents ?? [];
  const order = (x: DeliverableItem) => known.findIndex((k) => k.key === x.doc);
  const all = (list.data ?? []).filter((x) => x.discipline === discipline && x.doc);
  const rows = all.filter((x) => (x.blocked_by ?? []).length === 0).sort((a, b) => order(a) - order(b));
  return { known, all, rows, loaded: !!list.data && !!catalog.data, loading: list.loading || catalog.loading, error: list.error || catalog.error };
}

/** Where a document of the list is worked on: a plan opens its canvas, the single-line diagrams their technical information, a memo its generators, the rest the editor. */
export function destination(item: DeliverableItem, known: CatalogDoc[]): "layout" | "sld" | "memos" | "documents" {
  const tool = known.find((k) => k.key === item.doc)?.tool;
  if (tool === "memos") return "memos";                                           // a memo is generated: its generators open in the middle
  return item.format === "dxf" && (tool === "layout" || tool === "sld") ? tool : "documents";
}

/** The list of the documents (the right side of the engineering): the ready ones are checked. */
export function DocList({ docs, current, onPick }: { docs: ReturnType<typeof useDocuments>; current?: string; onPick: (x: DeliverableItem) => void }) {
  const { t, lang } = useI18n();
  if (!docs.loaded) return <State loading={docs.loading} error={docs.error} />;
  if (docs.all.length === 0) return <div className="state">{t("eng.documents.none")}</div>;
  return (
    <nav className="doclist" aria-label={t("eng.sub.documents")}>
      {docs.rows.map((x) => (
        <button key={x.id} className={"docitem" + (current === x.id ? " on" : "") + (READY.includes(x.status) ? " ready" : "")} title={x.code} onClick={() => onPick(x)}>
          <span className="tick" aria-hidden>{READY.includes(x.status) ? "✓" : ""}</span>
          <span>{docs.known.find((k) => k.key === x.doc)?.[lang] ?? x.name}</span>
        </button>
      ))}
    </nav>
  );
}

/** The work area of the engineering for a document or a tool: the editor of the document chosen (plain text a git can follow: Markdown or CSV, rendered when it is issued) or, in its place, the technical information, the memos or the files of the project. */
export default function Documents({ client, code, discipline, canWrite, item, tool, panel, onPanel, onWork, onChanged, onOpenTeam = () => undefined }: { client: string; code: string; discipline: string; canWrite: boolean; item?: DeliverableItem; tool: string; panel: Panel | string; onPanel: (p: Panel) => void; onWork: (tool: string) => void; onChanged: () => void; onOpenTeam?: () => void }) {
  const { t } = useI18n();
  if (panel) return <PanelView panel={panel} client={client} code={code} discipline={discipline} canWrite={canWrite} onPanel={onPanel} onOpenTeam={onOpenTeam} />;
  return item ? <Editor key={item.id} client={client} code={code} item={item} tool={tool} canWrite={canWrite} onWork={onWork} onPanel={onPanel} onOpenTeam={onOpenTeam} onChanged={onChanged} /> : <div className="state">{t("eng.documents.pick")}</div>;
}

/** What the tools of the left side open in the work area, in place of the editor. */
function PanelView({ panel, client, code, discipline, canWrite, onPanel, onOpenTeam }: { panel: string; client: string; code: string; discipline: string; canWrite: boolean; onPanel: (p: Panel) => void; onOpenTeam: () => void }) {
  const { t } = useI18n();
  return (
    <>
      <h3 style={{ margin: 0 }}>{t(("eng.sub." + panel) as Key)}</h3>
      {panel === "sld" && <SldInput client={client} code={code} onOpenFiles={() => onPanel("files")} onOpenParties={onOpenTeam} onOpenMemos={() => onPanel("memos")} />}
      {panel === "memos" && <Memos client={client} code={code} canWrite={canWrite} onOpenFiles={() => onPanel("files")} />}
      {panel === "files" && <EngineeringFiles client={client} code={code} discipline={discipline} />}
    </>
  );
}

/** The editor of one document: its text (what git follows), saved by hand, and the mark that it is ready to issue. A drawing is made with its own tool. */
function Editor({ client, code, item, tool, canWrite, onWork, onPanel, onOpenTeam, onChanged }: { client: string; code: string; item: DeliverableItem; tool: string; canWrite: boolean; onWork: (tool: string) => void; onPanel: (p: Panel) => void; onOpenTeam: () => void; onChanged: () => void }) {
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
      : s.doc === "circuit_list" ? <><p className="muted small">{t("eng.documents.generated")}</p><SldInput part="circuits" client={client} code={code} onOpenFiles={() => onPanel("files")} onOpenParties={onOpenTeam} onOpenMemos={() => onPanel("memos")} /></>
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
