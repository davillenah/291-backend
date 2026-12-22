import { Link } from "react-router-dom";
import { Page, State, useApi, useI18n } from "@epc/ui";
import { fill } from "./format";

/** A project kept in the old folder layout (EDITABLE / ENTREGABLE / SUPERADO). Read-only. */
export interface LegacyItem { name: string; stages: string[]; files: number }

export default function LegacyProjects() {
  const { t } = useI18n();
  const list = useApi<LegacyItem[]>("/legacy/projects");
  return (
    <Page title={t("legacy.title")} help={t("legacy.help")}>
      <State loading={list.loading} error={list.error} />
      {list.data && list.data.length === 0 && <p className="muted">{t("legacy.none")}</p>}
      <div className="legacy-grid">
        {(list.data ?? []).map((p) => (
          <Link key={p.name} to={`/legacy/${encodeURIComponent(p.name)}`} className="legacy-card">
            <strong>{p.name}</strong>
            <span className="muted">{p.stages.join(" · ")}</span>
            <span>{fill(t("legacy.files"), { n: p.files })}</span>
          </Link>
        ))}
      </div>
    </Page>
  );
}
