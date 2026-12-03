import { Activity, BarChart3, CalendarDays, Database, House, Layers3, ListFilter, PanelLeft, Play, Search, Settings2, X } from "lucide-react";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import type { FormEvent, MouseEvent } from "react";
import { Button } from "./components/Button";
import { BatchWorkspace } from "./components/BatchWorkspace";
import { CrisisWorkspace } from "./components/CrisisWorkspace";
import { ConfigPanel } from "./components/ConfigPanel";
import { QuoteChecker } from "./components/QuoteChecker";
import { TourStep } from "./components/TourStep";
import { EmptyState, ProofTile, Skeleton } from "./components/Valuation";
import { normalizeIsin, resolveRoute } from "./routes";
import { useAppState } from "./state/store";
import type { Route } from "./routes";

const ComponentPreview = lazy(() => import("./components/ComponentPreview").then((module) => ({ default: module.ComponentPreview })));

const workspace = {
  "/": { label: "Overview", icon: House, description: "See how Drishti estimates fair value from sparse bond trades." },
  "/bond": { label: "Bond Valuation", icon: ListFilter, description: "Inspect the fair price, interval and evidence for an individual bond." },
  "/calibration": { label: "Calibration Lab", icon: BarChart3, description: "Compare promised and measured interval coverage across rating and staleness groups." },
  "/crisis": { label: "Crisis Replay", icon: Activity, description: "Compare fixed and adaptive intervals through an IL&FS-style market shock." },
  "/batch": { label: "Batch Valuation", icon: Layers3, description: "Review fair values and valuation ranges across a portfolio." },
};

const tour = [
  { route: "/", title: "Overview", copy: "Start with the valuation method and market overview." },
  { route: "/", title: "Market context", copy: "The market panel will show spreads by sector and rating once market data is available." },
  { route: "/bond", title: "Find a bond", copy: "Use bond search or enter an ISIN directly." },
  { route: "/bond", title: "Inspect the evidence", copy: "Bond Valuation will connect each estimate to comparable trades and a price interval." },
  { route: "/calibration", title: "Check interval coverage", copy: "Calibration Lab will show how often observed trades fall inside the interval." },
  { route: "/crisis", title: "Replay a shock", copy: "Crisis Replay will compare fixed and adaptive intervals as new trades arrive." },
  { route: "/batch", title: "Review a portfolio", copy: "Batch Valuation is the workspace for valuing holdings together." },
  { route: "/batch", title: "Review runtime controls", copy: "Live config will support preview, apply and rollback when the valuation service is connected." },
] as const;

