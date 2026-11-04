import { Badge, DeliverableItem, DocumentCatalog, Key, State, useApi, useFmt, useI18n } from "@epc/ui";

/** The documents of a discipline as they were registered (from a deliverable requirement): one line per document, however many sheets it has; the sheets are worked on with the tool of the document. */
export default function Documents({ client, code, discipline, onWork }: { client: string; code: string; discipline: string; onWork: (tool: string) => void }) {
  const { t, lang } = useI18n();
  const fmt = useFmt();
  const list = useApi<DeliverableItem[]>(`/app/projects/${client}/${code}/deliverables`);
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  if (!list.data || !catalog.data) return <State loading={list.loading || catalog.loading} error={list.error || catalog.error} />;
  const known = catalog.data[discipline]?.documents ?? [];
  const mine = list.data.filter((x) => x.discipline === discipline && x.doc);
  const order = (x: DeliverableItem) => known.findIndex((k) => k.key === x.doc);
  const rows = [...mine].sort((a, b) => order(a) - order(b));
  if (rows.length === 0) return <div className="state">{t("eng.documents.none")}</div>;
  const tone = (s: string) => (s === "delivered" ? "ok" : s === "in_review" ? "accent" : s === "in_progress" ? "warn" : undefined);
  return (
    <div className="card scroll">
      <table>
        <thead><tr><th>{t("u.d.name")}</th><th>{t("u.d.format")}</th><th>{t("u.d.status")}</th><th>{t("u.d.due")}</th><th /></tr></thead>
        <tbody>
          {rows.map((x) => {
            const doc = known.find((k) => k.key === x.doc);
            return (
              <tr key={x.id}>
                <td><b>{doc ? doc[lang] : x.name}</b><div className="muted mono small">{x.code} · {t("eng.documents.requirement")} {x.requirement}</div>
                  {(x.blocked_by ?? []).length > 0 && <div className="small warnh">{t("u.d.waiting")}: {x.blocked_by!.map((a) => a.name).join(", ")}</div>}</td>
                <td><Badge>.{x.format}</Badge></td>
                <td><Badge tone={tone(x.status)}>{t(("u.ds." + x.status) as Key)}</Badge></td>
                <td className={x.overdue ? "err" : ""}>{x.due ? fmt.date(x.due) : t("u.d.noDate")}</td>
                <td>{doc && <button disabled={(x.blocked_by ?? []).length > 0} title={(x.blocked_by ?? []).length > 0 ? `${t("u.d.waiting")}: ${x.blocked_by!.map((a) => a.name).join(", ")}` : undefined} onClick={() => onWork(doc.tool)}>{t("eng.documents.work")}</button>}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
