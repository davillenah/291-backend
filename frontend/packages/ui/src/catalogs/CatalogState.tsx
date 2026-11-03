import { State } from "../components";
import { useI18n } from "../i18n";

/** What to show while a catalog loads or when it cannot: a catalog of an organization asked by someone who works in none (the server says 422) is explained, not reported as a connection failure. */
export function CatalogState({ view }: { view: { loading: boolean; error: string | null; status: number } }) {
  const { t } = useI18n();
  if (view.error && view.status === 422) return <div className="state">{t("catalogs.noOrg")}</div>;
  return <State loading={view.loading} error={view.error} />;
}
