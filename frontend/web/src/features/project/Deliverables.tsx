import { Fragment, useState } from "react";
import { Badge, DeliverableItem, DocumentCatalog, Key, PackagesView, State, api, useApi, useFmt, useI18n } from "@epc/ui";

export default function Deliverables({ base }: { base: string }) {
  const { t, lang } = useI18n();
  const fmt = useFmt();
  const { data, loading, error } = useApi<DeliverableItem[]>(base + "/deliverables");
  const pkgs = useApi<PackagesView>(base + "/deliverables/packages");
  const catalog = useApi<DocumentCatalog>("/app/document-catalog");
  const revLabel = (r: string) => r.replace(/Rev(\d+)/, "Rev $1");
  const [status, setStatus] = useState("");
  const systemOf = (x: DeliverableItem) => (x.system && x.system !== "general" ? x.system : "");          // the rest of the documents are the general ones
  const systemIndex = (x: DeliverableItem) => (catalog.data?.[x.discipline]?.systems ?? []).findIndex((s) => s.key === systemOf(x));
  const rows = (data ?? []).filter((x) => !status || x.status === status).sort((a, b) => a.order - b.order || a.discipline.localeCompare(b.discipline) || systemIndex(a) - systemIndex(b) || a.subject.localeCompare(b.subject) || a.revision.localeCompare(b.revision));          // by discipline, system and the sequence of engineering
  const systemName = (x: DeliverableItem) => catalog.data?.[x.discipline]?.systems.find((s) => s.key === systemOf(x))?.[lang] ?? t("u.d.general");
  const docName = (x: DeliverableItem) => (x.doc || x.doc_type === "other" ? x.name : `${t(("u.d.type." + x.doc_type) as Key)} · ${x.subject}`);          // the document, not the file
  const tone = (s: string) => (s === "delivered" ? "ok" : s === "in_review" ? "accent" : s === "in_progress" ? "warn" : undefined);
  return (
    <>
      <State loading={loading} error={error} empty={!!data && data.length === 0} />
      {data && data.length > 0 && (
        <>
          <div className="filters">
            {["", "delivered", "in_review", "in_progress", "planned"].map((s) => (
              <button key={s} className={"chipbtn" + (status === s ? " on" : "")} onClick={() => setStatus(s)}>
                {s ? t(("u.ds." + s) as Key) : t("u.f.all")} <span className="muted">{s ? data.filter((x) => x.status === s).length : data.length}</span>
              </button>
            ))}
          </div>
          {pkgs.data && pkgs.data.count > 0 && (
            <div className="card" style={{ marginBottom: 12 }}>
              <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                <div>
                  <b>{t("u.d.package")} {revLabel(pkgs.data.rev)}</b> <span className="muted">· {pkgs.data.count} {t("u.d.packageFiles")}</span>
                  <div className="muted small">{t("u.d.packageHelp")}</div>
                </div>
                <a className="btn primary" href={`/api${base}/deliverables/package`}>{t("u.d.package")} (.zip)</a>
              </div>
              {pkgs.data.groups.length > 1 && (
                <div className="row" style={{ marginTop: 8, flexWrap: "wrap" }}>
                  <span className="muted small">{t("u.d.packageOne")}:</span>
                  {pkgs.data.groups.map((g) => (
                    <a key={g.id} className="btn" href={`/api${base}/deliverables/package?group=${encodeURIComponent(g.id)}`}>{g.emission} · {g.transmittal} · {revLabel(g.rev)} ({g.count})</a>
                  ))}
                </div>
              )}
            </div>
          )}
          <div className="card scroll">
            <table>
              <thead><tr><th>{t("u.d.name")}</th><th>{t("u.d.format")}</th><th>{t("u.d.rev")}</th><th>{t("u.d.status")}</th><th>{t("u.d.due")}</th><th /></tr></thead>
              <tbody>
                {rows.map((x, i) => (
                  <Fragment key={x.id}>
                  {(i === 0 || rows[i - 1].discipline !== x.discipline) && <tr><th colSpan={6} style={{ textAlign: "left" }}>{t(("projects.disc." + x.discipline) as Key)}</th></tr>}
                  {(i === 0 || rows[i - 1].discipline !== x.discipline || systemOf(rows[i - 1]) !== systemOf(x)) && <tr><td colSpan={6} className="muted small"><b>{systemName(x)}</b></td></tr>}
                  <tr>
                    <td><b>{docName(x)}</b><div className="muted mono small">{x.code}{x.requirement ? ` · ${x.requirement}` : ""}{x.rfc ? ` · ${x.rfc}` : ""}</div>
                      {(x.blocked_by ?? []).length > 0 && <div className="small warnh">{t("u.d.waiting")}: {x.blocked_by!.map((a) => a.name).join(", ")}</div>}</td>
                    <td><Badge>.{x.format}</Badge></td>
                    <td>{x.revision}</td>
                    <td><Badge tone={tone(x.status)}>{t(("u.ds." + x.status) as Key)}</Badge></td>
                    <td className={x.overdue ? "err" : ""}>{x.status === "delivered" ? `${t("u.d.deliveredOn")} ${fmt.date(x.delivered_on)}` : x.due ? `${t("u.d.dueOn")} ${fmt.date(x.due)}` : t("u.d.noDate")}</td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      {x.downloadable && x.formats.length > 1 ? (
                        <span className="row" style={{ gap: 6 }}>
                          <span className="muted small">{t("u.d.downloadAs")}</span>
                          {x.formats.map((f) => <a key={f} className="btn" href={`/api${base}/deliverables/${x.id}/download?format=${f}`}>.{f}</a>)}
                        </span>
                      ) : x.downloadable ? <a className="btn" href={`/api${base}/deliverables/${x.id}/download`}>{t("u.d.download")}</a> : <span className="muted">{x.status === "delivered" ? t("u.d.na") : ""}</span>}
                    </td>
                  </tr>
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {data && data.length === 0 && <div className="state">{t("u.d.none")}</div>}
    </>
  );
}

/* ---------------- inputs ---------------- */
