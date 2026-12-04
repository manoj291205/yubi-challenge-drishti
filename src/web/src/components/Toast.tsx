import { X } from "lucide-react";
import type { ReactNode } from "react";

export function Toast({ message, dismiss, action }: { message: string; dismiss: () => void; action?: ReactNode }) {
  return <div className="toast">
    <span role="status">{message}</span>
    {action}
    <button type="button" aria-label="Dismiss notification" onClick={dismiss}><X size={15} aria-hidden="true" /></button>
  </div>;
}
