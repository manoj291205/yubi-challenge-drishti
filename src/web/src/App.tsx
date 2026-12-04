import { Activity, CalendarDays, Play, Search, Settings2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "./components/Button";
import { BatchWorkspace } from "./components/BatchWorkspace";
import { CrisisWorkspace } from "./components/CrisisWorkspace";
import { ConfigPanel } from "./components/ConfigPanel";
import { EmptyState } from "./components/Valuation";
import { normalizeIsin, resolveRoute } from "./routes";
import { useAppState } from "./state/store";

const pages = [["/", "Home"], ["/bond", "Bond valuation"], ["/calibration", "Calibration lab"], ["/crisis", "Crisis replay"], ["/batch", "Batch valuation"]] as const;

function Logo() {
  return <a className="logo" href="/" aria-label="Drishti home"><span className="logo-mark" aria-hidden="true"><Activity size={16} /></span>Drishti</a>;
}

function StatusBar() {
  const { meta } = useAppState();
  return <footer className="statusbar">
    <span><i className="status-dot" />API <code>{meta.api_mode}</code></span>
    <span>Config <code>{meta.config_hash}</code></span>
    <span>As of <code>{meta.as_of}</code></span>
    <span>Pipeline <code>{meta.pipeline_seconds === null ? "—" : `${meta.pipeline_seconds} s`}</code></span>
  </footer>;
}

function App() { const [url, setUrl] = useState(() => new URL(window.location.href)); const [modal, setModal] = useState<"config" | "search" | null>(null); const [query, setQuery] = useState(""); const [tour, setTour] = useState<number | null>(null); const dialog = useRef<HTMLDialogElement>(null); const route = resolveRoute(url.pathname) ?? "/";
  useEffect(() => { const pop = () => setUrl(new URL(window.location.href)); window.addEventListener("popstate", pop); return () => window.removeEventListener("popstate", pop); }, []);
  useEffect(() => { if (modal && !dialog.current?.open) dialog.current?.showModal(); if (!modal && dialog.current?.open) dialog.current.close(); }, [modal]);
  useEffect(() => { const key = (event: KeyboardEvent) => { if ((event.key === "/" || (event.key.toLowerCase() === "k" && (event.ctrlKey || event.metaKey))) && !(event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement)) { event.preventDefault(); setModal("search"); } if (event.key === "Escape") setTour(null); }; window.addEventListener("keydown", key); return () => window.removeEventListener("keydown", key); }, []);
  function navigate(path: string) { const next = new URL(window.location.href); next.pathname = path; next.searchParams.delete("tour"); window.history.pushState(null, "", next); setUrl(next); }
  function submitSearch(event: React.FormEvent) { event.preventDefault(); if (!normalizeIsin(query)) return; setModal(null); navigate(`/bond/${normalizeIsin(query)}`); }
  const content = route === "/" ? <section className="hero"><div className="eyebrow">Fair value for bonds that rarely trade</div><h1>A fair price for every bond, and a range you can check.</h1><Button onClick={() => setModal("search")}>Search bonds</Button></section> : route === "/crisis" ? <CrisisWorkspace /> : route === "/batch" ? <BatchWorkspace /> : <EmptyState title={pages.find(([path]) => path === route)?.[1] ?? "Drishti"} body="Valuation fixtures are being connected." action={<Button onClick={() => setModal("search")}>Search bonds</Button>} />;
  return <div className="app"><header className="topbar"><Logo /><nav aria-label="Primary navigation">{pages.map(([path, label]) => <a key={path} href={path} aria-current={route === path ? "page" : undefined} className={route === path ? "active" : ""} onClick={(event) => { event.preventDefault(); navigate(path); }}>{label}</a>)}</nav><div className="top-actions"><button className="top-search" onClick={() => setModal("search")}><Search size={15} /> <span>Search ISIN</span><kbd>/</kbd></button><label className="date-picker"><CalendarDays size={14} /><input type="date" aria-label="As-of date" value={url.searchParams.get("asof") ?? ""} onChange={(event) => { const next = new URL(url); if (event.target.value) next.searchParams.set("asof", event.target.value); else next.searchParams.delete("asof"); window.history.pushState(null, "", next); setUrl(next); }} /></label><Button className="on-dark" onClick={() => setModal("config")}><Settings2 size={15} /> Live config</Button><Button className="button--accent" onClick={() => setTour(0)}><Play size={14} /> Guided demo</Button></div></header><div className="stripe" /><main className="content">{content}</main><StatusBar /><dialog ref={dialog} className={modal === "config" ? "dialog drawer" : "dialog"} onClose={() => setModal(null)} onCancel={(event) => { event.preventDefault(); setModal(null); }}><button className="dialog-close" onClick={() => setModal(null)} aria-label="Close"><X size={18} /></button>{modal === "config" ? <ConfigPanel onClose={() => setModal(null)} /> : <form className="search-dialog" onSubmit={submitSearch}><div className="eyebrow">Search bonds</div><h2>Find a bond by ISIN</h2><input autoFocus value={query} onChange={(event) => setQuery(event.target.value)} placeholder="INE0SN707027" /><Button variant="primary" type="submit">Open valuation</Button></form>}</dialog>{tour !== null && <TourOverlay step={tour} onClose={() => setTour(null)} onNext={() => setTour(tour + 1 > 8 ? null : tour + 1)} onBack={() => setTour(Math.max(0, tour - 1))} />}</div>;
}
function TourOverlay({ step, onClose, onNext, onBack }: { step: number; onClose: () => void; onNext: () => void; onBack: () => void }) { const items = ["One fair price, and a range you can check", "Most of the move is the market, not the model", "Type a platform quote; see rich, cheap or inside", "90% promised, 90.4% delivered", "Ask for a stricter promise", "The new promise lands everywhere", "A fixed range breaks in a crisis", "Observed recovery versus prediction", "A whole portfolio priced honestly"]; return <div className="tour-layer" role="dialog" aria-label="Guided demo"><div className="tour-popover"><span className="tour-step-label">Step {step + 1} of 9</span><h2>{items[step]}</h2><p>Sample data shows how Drishti connects a fair value to a range you can check.</p><div><button className="tour-exit" onClick={onClose}>Exit tour</button><Button onClick={onBack} disabled={step === 0}>Back</Button><Button variant="primary" onClick={onNext}>{step === 8 ? "Finish" : "Next"}</Button></div></div></div>; }
export { App };
