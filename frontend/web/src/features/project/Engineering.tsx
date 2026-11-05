import { useState } from "react";
import { createPortal } from "react-dom";
import Layout from "./Layout";
import Catalogs from "./Catalogs";
import Coordination from "./Coordination";
import Documents from "./Documents";
import { Key, useI18n } from "@epc/ui";

type Sub = "documents" | "layout" | "coordination" | "catalogs";
const PANELS = ["sld", "memos", "files"] as const;          // the technical information, the memos and the files of the project are tools of the Documents section: they open in its work area (the links that name them open it with the tool)

/** Engineering workspace of a project: one section for the documents and the technical information (a list, a work area and a bar of tools), the drawings (every discipline over the plan), the coordination between disciplines and the catalogs of the project. Engineer/admin only.
 *  The disciplines and the sections go in `slot` (the bar of the project, at the same level as its tabs) when the page gives one. */
export default function Engineering({ client, code, disciplines, onOpenTeam, sub: subParam, onSub, canWrite, slot }: { client: string; code: string; disciplines: string[]; onOpenTeam: () => void; sub: string; onSub: (x: string) => void; canWrite: boolean; slot?: HTMLElement | null }) {
  const { t } = useI18n();
  const [picked, setPicked] = useState("");
  const shown = disciplines.includes("architecture") ? disciplines : ["architecture", ...disciplines];          // Architecture is always the first: its plan is the one every other discipline draws over
  const disc = shown.includes(picked) ? picked : disciplines.includes("electrical") ? "electrical" : shown[0] ?? "electrical";
  const SUBS = ["documents", "layout", "coordination", "catalogs"] as Sub[];
  const sub = (SUBS as readonly string[]).includes(subParam) ? (subParam as Sub) : "documents";
  const panel = (PANELS as readonly string[]).includes(subParam) ? subParam : "";
  const bar = (
    <>
      {shown.length > 1 && (
        <div className="filters" role="group" aria-label={t("eng.discipline")}>
          {shown.map((x) => <button key={x} className={"chipbtn" + (disc === x ? " on" : "")} onClick={() => setPicked(x)}>{t(("projects.disc." + x) as Key)}</button>)}
        </div>
      )}
      <div className="subtabs" role="tablist">
        {SUBS.map((x) => (
          <button key={x} role="tab" aria-selected={sub === x} className={sub === x ? "on" : ""} onClick={() => onSub(x)}>{t(("eng.sub." + x) as Key)}</button>
        ))}
      </div>
    </>
  );
  return (
    <>
      {slot ? createPortal(bar, slot) : <div className="pbar-sub">{bar}</div>}
      {sub === "documents" && <Documents client={client} code={code} discipline={disc} canWrite={canWrite} panel={panel} onPanel={(p) => onSub(p || "documents")} onOpenTeam={onOpenTeam} onWork={(tool) => (PANELS as readonly string[]).includes(tool) ? onSub(tool) : onSub((SUBS as readonly string[]).includes(tool) ? tool : "documents")} />}
      {sub === "layout" && <Layout client={client} code={code} canWrite={canWrite} projectDiscipline={disc} projectDisciplines={shown} />}
      {sub === "coordination" && <Coordination client={client} code={code} discipline="" canWrite={canWrite} standalone />}
      {sub === "catalogs" && <Catalogs client={client} code={code} />}
    </>
  );
}
