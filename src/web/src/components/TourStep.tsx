import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import type { ReactNode } from "react";
import { Button } from "./Button";

export function TourStep({ title, copy, step, total, onBack, onNext, onExit, action }: {
  title: string;
  copy: string;
  step: number;
  total: number;
  onBack: () => void;
  onNext: () => void;
  onExit: () => void;
  action?: ReactNode;
}) {
  const reducedMotion = useReducedMotion();
  const isLast = step === total;
  return (
    <motion.section aria-label="Guided demo" className="tour panel" initial={reducedMotion ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }} transition={{ duration: reducedMotion ? 0 : 0.18 }}>
      <div className="dialog-heading">
        <span>Guided demo · {step} of {total}</span>
        <Button variant="quiet" aria-label="Exit guided demo" onClick={onExit}><X size={18} /></Button>
      </div>
      <div aria-live="polite"><h2>{title}</h2><p>{copy}</p></div>
      <div className="tour-actions">
        <Button disabled={step === 1} onClick={onBack}><ChevronLeft size={16} /> Back</Button>
        {action}
        <Button variant="primary" onClick={onNext}>{isLast ? "Finish" : "Next"} <ChevronRight size={16} /></Button>
      </div>
    </motion.section>
  );
}
