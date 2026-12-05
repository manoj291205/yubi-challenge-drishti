import { CalendarDays, Eye, Play, Search, Settings2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "./components/Button";
import { ConfigPanel } from "./components/ConfigPanel";
import { Toast } from "./components/Toast";
import { TierBadge } from "./components/Valuation";
import { normalizeIsin, resolveRoute } from "./routes";
import { getState, setAlpha, useAppState } from "./state/store";
import { date, seconds } from "./lib/format";
import { useConfigRollback, useFixture } from "./api/hooks";
import { Home } from "./pages/Home";
import { Bond } from "./pages/Bond";
import { Batch } from "./pages/Batch";
import { Calibration } from "./pages/Calibration";
import { Crisis } from "./pages/Crisis";
import { GuidedTour, tourSteps } from "./shell/GuidedTour";

const pages = [["/", "Home"], ["/bond", "Bond valuation"], ["/calibration", "Calibration lab"], ["/crisis", "Crisis replay"], ["/batch", "Batch valuation"]] as const;

function Logo() {
  return <a className="logo" href="/" aria-label="Drishti home"><span className="logo-mark" aria-hidden="true"><Eye size={16} /></span>Drishti</a>;
}

function StatusBar() {
  const { meta, configChange } = useAppState();
  const change = configChange?.hash === meta.config_hash ? configChange : null;
  const changeLabel = change?.action === "rollback" ? "rolled back from" : "applied over";
  const configLabel = `Config ${meta.config_hash}${change ? ` (${changeLabel} ${change.previousHash})` : ""}`;
  return <footer className="statusbar">
    <span><i className="status-dot" />API <code>{meta.api_mode}</code></span>
    <span role="group" aria-label={configLabel}>Config <button className="tertiary" disabled={meta.config_hash === "—"}
      aria-label={`Copy config hash ${meta.config_hash}`}
      onClick={() => void navigator.clipboard.writeText(meta.config_hash)}
    ><code>{meta.config_hash}</code></button>{change && <> ({changeLabel} <code>{change.previousHash}</code>)</>}</span>
    <span>As of <code>{meta.as_of === "—" ? meta.as_of : date(meta.as_of)}</code></span>
    <span>Pipeline <code>{seconds(meta.pipeline_seconds)}</code></span>
  </footer>;
}

export function App() {
  const [url, setUrl] = useState(() => new URL(window.location.href));
  const [manualModal, setModal] = useState<"config" | "search" | null>(null);
  const [previewedAlpha, setPreviewedAlpha] = useState<number>();
  const [notification, setNotification] = useState("");
  const [query, setQuery] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [lastIsin, setLastIsin] = useState<string | null>(null);
  const [tourAppliedHash, setTourAppliedHash] = useState<string>();
  const [tourFinished, setTourFinished] = useState(false);
  const rollback = useConfigRollback();
  const { meta } = useAppState();
  const dialog = useRef<HTMLDialogElement>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const searchTrigger = useRef<HTMLButtonElement>(null);
  const configTrigger = useRef<HTMLButtonElement>(null);
  const dialogTrigger = useRef<HTMLElement | null>(null);
  const tourTrigger = useRef<HTMLButtonElement>(null);
  const tour = url.searchParams.has("tour") ? Number(url.searchParams.get("tour")) - 1 : -1;
  const tourStep = tourSteps[tour];
  const configTourPath = tourStep?.anchor === "config-preview" ? tourStep.path : undefined;
  const configStep = configTourPath !== undefined;
  const resolvedRoute = resolveRoute(configTourPath ?? url.pathname);
  const route = resolvedRoute ?? "/";
  const modal = configStep ? "config" : manualModal;
  const isin = normalizeIsin(url.pathname.split("/")[2] ?? "");
  const selectedIsin = isin ?? lastIsin;

  useFixture<"Health">("/health");
  const { data: model } = useFixture<"ModelInfo">("/model/info");
  const { data: config, isPlaceholderData: configIsPlaceholder } = useFixture<"ConfigView">("/config");
  const configuredAlpha = config?.fields.find(({ key }) => key === "conformal.alpha")?.value;
  const asOf = url.searchParams.get("asof") ?? model?.meta.as_of ?? "";
  const searchPath = modal === "search" ? `/bonds?${new URLSearchParams({ q: searchTerm, limit: "8" })}` : null;
  const listing = useFixture<"BondList">(searchPath, false);

  useEffect(() => {
    if (!configIsPlaceholder && typeof configuredAlpha === "number") setAlpha(configuredAlpha);
  }, [config, configuredAlpha, configIsPlaceholder]);
  useEffect(() => {
    const pop = () => setUrl(new URL(window.location.href));
    window.addEventListener("popstate", pop);
    return () => window.removeEventListener("popstate", pop);
  }, []);
  useEffect(() => {
    if (!configTourPath || url.pathname === configTourPath) return;
    const next = new URL(url);
    next.pathname = configTourPath;
    window.history.replaceState(null, "", next);
    setUrl(next);
  }, [configTourPath, url]);
  useEffect(() => {
    if (modal && !dialog.current?.open) {
      const active = document.activeElement;
      const trigger = modal === "config" ? configTrigger.current : searchTrigger.current;
      dialogTrigger.current ??= active instanceof HTMLElement && active !== document.body && !dialog.current?.contains(active)
        ? active : trigger;
      dialog.current?.showModal();
      if (modal === "search") searchInput.current?.focus();
    }
    if (!modal && dialog.current?.open) {
      dialog.current.close();
      dialogTrigger.current?.focus();
      dialogTrigger.current = null;
    }
  }, [modal]);
  useEffect(() => {
    const onShortcut = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        const next = new URL(window.location.href);
        const tourConfig = tourSteps[Number(next.searchParams.get("tour")) - 1]?.anchor === "config-preview";
        if (dialog.current?.open && !tourConfig) {
          event.preventDefault();
          setModal(null);
          return;
        }
        if (!next.searchParams.has("tour")) return;
        event.preventDefault();
        next.searchParams.delete("tour");
        window.history.replaceState(null, "", next);
        setUrl(next);
        setModal(null);
        window.requestAnimationFrame(() => tourTrigger.current?.focus());
        return;
      }
      if (dialog.current?.open) return;
      const editing = event.target instanceof HTMLElement && event.target.closest("input, textarea, select, [contenteditable]");
      if (!editing && (event.key === "/" || (event.key.toLowerCase() === "k" && (event.ctrlKey || event.metaKey)))) {
        event.preventDefault();
        setModal("search");
      }
    };
    window.addEventListener("keydown", onShortcut);
    return () => window.removeEventListener("keydown", onShortcut);
  }, []);
  useEffect(() => {
    const timeout = window.setTimeout(() => setSearchTerm(query.trim()), 200);
    return () => window.clearTimeout(timeout);
  }, [query]);
  useEffect(() => {
    if (route === "/bond" && isin) setLastIsin(isin);
  }, [isin, route]);

  function changeUrl(next: URL) {
    if (next.href === window.location.href) return;
    const pageChanged = next.pathname !== window.location.pathname;
    window.history.pushState(null, "", next);
    setUrl(next);
    if (pageChanged) window.scrollTo({ top: 0 });
  }

  function goToTour(index: number) {
    const next = new URL(window.location.href);
    const step = tourSteps[index];
    if (step) {
      if (!(step.path === "/bond" && resolveRoute(next.pathname) === "/bond")) next.pathname = step.path;
      next.searchParams.set("tour", String(index + 1));
    } else {
      next.searchParams.delete("tour");
      setModal(null);
      window.requestAnimationFrame(() => tourTrigger.current?.focus());
    }
    changeUrl(next);
  }

  function closeDialog() {
    setModal(null);
    if (configStep) goToTour(-1);
  }

  function nextTour() {
    if (tour === tourSteps.length - 1) {
      setNotification("Tour finished.");
      setTourFinished(true);
    }
    goToTour(tour + 1);
  }

  const tourView = tourSteps[tour] && <GuidedTour key={tour} index={tour}
    exit={() => goToTour(-1)} next={nextTour} back={() => goToTour(tour - 1)} />;

  function navigate(path: string) {
    const next = new URL(window.location.href);
    next.pathname = path;
    next.searchParams.delete("tour");
    changeUrl(next);
  }

  function selectBond(selectedIsin: string) {
    setModal(null);
    navigate(`/bond/${selectedIsin}`);
  }

  function submitSearch(event: React.FormEvent) {
    event.preventDefault();
    const selectedIsin = normalizeIsin(query) ?? (query.trim() === searchTerm ? listing.data?.items[0]?.isin : undefined);
    if (selectedIsin) selectBond(selectedIsin);
  }

  const content = route === "/" ? <Home asOf={asOf} navigate={navigate} startTour={() => goToTour(0)} /> :
    route === "/bond" ? <Bond isin={selectedIsin} asOf={asOf} openSearch={() => setModal("search")} demoQuote={tourSteps[tour]?.anchor === "quote"} /> :
    route === "/crisis" ? <Crisis demo={tourSteps[tour]?.anchor} /> :
    route === "/batch" ? <Batch asOf={asOf} demo={tourSteps[tour]?.anchor === "batch-kpis"} /> :
    <Calibration openConfig={(alpha) => { setPreviewedAlpha(alpha); setModal("config"); }} />;

  return <div className="app">
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="topbar">
      <Logo />
      <nav aria-label="Primary navigation">
        {pages.map(([path, label]) => <a key={path} href={`${path}${url.search}`} aria-current={route === path ? "page" : undefined}
          className={route === path ? "active" : ""} onClick={(event) => {
            if (event.button || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
            event.preventDefault();
            navigate(path);
          }}>{label}</a>)}
      </nav>
      <div className="top-actions">
        <button className="top-search" ref={searchTrigger} onClick={() => setModal("search")}>
          <Search size={15} aria-hidden="true" /><span>Search ISIN</span><kbd>/</kbd>
        </button>
        <label className="date-picker">
          <CalendarDays size={14} aria-hidden="true" />
          <code aria-hidden="true">{asOf ? date(asOf) : "As-of date"}</code>
          <input type="date" aria-label={asOf ? `As-of date ${date(asOf)}` : "As-of date"} value={asOf} max={model?.meta.as_of}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                event.currentTarget.showPicker?.();
              }
            }}
            onChange={(event) => {
            const next = new URL(url);
            if (event.target.value) next.searchParams.set("asof", event.target.value);
            else next.searchParams.delete("asof");
            changeUrl(next);
          }} />
        </label>
        <Button className="on-dark" ref={configTrigger} onClick={(event) => {
          dialogTrigger.current = event.currentTarget;
          setPreviewedAlpha(undefined);
          setModal("config");
        }}><Settings2 size={15} /> Live config</Button>
        <Button ref={tourTrigger} className="button--accent" onClick={() => goToTour(0)}><Play size={14} /> Guided demo</Button>
      </div>
    </header>
    <div className="stripe" />
    <main className="content" id="main" tabIndex={-1}>
      {!resolvedRoute && <p role="status">Page not found.</p>}
      {content}
    </main>
    <StatusBar />
    <dialog ref={dialog} className={modal === "config" ? "dialog drawer" : "dialog"}
      aria-label={modal === "config" ? "Live config" : "Search bonds"}
      onCancel={(event) => { event.preventDefault(); closeDialog(); }}>
      <button className="dialog-close" onClick={closeDialog} aria-label="Close"><X size={18} /></button>
      {modal === "config" ? <ConfigPanel key={configStep ? "tour" : "manual"} initialAlpha={configStep ? 0.05 : previewedAlpha}
        bond={route === "/bond" && selectedIsin && asOf ? { isin: selectedIsin, date: asOf } : undefined} onClose={closeDialog}
        onCompleted={(message) => {
          setNotification(message);
          setModal(null);
          if (configStep) {
            setTourAppliedHash(getState().meta.config_hash);
            goToTour(tour + 1);
          }
        }} /> :
        <form className="search-dialog" onSubmit={submitSearch}>
          <div className="eyebrow">Search bonds</div>
          <h2>Find a bond by ISIN</h2>
          <input ref={searchInput} value={query} onChange={(event) => setQuery(event.target.value)} aria-label="ISIN or issuer" />
          <Button variant="primary" type="submit">Open valuation</Button>
          {listing.error ? <p role="alert">{listing.error.message}</p> :
            listing.data?.items.length ? <ul className="search-results">{listing.data.items.map((bond) =>
              <li key={bond.isin}><button type="button" onClick={() => selectBond(bond.isin)}>
                <code>{bond.isin}</code> {bond.issuer} · {bond.rating} <TierBadge size="sm" tier={bond.tier} />
              </button></li>)}</ul> :
              modal === "search" && searchTerm && query.trim() === searchTerm &&
                <p role="status">{listing.isFetching ? "Searching sample bonds…" : `No bonds match “${searchTerm}”.`}</p>}
        </form>}
      {configStep && tourView}
    </dialog>
    {notification && <Toast message={notification} dismiss={() => setNotification("")}
      action={tourFinished && tourAppliedHash === meta.config_hash && <Button variant="quiet" disabled={rollback.isPending} onClick={() => {
        rollback.mutate(undefined, {
          onSuccess: () => { setTourFinished(false); setTourAppliedHash(undefined); setNotification("Restored the previous configuration."); },
          onError: (error) => setNotification(error.message),
        });
      }}>Undo the 95% change</Button>} />}
    {!configStep && tourView}
  </div>;
}
