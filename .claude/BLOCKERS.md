# Blocker log

The coding session appends an entry here whenever it stops under CLAUDE.md §9.5. The fixer (Opus, or the owner) fills in "Resolution" and marks the entry RESOLVED.

Template:
```
## B-<n> · <short title> · OPEN
- Milestone / task:
- Time (IST):
- What I was doing:
- Exact error / failing test (copy output):
- What I tried (each attempt + result):
  1.
  2.
  3.
- Files touched:
- Best guess at the cause:
- Why I stopped: (3 failed attempts | test/number temptation | mandate at risk | spec ambiguity | §3/contract change | environment/git/push)
- Cut-list impact if unresolved:
### Resolution (filled by fixer)
- Root cause:
- Fix (commit):
- Guarding test:
- AI-bug log entry: (id or n/a)
```

---

## B-1 · LightGBM rejects monotone_constraints with the quantile objective · RESOLVED
- Milestone / task: M5, `model.py` (§3.9 `monotone_constraints` +1 on rating notch, `monotone_constraints_method='intermediate'`, I7)
- Time (IST): Fri 4 Dec 2026, about 11:30
- What I was doing: first fit of the three quantile boosters on the sample feature rows.
- Exact error: `lightgbm.basic.LightGBMError: Cannot use ``monotone_constraints`` in quantile objective, please disable it.` (LightGBM 4.7.0, the pinned version)
- What I tried: 1. Confirmed the error comes from the objective, not from my other params: with the two monotone keys removed the same fit runs (0.24 s per month, byte-identical across two fits, 0 to 1% quantile crossings before sorting).
- Files touched: `src/valuation/{features,baselines,model}.py`, `config.py`, `config/default.yaml` (committed on local branch `wip/m5-model`, not on main, not pushed)
- Best guess at the cause: LightGBM does not implement monotone constraints for the quantile objective, so §3.9 cannot be met as written.
- Why I stopped: §3 algorithm change needed (§9.5 rule 5). The invariant it was meant to give (I7: a one-notch downgrade never lowers the median spread) still has to hold.
- Options for the owner:
  A (recommended): monotone rearrangement at predict time. For each row, predict at every notch with all other features fixed, then take the running maximum along the notch axis. This gives I7 exactly for any model, at up to 14 predictions per row (batch-friendly). The three quantiles are then sorted per row as before.
  B: train without the constraint and test I7 empirically. It is a metamorphic test and would fail on some rows, so I do not recommend it.
  C: drop I7 from the spec. Not recommended; it is a named invariant and a defense story.
- Cut-list impact if unresolved: M5 and M6 cannot finish; the pricing, features and baseline code is written and waiting.
### Resolution (filled by fixer)
- Root cause: LightGBM does not implement monotone constraints for the quantile objective.
- Fix (commit): owner approved option A on 4 Dec 2026. Each row is predicted at every notch and the residual quantiles take a running maximum from the best notch to the worst, so a worse rating never lowers a quantile. CLAUDE.md §3.9 and PSEUDOCODE M5 updated.
- Guarding test: `tests/unit/test_model.py::test_I7_*`
- AI-bug log entry: n/a
