import { useEffect, useState } from "react";
import { Badge, BoardRow, CatalogSystem, DeliverableItem, DocumentCatalog, CatalogDoc, EngFile, EngOverview, JSON_HEADERS, Key, Markdown, State, api, docName, errorText, useApi, useI18n } from "@epc/ui";
import AnalysisEditor from "./AnalysisEditor";
import CsvGrid from "./CsvGrid";
import EngineeringFiles from "./EngineeringFiles";
import Memos, { MemoGroup } from "./Memos";
import SldInput from "./SldInput";

export type Panel = "" | "diagram" | "memos" | "files";
export const PANELS = ["diagram", "memos", "files"] as const;          // what a document or a tool opens in the middle in place of the editor
interface Source { id: string; name: string; doc?: string; kind: "" | "markdown" | "csv"; text: string; ready: boolean; generated?: boolean; path: string }

const READY = ["in_review", "delivered"];

/** What the documents of every discipline are made from: the deliverables of the project, the catalog of documents, the boards (for the memos of the electrical work) and the diagrams the platform generated. */
function useSource(client: string, code: string, rev: number, withBoards: boolean) {
  const list = useApi<DeliverableItem[]>(`/app/projects/${client}/${code}/deliverables?r=${rev}`);
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  const boardList = useApi<BoardRow[]>(withBoards ? `/projects/${client}/${code}/sld/boards?r=${rev}` : null);
  const overview = useApi<EngOverview>(`/projects/${client}/${code}/engineering?r=${rev}`);
  return { list, catalog, boardList, overview };
}

/** The documents of one discipline as they were registered (from a deliverable requirement): the ones that can be worked on now (the ones that wait for another are not shown), in the order of the catalog. */
function documentsOf(src: ReturnType<typeof useSource>, discipline: string) {
  const { list, catalog, boardList, overview } = src;
  const diagrams: EngFile[] = (overview.data?.diagrams ?? []).filter((f) => f.discipline === discipline);          // the diagrams the platform generated, one per board
  const known: CatalogDoc[] = catalog.data?.[discipline]?.documents ?? [];
  const systems: CatalogSystem[] = catalog.data?.[discipline]?.systems ?? [];
  const order = (x: DeliverableItem) => known.findIndex((k) => k.key === x.doc);
  const boards: BoardRow[] = discipline === "electrical" && Array.isArray(boardList.data) ? boardList.data : [];
  const all = (list.data ?? []).filter((x) => x.discipline === discipline && x.doc);
  const rows = all.filter((x) => (x.blocked_by ?? []).length === 0 && !(x.doc === "calc_memo" && boards.length > 0)).sort((a, b) => order(a) - order(b));          // the memo of the calculation is one per board: the boards list them
  return { known, systems, all, rows, diagrams, boards, loaded: !!list.data && !!catalog.data, loading: list.loading || catalog.loading, error: list.error || catalog.error };
}

export type Documented = ReturnType<typeof documentsOf>;

/** The documents of a discipline. */
export function useDocuments(client: string, code: string, discipline: string, rev: number) {
  return documentsOf(useSource(client, code, rev, discipline === "electrical"), discipline);
}

/** The documents of every discipline of the project with one read of the data: a function that gives the ones of a discipline. */
export function useAllDocuments(client: string, code: string, rev: number, withBoards: boolean) {
  const src = useSource(client, code, rev, withBoards);
  return (discipline: string) => documentsOf(src, discipline);
}

/** Where a document of the list is worked on: a plan opens its canvas, the single-line diagrams their technical information, a memo its generators, the rest the editor. */
export function destination(item: DeliverableItem, known: CatalogDoc[]): "layout" | "diagram" | "memos" | "documents" {
  const tool = known.find((k) => k.key === item.doc)?.tool;
  if (tool === "memos") return "memos";                                           // a memo is generated: it is shown in the middle with its own group
  if (item.format === "dxf" && tool === "sld") return "diagram";                  // the single-line and multi-line diagrams: title block and buttons that draw them
  return item.format === "dxf" && tool === "layout" ? "layout" : "documents";
}

const MEMO_GROUP: Record<string, MemoGroup> = { lighting_calc: "lighting", receptacles_calc: "receptacles" };
/** The group of memos a document shows: the lighting and the socket outlets have their own, the others are the calculation of the boards. */
export const memoGroup = (doc?: string): MemoGroup => MEMO_GROUP[doc ?? ""] ?? "boards";

const GROUPS = ["analysis", "calculation", "drawings", "specification", "report"] as const;          // the order the work goes

/** A part of the list that opens and closes (a discipline, a system of it). */
export function Collapse({ title, open, onToggle, level = 1, on = false, count, children }: { title: string; open: boolean; onToggle: () => void; level?: number; on?: boolean; count?: number; children?: React.ReactNode }) {
  return (
    <div className={`collapse l${level}`}>
      <button className={"collapse-head" + (on ? " on" : "")} aria-expanded={open} onClick={onToggle}>
        <span className="chev" aria-hidden>{open ? "▾" : "▸"}</span>
        <span>{title}</span>
        {count !== undefined && <span className="muted small collapse-count">{count}</span>}
      </button>
      {open && <div className="collapse-body">{children}</div>}
    </div>
  );
}

