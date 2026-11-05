import { useState } from "react";
import Layout from "./Layout";
import Catalogs from "./Catalogs";
import Coordination from "./Coordination";
import Documents, { DocList, PANELS, destination, useDocuments } from "./Documents";
import { FileView } from "./EngineeringFiles";
import { isEditableSld } from "./SldEditor";
import MemoDoc, { MemoKind } from "./MemoDoc";
import { BoardRow, EngFile, Key, useI18n } from "@epc/ui";

type Sub = "documents" | "layout" | "coordination" | "catalogs";
const SUBS: Sub[] = ["documents", "layout", "coordination", "catalogs"];

/** Engineering workspace of a project, in three columns like a piece of software: at the left the disciplines and the tools (files, plans, coordination, catalogs), in the middle the work area
 *  (the editor of the document chosen, a tool, or the canvas of a plan) and at the right the documents of the discipline: a click on one opens it in the middle. Engineer/admin only. */
export default function Engineering({ client, code, disciplines, onOpenTeam, sub: subParam, onSub, canWrite }: { client: string; code: string; disciplines: string[]; onOpenTeam: () => void; sub: string; onSub: (x: string) => void; canWrite: boolean }) {
  const { t } = useI18n();
  const [picked, setPicked] = useState("");
  const [pickedDoc, setPickedDoc] = useState("");
  const [file, setFile] = useState<EngFile | null>(null);          // a diagram the platform generated, open in the middle
  const [focused, setFocused] = useState(false);          // the diagram takes the whole window: the sides are put away
  const [memo, setMemo] = useState<{ board: BoardRow; kind: MemoKind } | null>(null);          // the memo (or summary) of a board, open in the middle
  const [rev, setRev] = useState(0);
  const shown = disciplines.includes("architecture") ? disciplines : ["architecture", ...disciplines];          // Architecture is always the first: its plan is the one every other discipline draws over
  const disc = shown.includes(picked) ? picked : disciplines.includes("electrical") ? "electrical" : shown[0] ?? "electrical";
  const panel = (PANELS as readonly string[]).includes(subParam) ? subParam : "";
  const sub: Sub = (SUBS as string[]).includes(subParam) ? (subParam as Sub) : "documents";
  const docs = useDocuments(client, code, disc, rev);
  const inDocs = sub === "documents" && !panel;
  const current = docs.rows.find((x) => x.id === pickedDoc) ?? (inDocs ? docs.rows[0] : undefined);
  const tool = docs.known.find((k) => k.key === current?.doc)?.tool ?? "";
  const tools: string[] = ["files", "layout", "coordination", "catalogs"];
  const isOn = (x: string) => (PANELS as readonly string[]).includes(x) ? panel === x : sub === x && !panel;
  const wide = sub === "layout";          // the canvas of the plans takes the whole middle
  return (
    <div className={"eng3" + (focused && file && isEditableSld(file) ? " focus" : "")}>
      <aside className="engside" aria-label={t("eng.discipline")}>
        <h4>{t("eng.discipline")}</h4>
        <div className="engnav" role="group" aria-label={t("eng.discipline")}>
          {shown.map((x) => <button key={x} className={disc === x ? "on" : ""} aria-pressed={disc === x} onClick={() => { setPicked(x); setPickedDoc(""); setFile(null); setMemo(null); onSub("documents"); }}>{t(("projects.disc." + x) as Key)}</button>)}
        </div>
        <h4>{t("eng.documents.tools")}</h4>
        <div className="engnav" role="group" aria-label={t("eng.documents.tools")}>
          {tools.map((x) => <button key={x} className={isOn(x) ? "on" : ""} onClick={() => { setFile(null); setMemo(null); onSub(x); }}>{t(("eng.sub." + x) as Key)}</button>)}
        </div>
      </aside>
      <main className={"engmain" + (wide ? " wide" : "")}>
        {sub === "documents" && memo && !panel && <div className="docedit"><MemoDoc key={memo.board.id + memo.kind} client={client} code={code} board={memo.board} kind={memo.kind} canWrite={canWrite} /></div>}
        {sub === "documents" && file && !memo && !panel && <div className={"docedit" + (isEditableSld(file) ? " fill" : "")}><FileView client={client} code={code} f={file} canWrite={canWrite} focused={focused} onFocus={setFocused} /></div>}
        {sub === "documents" && !(memo && !panel) && !(file && !panel) && <div className="docedit"><Documents client={client} code={code} discipline={disc} canWrite={canWrite} item={current} tool={tool} panel={panel} onPanel={(p) => onSub(p || "documents")} onOpenTeam={onOpenTeam} onChanged={() => setRev((r) => r + 1)} onOpenDoc={(key) => { const x = docs.rows.find((r) => r.doc === key); if (x) { setPickedDoc(x.id); onSub("documents"); } }} onWork={(x) => onSub(x)} /></div>}
        {sub === "layout" && <Layout client={client} code={code} canWrite={canWrite} projectDiscipline={disc} projectDisciplines={shown} />}
        {sub === "coordination" && <Coordination client={client} code={code} discipline="" canWrite={canWrite} standalone />}
        {sub === "catalogs" && <Catalogs client={client} code={code} />}
      </main>
      <aside className="engdocs" aria-label={t("eng.sub.documents")}>
        <h4>{t("eng.sub.documents")}</h4>
        <DocList docs={docs} current={file || memo ? undefined : current?.id} onPick={(x) => { setFile(null); setMemo(null); setPickedDoc(x.id); onSub(destination(x, docs.known)); }} currentFile={file?.path} onPickFile={(f) => { setMemo(null); setFile(f); onSub("documents"); }} currentMemo={memo ? memo.board.id + memo.kind : undefined} onPickMemo={(board, kind) => { setFile(null); setMemo({ board, kind }); onSub("documents"); }} />
      </aside>
    </div>
  );
}
