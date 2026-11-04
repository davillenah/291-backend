import { useState } from "react";
import Layout from "./Layout";
import SldInput from "./SldInput";
import Catalogs from "./Catalogs";
import Coordination from "./Coordination";
import Documents from "./Documents";
import { Key, useI18n } from "@epc/ui";

type Sub = "documents" | "sld" | "layout" | "coordination" | "catalogs";
const PANELS = ["memos", "files"] as const;          // the memos and the files of the project are panels of the Documents tab (the links that name them open it with the panel)

/** Engineering workspace of a project: in the order the work goes: the design criteria, the technical information (single-line data), the memos, the drawings (every discipline over the plan), the coordination between disciplines, the catalogs of the project and, at the end, the files. Engineer/admin only. */
export default function Engineering({ client, code, disciplines, onOpenTeam, sub: subParam, onSub, canWrite }: { client: string; code: string; disciplines: string[]; onOpenTeam: () => void; sub: string; onSub: (x: string) => void; canWrite: boolean }) {
  const { t } = useI18n();
  const [picked, setPicked] = useState("");
  const shown = disciplines.includes("architecture") ? disciplines : ["architecture", ...disciplines];          // Architecture is always the first: its plan is the one every other discipline draws over
  const disc = shown.includes(picked) ? picked : disciplines.includes("electrical") ? "electrical" : shown[0] ?? "electrical";
  const SUBS = ["documents", ...(disc === "electrical" ? ["sld"] : []), "layout", "coordination", "catalogs"] as Sub[];          // the tools of calculation are the electrical ones; the rest is of the whole project
  const sub = (SUBS as readonly string[]).includes(subParam) ? (subParam as Sub) : "documents";
  const panel = (PANELS as readonly string[]).includes(subParam) ? subParam : "";
  const setSub = (x: Sub) => onSub(x);
  return (
    <>
      {shown.length > 1 && (
        <div className="filters" role="group" aria-label={t("eng.discipline")}>
          {shown.map((x) => <button key={x} className={"chipbtn" + (disc === x ? " on" : "")} onClick={() => setPicked(x)}>{t(("projects.disc." + x) as Key)}</button>)}
        </div>
      )}
      <div className="subtabs" role="tablist">
        {SUBS.map((x) => (
          <button key={x} role="tab" aria-selected={sub === x} className={sub === x ? "on" : ""} onClick={() => setSub(x)}>{t(("eng.sub." + x) as Key)}</button>
        ))}
      </div>
      {sub === "documents" && <Documents client={client} code={code} discipline={disc} canWrite={canWrite} panel={panel} onPanel={(p) => onSub(p || "documents")} onWork={(tool) => setSub((SUBS as readonly string[]).includes(tool) ? (tool as Sub) : "documents")} />}
      {sub === "layout" && <Layout client={client} code={code} canWrite={canWrite} projectDiscipline={disc} projectDisciplines={shown} />}
      {sub === "sld" && <SldInput client={client} code={code} onOpenFiles={() => onSub("files")} onOpenParties={onOpenTeam} onOpenMemos={() => onSub("memos")} />}
      {sub === "coordination" && <Coordination client={client} code={code} discipline="" canWrite={canWrite} standalone />}
      {sub === "catalogs" && <Catalogs client={client} code={code} />}
    </>
  );
}
