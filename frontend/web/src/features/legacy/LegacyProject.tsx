import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Badge, Key, Page, State, api, errorText, useApi, useI18n } from "@epc/ui";
import { fill, fmtBytes, fmtDateTime } from "./format";

interface Folder { name: string; files: number }
interface Stage { name: string; files: number; bytes: number; loose_files: number; folders: Folder[] }
interface LogRef { path: string; bytes: number }
export interface Overview { name: string; stages: Stage[]; logs: LogRef[]; files_total: number }
interface FileRow { path: string; bytes: number; modified: string; ext: string; previewable: boolean; downloadable: boolean }
interface FileList { stage: string; folder: string; total: number; shown: number; files: FileRow[] }
interface LogText { path: string; bytes: number; truncated: boolean; text: string }

type Tab = "summary" | "logs" | "files";
const TABS: { id: Tab; key: Key }[] = [
  { id: "summary", key: "legacy.tab.summary" },
  { id: "logs", key: "legacy.tab.logs" },
  { id: "files", key: "legacy.tab.files" },
];

export default function LegacyProject() {
  const { name = "" } = useParams();
  const { t } = useI18n();
  const [tab, setTab] = useState<Tab>("summary");
  const base = `/legacy/projects/${encodeURIComponent(name)}`;
  const ov = useApi<Overview>(base);
  return (
    <Page title={name} help={t("legacy.projectHelp")}>
      <State loading={ov.loading} error={ov.error} />
      {ov.data && (
        <>
          <p className="muted">{t("legacy.readonly")} · {fill(t("legacy.files"), { n: ov.data.files_total })}</p>
          <nav className="tabs" role="tablist">
            {TABS.map((x) => (
              <button key={x.id} role="tab" aria-selected={tab === x.id} className={tab === x.id ? "on" : ""} onClick={() => setTab(x.id)}>{t(x.key)}</button>
            ))}
          </nav>
          {tab === "summary" && <Summary ov={ov.data} />}
          {tab === "logs" && <Logs base={base} logs={ov.data.logs} />}
          {tab === "files" && <Files base={base} stages={ov.data.stages} />}
        </>
      )}
    </Page>
  );
}

function Summary({ ov }: { ov: Overview }) {
  const { t } = useI18n();
  return (
    <div className="legacy-stages">
      {ov.stages.map((s) => (
        <section key={s.name} className="card">
          <h3>{s.name} <Badge>{fill(t("legacy.files"), { n: s.files })}</Badge> <small className="muted">{fmtBytes(s.bytes)}</small></h3>
          {s.folders.length === 0 && <p className="muted">{t("legacy.noFolders")}</p>}
          <ul className="legacy-folders">
            {s.folders.map((f) => <li key={f.name}><span>{f.name}</span> <span className="muted">{f.files}</span></li>)}
          </ul>
        </section>
      ))}
    </div>
  );
}

function Logs({ base, logs }: { base: string; logs: LogRef[] }) {
  const { t } = useI18n();
  const [path, setPath] = useState(logs[0]?.path ?? "");
  const [log, setLog] = useState<LogText | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!path) return;
    setErr(null);
    setLog(null);
    api<LogText>(`${base}/log?path=${encodeURIComponent(path)}`).then(setLog).catch((e) => setErr(errorText(e)));
  }, [base, path]);
  if (logs.length === 0) return <p className="muted">{t("legacy.noLogs")}</p>;
  return (
    <div>
      <div className="row chips" role="group" aria-label={t("legacy.tab.logs")}>
        {logs.map((l) => (
          <button key={l.path} className={"chip" + (path === l.path ? " on" : "")} aria-pressed={path === l.path} onClick={() => setPath(l.path)}>
            {l.path.split("/").pop()}
          </button>
        ))}
      </div>
      <State error={err} />
      {log && (
        <>
          {log.truncated && <p className="muted">{t("legacy.truncated")}</p>}
          <pre className="legacy-text">{log.text}</pre>
        </>
      )}
    </div>
  );
}

function Files({ base, stages }: { base: string; stages: Stage[] }) {
  const { t, lang } = useI18n();
  const [stage, setStage] = useState(stages[0]?.name ?? "EDITABLE");
  const [folder, setFolder] = useState("");
  const [preview, setPreview] = useState<{ path: string; text: string } | null>(null);
  const [previewErr, setPreviewErr] = useState<string | null>(null);
  const current = stages.find((s) => s.name === stage);
  const list = useApi<FileList>(`${base}/files?stage=${encodeURIComponent(stage)}${folder ? `&folder=${encodeURIComponent(folder)}` : ""}`);

  const choose = (s: string, f = "") => { setStage(s); setFolder(f); setPreview(null); setPreviewErr(null); };
  const view = (path: string) => {
    setPreviewErr(null);
    fetch(`/api${base}/file?path=${encodeURIComponent(path)}`, { credentials: "same-origin" })
      .then(async (r) => {
        if (!r.ok) throw new Error(`${r.status}`);
        return r.text();
      })
      .then((text) => setPreview({ path, text }))
      .catch((e) => setPreviewErr(errorText(e)));
  };

  return (
    <div>
      <div className="row chips" role="group" aria-label={t("legacy.tab.files")}>
        {stages.map((s) => (
          <button key={s.name} className={"chip" + (stage === s.name ? " on" : "")} aria-pressed={stage === s.name} onClick={() => choose(s.name)}>{s.name}</button>
        ))}
      </div>
      {current && current.folders.length > 0 && (
        <div className="row chips" role="group" aria-label={t("legacy.folders")}>
          <button className={"chip" + (folder === "" ? " on" : "")} aria-pressed={folder === ""} onClick={() => choose(stage, "")}>{t("legacy.all")}</button>
          {current.folders.map((f) => (
            <button key={f.name} className={"chip" + (folder === f.name ? " on" : "")} aria-pressed={folder === f.name} onClick={() => choose(stage, f.name)}>
              {f.name} · {f.files}
            </button>
          ))}
        </div>
      )}
      <State loading={list.loading} error={list.error} />
      {list.data && (
        <>
          <p className="muted">{fill(t("legacy.showing"), { shown: list.data.shown, total: list.data.total })}</p>
          <table className="legacy-table">
            <thead><tr><th>{t("legacy.col.file")}</th><th>{t("legacy.col.size")}</th><th>{t("legacy.col.modified")}</th><th><span className="sr-only">{t("legacy.col.actions")}</span></th></tr></thead>
            <tbody>
              {list.data.files.map((f) => (
                <tr key={f.path}>
                  <td title={f.path}><code>{f.path.split("/").slice(-1)[0]}</code></td>
                  <td>{fmtBytes(f.bytes)}</td>
                  <td>{fmtDateTime(f.modified, lang)}</td>
                  <td className="legacy-actions">
                    {f.previewable && <button className="btn" onClick={() => view(f.path)}>{t("legacy.view")}</button>}
                    {f.downloadable && <a className="btn" href={`/api${base}/file?download=true&path=${encodeURIComponent(f.path)}`}>{t("legacy.download")}</a>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      <State error={previewErr} />
      {preview && (
        <section className="card">
          <h3><code>{preview.path}</code> <button className="btn" onClick={() => setPreview(null)}>{t("legacy.close")}</button></h3>
          <pre className="legacy-text">{preview.text}</pre>
        </section>
      )}
    </div>
  );
}
