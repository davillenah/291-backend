import { Badge, DeliverableItem, DocumentCatalog, Key, State, useApi, useFmt, useI18n } from "@epc/ui";
import EngineeringFiles from "./EngineeringFiles";
import Memos from "./Memos";

type Panel = "" | "memos" | "files";

/** The documents of a discipline as they were registered (from a deliverable requirement): one line per document, however many sheets it has. A document is worked on with the tool it belongs to: the editable ones
 *  (memos, lists, schedules) and the files of the project open below the list; the drawings go to their own screens. */
export default function Documents({ client, code, discipline, canWrite, panel, onPanel, onWork }: { client: string; code: string; discipline: string; canWrite: boolean; panel: Panel | string; onPanel: (p: Panel) => void; onWork: (tool: string) => void }) {
  const { t, lang } = useI18n();
  const fmt = useFmt();
  const list = useApi<DeliverableItem[]>(`/app/projects/${client}/${code}/deliverables`);
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  if (!list.data || !catalog.data) return <State loading={list.loading || catalog.loading} error={list.error || catalog.error} />;
  const known = catalog.data[discipline]?.documents ?? [];
  const order = (x: DeliverableItem) => known.findIndex((k) => k.key === x.doc);
  const rows = list.data.filter((x) => x.discipline === discipline && x.doc).sort((a, b) => order(a) - order(b));
  const tone = (s: string) => (s === "delivered" ? "ok" : s === "in_review" ? "accent" : s === "in_progress" ? "warn" : undefined);
  const work = (tool: string) => (tool === "memos" || tool === "files" ? onPanel(tool) : onWork(tool));
  return (
    <>
      {rows.length === 0 ? <div className="state">{t("eng.documents.none")}</div> : (
        <div className="card scroll">
          <table>
            <thead><tr><th>{t("u.d.name")}</th><th>{t("u.d.format")}</th><th>{t("u.d.status")}</th><th>{t("u.d.due")}</th><th /></tr></thead>
            <tbody>
              {rows.map((x) => {
                const doc = known.find((k) => k.key === x.doc);
                const waiting = (x.blocked_by ?? []).length > 0;
                return (
                  <tr key={x.id}>
                    <td><b>{doc ? doc[lang] : x.name}</b><div className="muted mono small">{x.code} · {t("eng.documents.requirement")} {x.requirement}</div>
                      {waiting && <div className="small warnh">{t("u.d.waiting")}: {x.blocked_by!.map((a) => a.name).join(", ")}</div>}</td>
                    <td><Badge>.{x.format}</Badge></td>
                    <td><Badge tone={tone(x.status)}>{t(("u.ds." + x.status) as Key)}</Badge></td>
                    <td className={x.overdue ? "err" : ""}>{x.due ? fmt.date(x.due) : t("u.d.noDate")}</td>
                    <td>{doc && <button disabled={waiting} title={waiting ? `${t("u.d.waiting")}: ${x.blocked_by!.map((a) => a.name).join(", ")}` : undefined} onClick={() => work(doc.tool)}>{t("eng.documents.work")}</button>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="row" style={{ margin: "12px 0" }}>
        <button className={panel === "files" ? "on" : ""} onClick={() => onPanel(panel === "files" ? "" : "files")}>{t("eng.documents.allFiles")}</button>
        {panel && <button onClick={() => onPanel("")}>{t("eng.documents.close")}</button>}
      </div>
      {panel === "memos" && <><h3>{t("eng.sub.memos")}</h3><Memos client={client} code={code} canWrite={canWrite} onOpenFiles={() => onPanel("files")} /></>}
      {panel === "files" && <><h3>{t("eng.sub.files")}</h3><EngineeringFiles client={client} code={code} discipline={discipline} /></>}
    </>
  );
}
