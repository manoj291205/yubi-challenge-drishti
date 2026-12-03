import { useMemo, useState } from "react";
import { parseBatch } from "../lib/batch";
import { Button } from "./Button";

export function BatchWorkspace() {
  const [input, setInput] = useState("");
  const parsed = useMemo(() => parseBatch(input), [input]);
  return <section className="batch-workspace" data-tour="batch-input">
    <div className="panel card">
      <h2>Holdings</h2>
      <p>Paste CSV rows with <code>isin,face_inr</code>. Invalid rows stay client-side and are not sent.</p>
      <textarea value={input} onChange={(event) => setInput(event.target.value)} placeholder="isin,face_inr" rows={7} aria-label="Portfolio holdings CSV" />
      <div className="batch-actions"><span>{parsed.holdings.length} valid · {parsed.errors.length} invalid</span><Button disabled={!parsed.holdings.length}>Value holdings</Button></div>
      {parsed.errors.length > 0 && <ul className="batch-errors" aria-label="Invalid holdings">{parsed.errors.map((error) => <li key={`${error.line}-${error.raw}`}><strong>Line {error.line}:</strong> {error.reason}</li>)}</ul>}
    </div>
    <div className="panel card"><h2>Results</h2><p>Valuation results and NAV range will appear after the contract-backed endpoint is available.</p></div>
  </section>;
}
