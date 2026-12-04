import { X } from "lucide-react";

export function Toast({ message, dismiss }: { message: string; dismiss: () => void }) {
  return <div className="toast">
    <span role="status">{message}</span>
    <button type="button" aria-label="Dismiss notification" onClick={dismiss}><X size={15} aria-hidden="true" /></button>
  </div>;
}
