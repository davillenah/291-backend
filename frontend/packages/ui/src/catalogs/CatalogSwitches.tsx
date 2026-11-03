import { useState } from "react";
import { CatalogState } from "./CatalogState";
import { api, errorText, JSON_HEADERS, useApi } from "../api";
import { Badge, State } from "../components";
import { useI18n } from "../i18n";

export type CatalogKind = "layers" | "solutions" | "luminaires" | "receptacles";

/** One item of a catalog as a project sees it: what it is called and whether it is on for the project. */
export interface SwitchRow { id: string; label: string; sub: string; on: boolean }

type Name = string | { es?: string; en?: string } | undefined;
const nameOf = (n: Name, lang: string, fallback: string): string => (typeof n === "string" ? n : n?.[lang as "es" | "en"] ?? n?.es ?? n?.en ?? fallback);

/** The rows of a catalog's view, by kind. The organization sets the catalog; a project only turns its items on or off, so what is listed is what the organization offers. */
export function rowsOf(kind: CatalogKind, view: any, lang: string): SwitchRow[] {
  if (kind === "layers") {
    return Object.entries<any>(view.layers ?? {}).map(([role, a]) => ({ id: role, label: a.name || role.split(".").pop() || role, sub: role.split(".")[0], on: a.on !== false }));
  }
  if (kind === "solutions") {
    const part = (key: "solutions" | "add_ons") => Object.entries<any>(view[key] ?? {}).map(([id, s]) => ({ id: `${key}:${id}`, label: nameOf(s.name, lang, id), sub: key === "solutions" ? "solution" : "add-on", on: s.enabled !== false }));
    return [...part("solutions"), ...part("add_ons")];
  }
  const offered = view.default ?? {};                                  // luminaires and outlets: what the organization offers is `default`; what is in `luminaires`/`receptacles` is what is on
  const active = view[kind] ?? {};
  return Object.entries<any>(offered).map(([id, x]) => ({ id, label: nameOf(x.name, lang, id), sub: x.kind ?? "", on: id in active }));
}

/** The request that turns an item on or off, as each catalog takes it: (method, body). */
export function switchRequest(kind: CatalogKind, view: any, id: string, on: boolean): { body: unknown } {
  if (kind === "layers") return { body: { layers: { [id]: { on } } } };
  if (kind === "solutions") {
    const [part, key] = id.split(":") as ["solutions" | "add_ons", string];
    return { body: { [part]: { ...view[part], [key]: { ...view[part][key], enabled: on } } } };           // a part is sent whole: the document is replaced by part
  }
  return { body: { [kind]: { [id]: on ? view.default[id] : { disabled: true } } } };               // on: the entry as the organization has it; off: the project's switch
}

/** What a project can do with a catalog of the organization: see it and turn each item on or off. It cannot rename, add or change them: the organization sets them once, so every document is the same. */
export function CatalogSwitches({ kind, path }: { kind: CatalogKind; path: string }) {
  const { t, lang } = useI18n();
  const [rev, setRev] = useState(0);
  const view = useApi<any>(`${path}?rev=${rev}`);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  if (!view.data) return <CatalogState view={view} />;
  const rows = rowsOf(kind, view.data, lang);
  const off = rows.filter((r) => !r.on).length;
  const toggle = async (r: SwitchRow) => {
    setBusy(true); setErr("");
    try { await api(path, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(switchRequest(kind, view.data, r.id, !r.on).body) }); setRev((n) => n + 1); } catch (x) { setErr(errorText(x)); } finally { setBusy(false); }
  };
  const allOn = async () => { setBusy(true); setErr(""); try { await api(path, { method: "DELETE" }); setRev((n) => n + 1); } catch (x) { setErr(errorText(x)); } finally { setBusy(false); } };
  return (
    <div className="card">
      <div className="row between">
        <span className="muted small">{rows.length - off} / {rows.length} {t("catalogs.switch.on")}</span>
        {off > 0 && <button onClick={allOn} disabled={busy}>{t("catalogs.switch.allOn")}</button>}
      </div>
      {err && <div className="alert bad">{err}</div>}
      <table>
        <thead><tr><th>{t("catalogs.switch.item")}</th><th>{t("catalogs.switch.kind")}</th><th>{t("catalogs.switch.state")}</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className={r.on ? "" : "muted"}>
              <td>{r.label}<div className="mono small muted">{r.id.includes(":") ? r.id.split(":")[1] : r.id}</div></td>
              <td>{r.sub && <Badge>{r.sub}</Badge>}</td>
              <td><label className="row"><input type="checkbox" checked={r.on} disabled={busy} onChange={() => toggle(r)} aria-label={r.label} /> {r.on ? t("catalogs.switch.isOn") : t("catalogs.switch.isOff")}</label></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