export function App() {
  const appState = useAppState();
  const [url, setUrl] = useState(() => new URL(window.location.href));
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("drishti-sidebar") === "collapsed");
  const [modal, setModal] = useState<"config" | "search" | null>(null);
  const [query, setQuery] = useState("");
  const [invalid, setInvalid] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const pageHeading = useRef<HTMLHeadingElement>(null);
  const resolvedRoute = resolveRoute(url.pathname);
  const showComponents = url.pathname === "/components";
  const route = resolvedRoute ?? "/";
  const page = workspace[route];
  const asOf = url.searchParams.get("asof") ?? "";
  const tourParam = url.searchParams.get("tour");
  const step = tourParam !== null && /^\d+$/.test(tourParam) ? Number(tourParam) : -1;
  const tourItem = tour[step];
  const isin = route === "/bond" ? normalizeIsin(url.pathname.split("/")[2] ?? "") : null;

  useEffect(() => {
    const onPopState = () => setUrl(new URL(window.location.href));
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    if (modal && !dialog.current?.open) dialog.current?.showModal();
    if (!modal && dialog.current?.open) dialog.current.close();
  }, [modal]);

  useEffect(() => {
    const onShortcut = (event: KeyboardEvent) => {
      if (event.defaultPrevented || dialog.current?.open) return;
      const target = event.target;
      if (target instanceof HTMLElement && (target.isContentEditable || target.closest("input, textarea, select"))) return;
      if (event.key === "/" || (event.key.toLowerCase() === "k" && (event.ctrlKey || event.metaKey))) {
        event.preventDefault();
        setModal("search");
      }
    };
    window.addEventListener("keydown", onShortcut);
    return () => window.removeEventListener("keydown", onShortcut);
  }, []);

  function update(path: string, change?: (params: URLSearchParams) => void) {
    const next = new URL(window.location.href);
    next.pathname = path;
    change?.(next.searchParams);
    if (next.href === window.location.href) return;
    window.history.pushState(null, "", next);
    setUrl(next);
    if (next.pathname !== url.pathname) requestAnimationFrame(() => pageHeading.current?.focus());
  }

  function navigate(event: MouseEvent<HTMLAnchorElement>, path: string) {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    update(path, (params) => params.delete("tour"));
  }

  function link(path: string) {
    const params = new URLSearchParams();
    if (asOf) params.set("asof", asOf);
    return params.size ? `${path}?${params}` : path;
  }

  function goToStep(index: number) {
    const next = tour[index];
    update(next?.route ?? url.pathname, (params) => {
      if (next) params.set("tour", String(index));
      else params.delete("tour");
    });
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const result = normalizeIsin(query);
    setInvalid(!result);
    if (!result) return;
    setModal(null);
    update(`/bond/${result}`);
  }

  return (
    <div className={collapsed ? "workspace workspace--collapsed" : "workspace"}>
      <a href="#main-content" className="skip-link">Skip to content</a>
      <aside className="sidebar">
        <a className="brand" href={link("/")} onClick={(event) => navigate(event, "/")} aria-label="Drishti home">
          <span className="mark" aria-hidden="true"><Activity size={22} /></span>
          <span className="sidebar-text">Drishti</span>
        </a>
        <nav aria-label="Primary navigation">
          {(Object.keys(workspace) as Route[]).map((path) => {
            const { icon: Icon, label } = workspace[path];
            return (
              <a key={path} href={link(path)} aria-label={label} title={label}
                aria-current={route === path ? "page" : undefined}
                onClick={(event) => navigate(event, path)}>
                <Icon size={18} aria-hidden="true" /><span className="sidebar-text">{label}</span>
              </a>
            );
          })}
        </nav>
        <Button className="collapse" variant="quiet" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed}
          onClick={() => {
            setCollapsed(!collapsed);
            localStorage.setItem("drishti-sidebar", collapsed ? "expanded" : "collapsed");
          }}>
          <PanelLeft size={18} aria-hidden="true" /><span className="sidebar-text">Collapse sidebar</span>
        </Button>
      </aside>

      <div className="surface">
        <header className="topbar">
          <Button className="search-trigger" onClick={() => setModal("search")}>
            <Search size={17} aria-hidden="true" /> Search bonds <kbd>/</kbd>
          </Button>
          <div className="top-actions">
            <label className="date-control">
              <CalendarDays size={16} aria-hidden="true" />
              <span>As of</span>
              <input type="date" value={asOf} onChange={(event) => {
                const value = event.target.value;
                update(url.pathname, (params) => value ? params.set("asof", value) : params.delete("asof"));
              }} />
            </label>
            <Button onClick={() => setModal("config")}><Settings2 size={17} aria-hidden="true" /> Live config</Button>
            <Button variant="primary" onClick={() => goToStep(0)}><Play size={15} aria-hidden="true" /> Start guided demo</Button>
          </div>
        </header>
        <main id="main-content" className="content">
          {!resolvedRoute && !showComponents && <p role="status" className="notice">Page not found. Showing the overview.</p>}
          <h1 ref={pageHeading} tabIndex={-1}>{showComponents ? "Component preview" : route === "/" ? "Fair value for bonds that don’t trade, with proven error bars" : page.label}</h1>
          <p className="intro">{showComponents ? "Review the reusable controls and empty states." : page.description}</p>

          {showComponents ? <Suspense fallback={<Skeleton label="Loading component preview" />}><ComponentPreview /></Suspense> : route === "/" ? (
            <>
              <div className="overview-grid">
                <section className="panel methodology">
                  <h2>How valuation works</h2>
                  <ol>
                    <li><strong>Last trade</strong><span>Start with the bond’s most recent eligible trade.</span></li>
                    <li><strong>Market move</strong><span>Adjust for changes in comparable bonds.</span></li>
                    <li><strong>Model adjustment</strong><span>Account for the bond’s characteristics and trading history.</span></li>
                    <li><strong>Calibrated interval</strong><span>Check the range against subsequent trades.</span></li>
                  </ol>
                </section>
                <section className="panel market">
                  <h2>Market today</h2>
                  <div className="market-empty">
                    <Database size={26} aria-hidden="true" />
                    <strong>Market data unavailable</strong>
                    <p>The spread heatmap, G-sec curve and trade counts will appear here when data is connected.</p>
                  </div>
                </section>
              </div>
              <section className="research" aria-labelledby="research-title">
                <h2 id="research-title">Valuation evidence</h2>
                <div className="evidence-grid">
                  {([
                    ["Measured coverage", "Check how often trades fall inside the band.", "/calibration"],
                    ["Baseline comparison", "Compare model error with the AMFI waterfall.", "/calibration"],
                    ["Crisis recovery", "Compare coverage during a market shock.", "/crisis"],
                  ] as const).map(([title, copy, path]) => (
                    <ProofTile title={title} key={title} href={link(path)} onClick={(event) => navigate(event, path)}>{copy}</ProofTile>
                  ))}
                </div>
              </section>
            </>
          ) : route === "/bond" ? (
            <div className="bond-workspace">
              <EmptyState title={isin ?? "Find a bond"} body={isin ? "This bond’s valuation, interval, evidence and quote checker will appear when valuation data is connected." : "Enter an ISIN to open its valuation workspace."} action={!isin ? <Button onClick={() => setModal("search")}><Search size={16} aria-hidden="true" /> Search by ISIN</Button> : undefined} />
              {isin && <div className="bond-panels"><section className="panel card" data-tour="price-hero"><h2>Price and interval</h2><p>No valuation response available.</p></section><section className="panel card" data-tour="waterfall"><h2>Why this price</h2><p>No explanation response available.</p></section><section className="panel card" data-tour="evidence"><h2>Evidence</h2><p>No evidence response available.</p></section><section className="panel card" data-tour="quote"><QuoteChecker /></section></div>}
            </div>
          ) : route === "/batch" ? <BatchWorkspace /> : route === "/crisis" ? <CrisisWorkspace /> : route === "/calibration" ? (
            <EmptyState title="Calibration data unavailable" body="Reliability, coverage cells and statistical tests will appear when the calibration endpoint is connected." />
          ) : (
            <section className="panel route-empty">
              <page.icon size={26} aria-hidden="true" />
              <h2>Data unavailable</h2>
              <p>This workspace will display results when valuation data is connected.</p>
            </section>
          )}
        </main>

        <footer className="statusbar">
          <span>API {appState.meta.api_mode}</span>
          <span>Config hash <code>{appState.meta.config_hash}</code></span>
          <span>As of <code>{appState.meta.as_of}</code></span>
          <span>Pipeline <code>{appState.meta.pipeline_seconds === null ? "—" : `${appState.meta.pipeline_seconds}s`}</code></span>
        </footer>
      </div>

      <dialog ref={dialog} className={modal === "config" ? "dialog drawer" : "dialog"} aria-labelledby="dialog-title" onClose={() => setModal(null)}>
        <div className="dialog-heading">
          <h2 id="dialog-title">{modal === "config" ? "Live config" : "Search bonds"}</h2>
          <Button variant="quiet" autoFocus={modal === "config"} aria-label="Close dialog" onClick={() => setModal(null)}><X size={20} /></Button>
        </div>
        {modal === "config" ? (
          <>
            <ConfigPanel onClose={() => setModal(null)} />
          </>
        ) : (
          <form className="search-form" onSubmit={search}>
            <label htmlFor="isin">ISIN</label>
            <input key={modal} id="isin" autoFocus value={query} onChange={(event) => { setQuery(event.target.value); setInvalid(false); }}
              aria-invalid={invalid} aria-describedby={invalid ? "isin-error" : undefined} autoComplete="off" />
            {invalid && <p id="isin-error" role="alert">Enter a 12-character ISIN using letters and digits.</p>}
            <Button type="submit" variant="primary">Open valuation</Button>
          </form>
        )}
      </dialog>

      {tourItem && (
        <TourStep title={tourItem.title} copy={tourItem.copy} step={step + 1} total={tour.length}
          onBack={() => goToStep(step - 1)} onNext={() => goToStep(step + 1)} onExit={() => goToStep(-1)}
          action={step === tour.length - 1 ? <Button onClick={() => setModal("config")}>Live config</Button> : undefined} />
      )}
    </div>
  );
}