interface ListProps { docs: Documented; current?: string; onPick: (x: DeliverableItem) => void; currentFile?: string; onPickFile?: (f: EngFile) => void; currentMemo?: string; onPickMemo?: (b: BoardRow, kind: "MC" | "SP") => void }

/** The documents of a discipline (the right side of the engineering): when it has several systems (the lighting, the motor power...) a block for each and, inside, by group: analysis, calculation, drawings and diagrams (the plans and the diagrams the platform generated),
 *  specifications and reports. The ready ones are checked. */
export function DocList({ docs, current, onPick, currentFile, onPickFile, currentMemo, onPickMemo }: ListProps) {
  const { t, lang } = useI18n();
  const [closed, setClosed] = useState<Set<string>>(new Set());          // the systems the person closed
  if (!docs.loaded) return <State loading={docs.loading} error={docs.error} />;
  if (docs.all.length === 0 && docs.diagrams.length === 0) return <div className="state">{t("eng.documents.none")}</div>;
  const systemOf = (x: DeliverableItem) => docs.known.find((k) => k.key === x.doc)?.system ?? "general";
  const groupOf = (x: DeliverableItem) => docs.known.find((k) => k.key === x.doc)?.group ?? "other";
  const generated = docs.diagrams.length > 0 || docs.boards.length > 0;          // the diagrams and the memos of the boards belong to the general part of the electrical work
  const systems = docs.systems.map((s) => s.key).filter((k) => docs.rows.some((x) => systemOf(x) === k) || (k === "general" && generated));
  const nested = systems.length > 1;
  const groups = (system?: string) => {
    const mine = docs.rows.filter((x) => !system || systemOf(x) === system);
    const own = !system || system === "general";                                  // what the platform generated is shown with the general system
    const keys = [...GROUPS, "other"].filter((g) => mine.some((x) => groupOf(x) === g) || (own && g === "drawings" && docs.diagrams.length > 0) || (own && g === "calculation" && docs.boards.length > 0));
    return keys.map((g) => (
      <div key={g} className="docgroup" role="group" aria-label={t(("eng.group." + g) as Key)}>
        <h5>{t(("eng.group." + g) as Key)}</h5>
        {mine.filter((x) => groupOf(x) === g).map((x) => (
          <button key={x.id} className={"docitem" + (current === x.id ? " on" : "") + (READY.includes(x.status) ? " ready" : "")} title={x.code} onClick={() => onPick(x)}>
            <span className="tick" aria-hidden>{READY.includes(x.status) ? "✓" : ""}</span>
            <span>{docs.known.find((k) => k.key === x.doc)?.[lang] ?? x.name}</span>
          </button>
        ))}
        {own && g === "calculation" && docs.boards.flatMap((b) => (["MC", "SP"] as const).map((kind) => (
          <button key={b.id + kind} className={"docitem" + (currentMemo === b.id + kind ? " on" : "")} title={b.name} onClick={() => onPickMemo?.(b, kind)}>
            <span className="tick" aria-hidden />
            <span>{t(kind === "MC" ? "eng.memo.calc" : "eng.memo.summary")} {b.name}</span>
          </button>
        )))}
        {own && g === "drawings" && docs.diagrams.map((f) => (
          <button key={f.path} className={"docitem" + (currentFile === f.path ? " on" : "")} title={f.path} onClick={() => onPickFile?.(f)}>
            <span className="tick" aria-hidden />
            <span>{docName(f, t)}</span>
            <Badge>{t(("eng.k." + f.kind) as Key)}</Badge>
          </button>
        ))}
      </div>
    ));
  };
  return (
    <nav className="doclist" aria-label={t("eng.sub.documents")}>
      {nested ? systems.map((k) => {
        const s = docs.systems.find((x) => x.key === k)!;
        const open = !closed.has(k);
        return <Collapse key={k} level={2} title={s[lang === "en" ? "en" : "es"]} open={open} onToggle={() => setClosed((c) => { const n = new Set(c); if (open) n.add(k); else n.delete(k); return n; })}>{groups(k)}</Collapse>;
      }) : groups()}
    </nav>
  );
}

