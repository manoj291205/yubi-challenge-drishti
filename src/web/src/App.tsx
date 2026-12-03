import { useState } from "react";
import {
  Activity, BarChart3, ChevronLeft, ChevronRight, CircleHelp, Gauge, Home,
  Menu, Search, Settings2, ShieldCheck, Sparkles, X,
} from "lucide-react";

type Page = "home" | "valuation" | "calibration" | "crisis" | "batch";

const pages: Array<{ id: Page; label: string; icon: typeof Home }> = [
  { id: "home", label: "Home", icon: Home },
  { id: "valuation", label: "Bond Valuation", icon: Gauge },
  { id: "calibration", label: "Calibration Lab", icon: BarChart3 },
  { id: "crisis", label: "Crisis Replay", icon: Activity },
  { id: "batch", label: "Batch Valuation", icon: ShieldCheck },
];

const titles: Record<Page, { eyebrow: string; title: string; description: string }> = {
  home: { eyebrow: "Portfolio intelligence", title: "See clearly when the market goes quiet.", description: "Fair value for bonds that don't trade, with proven error bars." },
  valuation: { eyebrow: "Bond valuation", title: "A price with its evidence attached.", description: "Move from the last trade to a calibrated fair-value range." },
  calibration: { eyebrow: "Calibration lab", title: "Measure what the interval means.", description: "Coverage, width and statistical tests by rating and staleness bucket." },
  crisis: { eyebrow: "Crisis replay", title: "Watch the band learn through a shock.", description: "Replay an IL&FS-style regime shift and recovery in trade order." },
  batch: { eyebrow: "Batch valuation", title: "Value a portfolio in one view.", description: "Upload holdings, inspect evidence and see the NAV range." },
};

