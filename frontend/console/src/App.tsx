import { Navigate, Route, Routes } from "react-router-dom";
import { lazy, Suspense, useEffect } from "react";
import { Me, NavItem, Norms, Page, Shell, State, useApi, useI18n } from "@epc/ui";

// Each console screen is its own chunk: the first load fetches only the screen the admin opens.
const Overview = lazy(() => import("./features/overview/Overview"));
const Plugins = lazy(() => import("./features/plugins/Plugins"));
const Skills = lazy(() => import("./features/skills/Skills"));
const Rules = lazy(() => import("./features/rules/Rules"));
const Checker = lazy(() => import("./features/checker/Checker"));
const ProjectFiles = lazy(() => import("./features/project-files/ProjectFiles"));
const Planning = lazy(() => import("./features/planning/Planning"));
const Identity = lazy(() => import("./features/identity/Identity"));
const Layers = lazy(() => import("./features/layers/Layers"));
const Solutions = lazy(() => import("./features/solutions/Solutions"));

const NAV: NavItem[] = [
  { to: "/", key: "nav.dashboard", icon: "◈", end: true },
  { to: "/plugins", key: "nav.plugins", icon: "◫" },
  { to: "/skills", key: "nav.skills", icon: "✦" },
  { to: "/rules", key: "nav.rules", icon: "§" },
  { to: "/checker", key: "nav.checker", icon: "✓" },
  { to: "/planning", key: "nav.planning", icon: "▥" },
  { to: "/files", key: "nav.projects", icon: "▤" },
  { to: "/identity", key: "nav.identity", icon: "☺" },
  { to: "/layers", key: "nav.layers", icon: "▦" },
  { to: "/solutions", key: "nav.solutions", icon: "⚙" },
  { to: "/norms", key: "nav.norms", icon: "§" },
];
const REVIEWER_NAV: NavItem[] = [{ to: "/norms", key: "nav.norms", icon: "§" }];

/** Technical console: only the admin role sees it (the API refuses everything else with 403). */
export default function App() {
  const { t } = useI18n();
  const me = useApi<Me>("/me");
  const admin = me.data?.role === "admin";
  const reviewer = me.data?.role === "standards";
  const customer = ["individual", "corporate_owner", "corporate_admin", "corporate_member", "inspector", "auditor"].includes(me.data?.account_type ?? "");
  useEffect(() => { if (customer && me.data?.app_url) window.location.replace(me.data.app_url); }, [customer, me.data?.app_url]);      // customers work in the customer app          // the norm reviewer sees only the norms review
  return (
    <Shell nav={admin ? NAV : reviewer ? REVIEWER_NAV : []} me={me.data}>
      {!me.data ? (
        <State loading={me.loading} error={me.error} />
      ) : reviewer ? (
        <Routes>
          <Route path="/norms" element={<Norms />} />
          <Route path="*" element={<Navigate to="/norms" replace />} />
        </Routes>
      ) : !admin ? (
        <Page title={t("console.denied.title")} help={t("console.denied.help")}>{customer && me.data?.app_url ? <a className="btn" href={me.data.app_url}>{t("console.denied.go")}</a> : null}</Page>
      ) : (
        <Suspense fallback={null}>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/plugins" element={<Plugins />} />
          <Route path="/skills" element={<Skills />} />
          <Route path="/rules" element={<Rules />} />
          <Route path="/checker" element={<Checker />} />
          <Route path="/planning" element={<Planning />} />
          <Route path="/files" element={<ProjectFiles />} />
          <Route path="/identity" element={<Identity />} />
          <Route path="/layers" element={<Layers />} />
          <Route path="/solutions" element={<Solutions />} />
          <Route path="/norms" element={<Norms />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        </Suspense>
      )}
    </Shell>
  );
}