/** All the disciplines of the project at the right of the engineering, each one a part that opens (the architecture, the electrical work, the HVAC...) with its documents inside, by system and by group. A click on a document opens it in the middle. */
export function DocTree({ client, code, disciplines, rev, active, onOpen, current, currentFile, currentMemo, onPick, onPickFile, onPickMemo }: { client: string; code: string; disciplines: string[]; rev: number; active: string; onOpen: (d: string) => void; current?: string; currentFile?: string; currentMemo?: string; onPick: (d: string, x: DeliverableItem, known: CatalogDoc[]) => void; onPickFile: (d: string, f: EngFile) => void; onPickMemo: (d: string, b: BoardRow, kind: "MC" | "SP") => void }) {
  const { t } = useI18n();
  const docsOf = useAllDocuments(client, code, rev, disciplines.includes("electrical"));
  const [open, setOpen] = useState<Set<string>>(new Set([active]));
  const toggle = (d: string) => { setOpen((o) => { const n = new Set(o); if (n.has(d)) n.delete(d); else { n.add(d); onOpen(d); } return n; }); };
  return (
    <div className="doctree">
      {disciplines.map((d) => {
        const docs = docsOf(d);
        const isOpen = open.has(d);
        return (
          <Collapse key={d} title={t(("projects.disc." + d) as Key)} open={isOpen} on={active === d} count={docs.loaded ? docs.rows.length + docs.diagrams.length + docs.boards.length * 2 : undefined} onToggle={() => toggle(d)}>
            <DocList docs={docs} current={current} currentFile={currentFile} currentMemo={currentMemo} onPick={(x) => onPick(d, x, docs.known)} onPickFile={(f) => onPickFile(d, f)} onPickMemo={(b, kind) => onPickMemo(d, b, kind)} />
          </Collapse>
        );
      })}
    </div>
  );
}

/** The work area of the engineering for a document or a tool: the editor of the document chosen (plain text a git can follow: Markdown or CSV, rendered when it is issued) or, in its place, the technical information, the memos or the files of the project. */
export default function Documents({ client, code, discipline, canWrite, item, tool, panel, onPanel, onWork, onChanged, onOpenTeam = () => undefined, onOpenDoc = () => undefined }: { client: string; code: string; discipline: string; canWrite: boolean; item?: DeliverableItem; tool: string; panel: Panel | string; onPanel: (p: Panel) => void; onWork: (tool: string) => void; onChanged: () => void; onOpenTeam?: () => void; onOpenDoc?: (key: string) => void }) {
  const { t } = useI18n();
  if (panel) return <PanelView panel={panel} item={item} client={client} code={code} discipline={discipline} canWrite={canWrite} onPanel={onPanel} onOpenTeam={onOpenTeam} />;
  return item ? <Editor key={item.id} client={client} code={code} item={item} tool={tool} canWrite={canWrite} onWork={onWork} onPanel={onPanel} onOpenTeam={onOpenTeam} onOpenDoc={onOpenDoc} onChanged={onChanged} /> : <div className="state">{t("eng.documents.pick")}</div>;
}

/** What a document or a tool of the left side opens in the middle, in place of the editor: the diagrams of a board, the memos of the group of the document, or the files of the project. */
function PanelView({ panel, item, client, code, discipline, canWrite, onPanel, onOpenTeam }: { panel: string; item?: DeliverableItem; client: string; code: string; discipline: string; canWrite: boolean; onPanel: (p: Panel) => void; onOpenTeam: () => void }) {
  const { t, lang } = useI18n();
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  const spec = catalog.data?.[discipline]?.documents.find((k) => k.key === item?.doc);
  const title = panel === "files" ? t("eng.sub.files") : (spec?.[lang] ?? item?.name ?? t(("eng.sub." + panel) as Key));
  return (
    <>
      <h3 style={{ margin: 0 }}>{title}</h3>
      {panel === "diagram" && <SldInput part="diagram" client={client} code={code} onOpenFiles={() => onPanel("files")} onOpenParties={onOpenTeam} onOpenMemos={() => onPanel("memos")} onOpenDoc={() => undefined} />}
      {panel === "memos" && <Memos only={memoGroup(item?.doc)} client={client} code={code} canWrite={canWrite} onOpenFiles={() => onPanel("files")} />}
      {panel === "files" && <EngineeringFiles client={client} code={code} discipline={discipline} />}
    </>
  );
}

/** The editor of one document: its text (what git follows), saved by hand, and the mark that it is ready to issue. A drawing is made with its own tool. */
function Editor({ client, code, item, tool, canWrite, onWork, onPanel, onOpenTeam, onOpenDoc, onChanged }: { client: string; code: string; item: DeliverableItem; tool: string; canWrite: boolean; onWork: (tool: string) => void; onPanel: (p: Panel) => void; onOpenTeam: () => void; onOpenDoc: (key: string) => void; onChanged: () => void }) {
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
      : s.doc === "circuit_list" || s.doc === "board_list" ? <><p className="muted small">{t("eng.documents.generated")}</p><SldInput part={s.doc === "board_list" ? "boards" : "circuits"} client={client} code={code} onOpenFiles={() => onPanel("files")} onOpenParties={onOpenTeam} onOpenMemos={() => onPanel("memos")} onOpenDoc={onOpenDoc} /></>
      : s.generated && s.kind === "markdown" ? <><p className="muted small">{t("eng.documents.generated")}</p><Markdown text={s.text} /></>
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
