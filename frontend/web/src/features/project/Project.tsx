import { lazy, Suspense, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Badge, DisciplineCatalog, HealthBadge, Key, Me, PortfolioProject, Progress, State, phaseKey, useApi, useFmt, useI18n } from "@epc/ui";
import Overview from "./Overview";
import { ENGINEER_TABS, placeOf, Tab, TABS } from "./tabs";

// Each tab is loaded when it is opened: the drawing editor and the registers do not weigh on the first view of a project.
const Coordination = lazy(() => import("./Coordination"));
const Engineering = lazy(() => import("./Engineering"));
const Inputs = lazy(() => import("./Inputs"));
const Management = lazy(() => import("./Management"));
const Requirements = lazy(() => import("./Requirements"));
const Reports = lazy(() => import("./Reports"));

export default function Project() {
  const { client = "", code = "" } = useParams();
  const { t } = useI18n();
  const fmt = useFmt();
  const [sp, setSp] = useSearchParams();
  const me = useApi<Me>("/me");
  const can = (subject: string, action: string) => !!me.data?.abilities?.[subject]?.includes(action);
  const engineer = can("workspace", "read");           // the engineering workspace: the engineering team and the people of the organization that owns the project
  const canWrite = can("app", "write");                // inspectors and auditors read only: the screens hide what the server would refuse
  const place = placeOf(sp.get("tab"), sp.get("sub"));                // the drawings and the registers used to be tabs: old links land where they live now
  const wanted = place.tab as Tab;
  const tab = (TABS.includes(wanted) && (!ENGINEER_TABS.includes(wanted) || engineer) ? wanted : "overview") as Tab;
  const sub = place.sub ?? "";
  const base = `/app/projects/${client}/${code}`;
  const p = useApi<PortfolioProject>(base);
  const [rev, setRev] = useState(0);                       // bump to reload lists after sending information
  const [bar, setBar] = useState<HTMLElement | null>(null);          // the middle of the blue bar at the top of the window, where the name of the project goes
  useEffect(() => { setBar(document.getElementById("titlebar-center")); }, []);
  const go = (x: Tab, extra: Record<string, string> = {}) => setSp({ tab: x, ...extra });
  const goSub = (x: string) => setSp({ tab, sub: x });

  if (p.error) return <div className="state err">{t("u.p.notFound")} <Link to="/">{t("u.p.back")}</Link></div>;
  if (!p.data) return <State loading />;
  const d = p.data;
  const closed = d.state !== "active";

  const bench = tab === "engineering" && sub === "layout";          // the drawings are a single-page editor: a slim header and the editor takes the rest of the window
  const tabs = (                                       // the tabs share the header line with the name of the project, at the right
    <div className="tabs" role="tablist">
      {TABS.filter((x) => !ENGINEER_TABS.includes(x) || engineer).map((x) => (
        <button key={x} role="tab" aria-selected={tab === x} className={tab === x ? "on" : ""} onClick={() => go(x)}>
          {t(("u.tab." + x) as Key)}
          {x === "inputs" && d.inputs.open > 0 && <span className="dot">{d.inputs.open}</span>}
        </button>
      ))}
    </div>
  );
  return (
    <div className={bench ? "project bench" : "project"}>
      {bar && createPortal(
        <>
          <Link to="/" className="bar-back" aria-label={t("u.p.back")} title={t("u.p.back")}>←</Link>
          <b className="bar-name" title={`${d.client} · ${d.code}`}>{d.name}</b>
          <HealthBadge health={d.health} closed={closed} />
        </>, bar)}
      <div className="pbar">
        <div className="pbar-title">
          <Link to="/" className="muted" aria-label={t("u.p.back")} title={t("u.p.back")}>←</Link>
          <div className="pbar-name"><b title={`${d.client} · ${d.code}`}>{d.name}</b><HealthBadge health={d.health} closed={closed} /></div>
        </div>
        <div className="pbar-nav">{tabs}</div>
      </div>
      <div className="pbody">
      {tab === "overview" && <div className="phead">
        <div>
          <div className="muted">{d.client} · <span className="mono">{d.code}</span></div>
          <h1 style={{ margin: "2px 0 6px" }}>{d.name}</h1>
          <div className="row">
            <HealthBadge health={d.health} closed={closed} />
            <Badge>{t(phaseKey(d.phase))}</Badge>{d.end_phase && d.end_phase !== d.phase && <span className="muted small"> → {t("projects.phaseEnd")}: {t(("phase.full." + d.end_phase) as Key)}</span>}
            {d.disciplines.map((x) => <Badge key={x}>{t(("projects.disc." + x) as Key)}</Badge>)}
            <ScopeLine d={d} />
          </div>
        </div>
        <div className="pmeta">
          <div className="row"><Progress pct={d.progress} health={d.health} closed={closed} /><b className="mono">{d.progress}%</b></div>
          <div className="muted small">{t("u.card.due")}: {fmt.date(d.due)}</div>
          {d.manager && <div className="muted small">{t("u.card.manager")}: {d.manager}</div>}
          {d.location && <div className="muted small">{t("u.p.location")}: {d.location}</div>}
        </div>
      </div>}

      {tab === "overview" && <Overview d={d} base={base} rev={rev} go={go} />}
      <Suspense fallback={null}>
      {tab === "plan" && <Management base={base} client={client} code={code} engineer={engineer} sub={sub} onSub={goSub} />}
      {tab === "engineering" && <Engineering client={client} code={code} disciplines={d.disciplines} onOpenTeam={() => go("plan", { sub: "team" })} sub={sub} onSub={goSub} canWrite={can("workspace", "write")} />}
      {tab === "coordination" && <Coordination client={client} code={code} discipline="" canWrite={can("workspace", "write")} standalone />}
      {tab === "inputs" && <Inputs canWrite={canWrite} base={base} rev={rev} onSent={() => setRev((n) => n + 1)} initialKind={sp.get("kind") || "voice_of_customer"} engineer={engineer} client={client} code={code} onAnalyze={(id) => go("requirements", { from: id })} electrical={d.disciplines.includes("electrical")} />}
      {tab === "requirements" && <Requirements canWrite={canWrite} base={base} rev={rev} onChange={() => setRev((n) => n + 1)} disciplines={d.disciplines} startFrom={sp.get("from") || undefined} />}
      {tab === "reports" && <Reports base={base} go={go} engineer={engineer} client={client} code={code} sub={sub} onSub={goSub} can={can} />}
      </Suspense>
      </div>
    </div>
  );
}

/* ---------------- overview ---------------- */

/* ---------------- the scope chosen when the project was created ---------------- */

/** The subdisciplines and element types the project was created with, named from the engine's catalog. */
function ScopeLine({ d }: { d: PortfolioProject }) {
  const { lang } = useI18n();
  const catalog = useApi<DisciplineCatalog[]>("/projects/catalog");
  const name = (n: { es: string; en: string }) => (lang === "en" ? n.en : n.es);
  const subs = d.subdisciplines ?? {};
  const parts = Object.entries(subs).flatMap(([disc, ids]) => {
    const c = catalog.data?.find((x) => x.discipline === disc);
    return ids.map((id) => {
      const sub = c?.subdisciplines.find((s) => s.id === id);
      if (!sub) return null;
      const kinds = (d.element_types?.[disc]?.[id] ?? []).map((code) => sub.types.find((x) => x.id === code)).filter(Boolean).map((x) => name(x!.name));
      return `${name(sub.name)}${kinds.length ? ` (${kinds.join(", ")})` : ""}`;
    });
  }).filter(Boolean) as string[];
  if (parts.length === 0) return null;
  return <small className="muted" style={{ display: "block", marginTop: 6 }}>{parts.join(" · ")}</small>;
}
