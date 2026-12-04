import { useState } from "react";
import { Button } from "./Button";

export function ConfigPanel({ onClose, onApply, initialAlpha }: {
  onClose: () => void; onApply?: (changes: Record<string, number>) => void; initialAlpha?: number;
}) {
  const [pending, setPending] = useState<Record<string, number>>(initialAlpha === undefined ? {} : { "conformal.alpha": initialAlpha });
  function preset(alpha: number) { setPending({ "conformal.alpha": alpha }); }
  return <section className="config-panel-content" data-tour="config">
    <p>Change classes, preview diffs and rollback history will appear when the config endpoint is connected.</p>
    <fieldset><legend>Judge presets</legend><div className="presets"><Button onClick={() => preset(0.05)}>95% coverage</Button><Button disabled>AA-only cell</Button><Button disabled>Lower lot size</Button></div></fieldset>
    <fieldset className="config-setting"><legend>Conformal alpha</legend><input type="number" min="0.01" max="0.2" step="0.01" value={pending["conformal.alpha"] ?? ""} onChange={(event) => setPending({ "conformal.alpha": Number(event.target.value) })} placeholder="Unavailable" /><small>Preview and apply are unavailable until the live config contract is present.</small></fieldset>
    <div className="config-actions"><Button onClick={onClose}>Close</Button><Button disabled={!Object.keys(pending).length || !onApply} onClick={() => onApply?.(pending)}>Apply</Button></div>
  </section>;
}
