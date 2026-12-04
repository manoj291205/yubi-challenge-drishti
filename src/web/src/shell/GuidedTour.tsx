import { useEffect, useRef, useState } from "react";
import { useCrisisRecoveryTolerance } from "../api/hooks";
import { TourStep } from "../components/TourStep";
import { percentagePoints } from "../lib/format";

export const tourSteps = [
  { path: "/bond", anchor: "price-hero", title: "Fair price today", copy: "One fair price, and a range you can check." },
  { path: "/bond", anchor: "waterfall", title: "Why this price", copy: "See how the market move and model adjustment contribute to the result." },
  { path: "/bond", anchor: "quote", title: "Is this quote fair?", copy: "Check a quote just above the fair range to see how much you would overpay." },
  { path: "/calibration", anchor: "reliability", title: "Promised vs actual", copy: "Compare promised coverage with observed trades." },
  { path: "/calibration", anchor: "config-preview", title: "Live config", copy: "Compare the preview with the current promise. Apply the preset to see the live numbers update." },
  { path: "/calibration", anchor: "calibration-kpis", title: "Calibration results", copy: "Check the current promise and observed coverage. The status bar shows which configuration produced these numbers." },
  { path: "/crisis", anchor: "crisis-race", title: "Coverage race", copy: "Follow both ranges after the shock." },
  { path: "/crisis", anchor: "recovery", title: "Back to target", copy: "Compare observed recovery with the prediction." },
  { path: "/batch", anchor: "batch-kpis", title: "Portfolio valuation", copy: "See the valuation range and which bonds were left out." },
] as const;

export function GuidedTour({ index, next, back, exit }: {
  index: number; next: () => void; back: () => void; exit: () => void;
}) {
  const step = tourSteps[index];
  const recoveryTolerance = useCrisisRecoveryTolerance(step?.anchor === "crisis-race");
  const [target, setTarget] = useState<DOMRect>();
  const [timedOut, setTimedOut] = useState(false);
  const popover = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => popover.current?.focus({ preventScroll: true }));
    return () => window.cancelAnimationFrame(frame);
  }, [index]);
  useEffect(() => {
    if (!step) return;
    const selector = `[data-tour="${step.anchor}"]`;
    let focused: HTMLElement | null = null;
    const observerSize = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => measure());
    const measure = () => {
      const panel = document.querySelector<HTMLElement>(selector);
      if (focused !== panel) {
        observerSize?.disconnect();
        panel?.scrollIntoView?.({ block: "nearest" });
        if (panel) observerSize?.observe(panel);
        focused = panel;
      }
      const rect = panel?.getBoundingClientRect();
      const preset = step.anchor === "config-preview"
        ? document.querySelector('[data-tour="config-preset"]')?.getBoundingClientRect() : undefined;
      if (rect?.width && rect.height) {
        setTarget(preset ? new DOMRect(rect.left, Math.max(59, preset.top), rect.width, rect.bottom - Math.max(59, preset.top)) : rect);
      } else setTarget(undefined);
    };
    const observer = new MutationObserver(() => {
      if (document.querySelector(selector) !== focused) measure();
    });
    measure();
    const firstFrame = window.requestAnimationFrame(measure);
    const settled = window.setTimeout(measure, 240);
    const timeout = window.setTimeout(() => setTimedOut(true), 5000);
    observer.observe(document.body, { childList: true, subtree: true });
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, { capture: true, passive: true });
    return () => {
      observer.disconnect();
      observerSize?.disconnect();
      window.cancelAnimationFrame(firstFrame);
      window.clearTimeout(settled);
      window.clearTimeout(timeout);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [step]);
  if (!step) return null;
  const width = 320;
  const rightFits = target && target.right + width + 16 <= window.innerWidth;
  const leftFits = target && target.left - width - 16 >= 8;
  const left = target && rightFits ? target.right + 16 : target && leftFits ? target.left - width - 16
    : target ? Math.min(target.left + 16, window.innerWidth - width - 8) : (window.innerWidth - width) / 2;
  const top = target ? Math.max(72, Math.min(rightFits || leftFits ? target.top : target.bottom + 16, window.innerHeight - 225)) : 120;
  const copy = step.anchor === "crisis-race" && recoveryTolerance !== null
    ? `${step.copy} Recovery means rolling coverage gets back to within ${percentagePoints(recoveryTolerance, "long")} of the target.`
    : step.copy;
  return <div className={target ? "guided-tour" : "guided-tour guided-tour--unavailable"}>
    {target && <div className="guided-ring" aria-hidden="true" style={{ left: target.left - 6, top: target.top - 6, width: target.width + 12, height: target.height + 12 }} />}
    <div className="guided-popover" ref={popover} tabIndex={-1} style={{ left: Math.max(8, left), top }}>
      <TourStep title={step.title} copy={target ? copy : timedOut ? "This panel is unavailable. Continue to the next step." : "Waiting for this panel to load."}
        step={index + 1} total={tourSteps.length} onNext={next} onBack={back} onExit={exit} />
    </div>
  </div>;
}