function App() {
  const [page, setPage] = useState<Page>("home");
  const [collapsed, setCollapsed] = useState(false);
  const [configOpen, setConfigOpen] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);

  return (
    <div className="app-shell">
      <aside className={`sidebar ${collapsed ? "sidebar--collapsed" : ""}`}>
        <div className="brand-row"><div className="brand-mark">D</div>{!collapsed && <div><div className="brand-name">Drishti</div><div className="brand-subtitle">Bond intelligence</div></div>}</div>
        <button className="collapse-button" onClick={() => setCollapsed(!collapsed)} aria-label="Collapse sidebar">{collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}</button>
        <nav className="nav-list" aria-label="Primary navigation">
          {pages.map(({ id, label, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? "nav-item--active" : ""}`} onClick={() => setPage(id)} title={collapsed ? label : undefined}><Icon size={18} />{!collapsed && <span>{label}</span>}</button>)}
        </nav>
        {!collapsed && <div className="sidebar-note"><Sparkles size={16} /><div><strong>Built for the quiet days</strong><span>Every estimate keeps its receipts.</span></div></div>}
      </aside>
      <main className="main-area">
        <header className="topbar"><div className="search-box"><Search size={17} /><span>Search bonds</span><kbd>/</kbd></div><div className="top-actions"><button className="date-button">As of <strong>28 Jun 2019</strong></button><button className="button button--ghost" onClick={() => setConfigOpen(true)}><Settings2 size={16} />Live config</button><button className="button button--primary" onClick={() => setTourOpen(true)}><CircleHelp size={16} />Start guided demo</button><button className="mobile-menu" aria-label="Open menu"><Menu size={20} /></button></div></header>
        <div className="gradient-stripe" />
        <section className="page-content"><div className="page-heading"><div><div className="eyebrow">{titles[page].eyebrow}</div><h1>{titles[page].title}</h1><p>{titles[page].description}</p></div><div className="heading-meta"><span className="mode-dot" />Fixtures mode</div></div>{page === "home" ? <HomePage onNavigate={setPage} /> : <PlaceholderPage page={page} />}</section>
        <footer className="statusbar"><span>API <strong>fixtures</strong></span><span>config <code>cfg_7d3a1f</code></span><span>as of <strong>28 Jun 2019</strong></span><span>pipeline <strong>2.4s</strong></span></footer>
      </main>
      {configOpen && <ConfigPanel onClose={() => setConfigOpen(false)} />}
      {tourOpen && <Tour onClose={() => setTourOpen(false)} />}
    </div>
  );
}

function HomePage({ onNavigate }: { onNavigate: (page: Page) => void }) {
  return <>
    <div className="hero-grid"><div className="hero-copy"><div className="hero-kicker"><span className="live-pulse" />Evidence-led valuation</div><div className="hero-number">90<span>%</span></div><div className="hero-caption">of future trade outcomes are designed to sit inside the band.</div><button className="text-link" onClick={() => onNavigate("calibration")}>See how we know <ChevronRight size={15} /></button></div><div className="hero-graphic"><div className="graphic-label">5Y spread · NBFC</div><div className="chart-grid"><div className="chart-band" /><div className="chart-line chart-line--blue" /><div className="chart-line chart-line--orange" /></div><div className="chart-axis"><span>−20d</span><span>today</span></div></div></div>
    <div className="proof-grid"><ProofTile value="+18 bp" label="vs AMFI waterfall" note="Diebold–Mariano" onClick={() => onNavigate("calibration")} /><ProofTile value="4 trades" label="to recover after shock" note="Crisis Replay" onClick={() => onNavigate("crisis")} /><ProofTile value="16 cells" label="calibrated by context" note="Calibration Lab" onClick={() => onNavigate("calibration")} /></div>
    <div className="section-heading"><div><div className="eyebrow">Market today</div><h2>Where the market is moving</h2></div><button className="text-link" onClick={() => onNavigate("valuation")}>Explore bonds <ChevronRight size={15} /></button></div>
    <div className="market-grid"><div className="panel heatmap-panel"><div className="panel-header"><strong>Spread heatmap</strong><span className="muted">bp over G-sec</span></div><div className="heatmap">{["AAA", "AA", "A", "BBB"].map((rating, row) => <div className="heatmap-row" key={rating}><span className="heatmap-label">{rating}</span>{["PSU", "NBFC", "HFC", "CORP"].map((sector, col) => <button className={`heat-cell heat-cell--${(row + col) % 4}`} key={sector} onClick={() => onNavigate("valuation")} title={`${sector} ${rating}`}><span>{(46 + row * 82 + col * 23)} </span></button>)}</div>)}<div className="heatmap-legend"><span>PSU</span><span>NBFC</span><span>HFC</span><span>CORP</span></div></div></div><div className="panel market-card"><div className="panel-header"><strong>Market pulse</strong><Activity size={17} className="icon-muted" /></div><div className="pulse-value">1,284 <span>bonds</span></div><div className="pulse-sub">18 traded today · 1.4% of universe</div><div className="mini-bars">{[45, 62, 38, 70, 54, 84, 68, 92, 76, 88].map((height, index) => <i key={index} style={{ height: `${height}%` }} />)}</div><div className="pulse-foot"><span><i className="dot dot--blue" />Today</span><span><i className="dot dot--orange" />20 days ago</span></div></div></div>
  </>;
}

function ProofTile({ value, label, note, onClick }: { value: string; label: string; note: string; onClick: () => void }) { return <button className="proof-tile" onClick={onClick}><div className="proof-value">{value}</div><div className="proof-label">{label}</div><div className="proof-note">How we know · {note} <ChevronRight size={13} /></div></button>; }

function PlaceholderPage({ page }: { page: Page }) { return <div className="placeholder-grid"><div className="panel placeholder-panel"><div className="skeleton skeleton--wide" /><div className="skeleton skeleton--title" /><div className="skeleton skeleton--body" /><div className="skeleton skeleton--body skeleton--short" /><div className="placeholder-note"><Sparkles size={16} /><span>{page === "crisis" ? "Replay controls and coverage race will appear here." : "This screen is scaffolded and ready for the frozen API contract."}</span></div></div><div className="panel checklist-panel"><div className="panel-header"><strong>Screen checklist</strong><ShieldCheck size={17} className="icon-green" /></div>{["Typed response boundary", "Loading and error states", "Evidence before action", "Fixture-backed demo"].map((item, index) => <div className="check-row" key={item}><span className={index < 2 ? "check check--done" : "check"}>{index < 2 ? "✓" : ""}</span>{item}</div>)}</div></div>; }

function ConfigPanel({ onClose }: { onClose: () => void }) { return <div className="overlay"><aside className="config-panel"><div className="config-header"><div><div className="eyebrow">Runtime controls</div><h2>Live config</h2></div><button className="icon-button" onClick={onClose} aria-label="Close config"><X size={19} /></button></div><p className="config-intro">Preview a constraint change before it reaches the valuation surface.</p><div className="preset-grid"><button className="preset"><strong>95% coverage</strong><span>Higher protection</span></button><button className="preset"><strong>AA-only cell</strong><span>Focus calibration</span></button><button className="preset"><strong>Lower lot size</strong><span>More observations</span></button></div><div className="config-group"><div className="group-label">Instant changes</div><label className="setting-row"><span><strong>Target coverage</strong><small>Changes the stored quantile</small></span><select defaultValue="90%"><option>80%</option><option>90%</option><option>95%</option></select></label><label className="setting-row"><span><strong>Conformal tracker</strong><small>Adapts after new trades</small></span><input type="checkbox" defaultChecked /></label></div><div className="config-group"><div className="group-label">Needs rerun</div><div className="locked-setting"><span><strong>Market scenario</strong><small>Cold setting · model must retrain</small></span><code>make run YUBI__market__scenario=...</code></div></div><div className="config-preview"><div><span className="eyebrow">Preview diff</span><strong>Apply to see real response metrics</strong></div><div className="diff-grid"><span>Coverage <b>90% → 95%</b></span><span>Width <b>+12 bp</b></span><span>Review tier <b>+8 bonds</b></span></div></div><div className="config-actions"><button className="button button--ghost" onClick={onClose}>Cancel</button><button className="button button--primary">Preview change</button></div></aside></div>; }

function Tour({ onClose }: { onClose: () => void }) { return <div className="tour-backdrop"><div className="tour-card"><div className="tour-icon"><Sparkles size={22} /></div><div className="eyebrow">Guided demo · 1 of 8</div><h2>Start with the evidence</h2><p>Drishti connects a fair-value estimate to the trade history, model adjustment and calibrated band behind it.</p><div className="tour-progress"><i /><i /><i /><i /><i /><i /><i /><i /></div><div className="tour-actions"><button className="button button--ghost" onClick={onClose}>Exit</button><button className="button button--primary" onClick={onClose}>Next <ChevronRight size={15} /></button></div></div></div>; }

export { App, pages, titles };
