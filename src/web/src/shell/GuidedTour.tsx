import { useEffect, useState } from "react";
import { TourStep } from "../components/TourStep";

export const tourSteps = [
  { path: "/bond", anchor: "price-hero", title: "Fair price today", copy: "One fair price, and a range you can check." },
  { path: "/bond", anchor: "waterfall", title: "Why this price", copy: "See how the market move and model adjustment contribute to the result." },
  { path: "/bond", anchor: "quote", title: "Is this quote fair?", copy: "Compare a platform quote with the fair interval." },
  { path: "/calibration", anchor: "reliability", title: "Promised vs actual", copy: "Compare promised coverage with observed trades." },
  { path: "/calibration", anchor: "config", title: "Live config", copy: "Preview a stricter coverage promise." },
  { path: "/calibration", anchor: "calibration-kpis", title: "Calibration results", copy: "The config hash identifies the promise used to compute these metrics." },
  { path: "/crisis", anchor: "replay-chart", title: "Coverage race", copy: "See how each approach behaves after the shock." },
  { path: "/crisis", anchor: "replay-recovery", title: "Back to target", copy: "Compare observed recovery with the prediction." },
  { path: "/batch", anchor: "batch-kpis", title: "Portfolio valuation", copy: "See the valuation range and which bonds were left out." },
] as const;

export function GuidedTour({ index, next, back, exit }: { index: number; next: () => void; back: () => void; exit: () => void }) {
  const step = tourSteps[index];
  const [target, setTarget] = useState<DOMRect>();
  useEffect(() => {
    if (!step) return;
    const selector = `[data-tour="${step.anchor}"]`;
    let focused: HTMLElement | null = null;
    const measure = () => {
      const panel = document.querySelector<HTMLElement>(selector);
      if (panel && focused !== panel) panel.scrollIntoView({ block: "nearest" });
      focused = panel;
      setTarget(panel?.getBoundingClientRect());
    };
    const observer = new MutationObserver(() => {
      if (document.querySelector(selector) !== focused) measure();
    });
    measure();
    observer.observe(document.body, { childList: true, subtree: true });
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, { passive: true });
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure);
    };
  }, [step]);
  if (!step) return null;
  const width = 320;
  const left = target ? Math.min(window.innerWidth - width - 16, target.right + 16) : (window.innerWidth - width) / 2;
  const top = target ? Math.max(72, Math.min(target.top, window.innerHeight - 225)) : 120;
  return <div className={target ? "guided-tour" : "guided-tour guided-tour--unavailable"}>
    {target && <div className="guided-ring" aria-hidden="true" style={{ left: target.left - 6, top: target.top - 6, width: target.width + 12, height: target.height + 12 }} />}
    <div className="guided-popover" style={{ left: Math.max(8, left), top }}>
      <TourStep title={step.title} copy={target ? step.copy : "This panel is unavailable in the current view."} step={index + 1} total={tourSteps.length} onNext={next} onBack={back} onExit={exit} />
    </div>
  </div>;
}
