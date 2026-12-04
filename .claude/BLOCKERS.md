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

## B-2 · M7 CP2: I11 fails on real unions, recovery metric and anchor need owner decisions
- Status: RESOLVED (4 Dec 2026, CP2)
- Exact result: with true rating-bucket and staleness-bucket unions the shipped tracker band under-covers the union `all | 60d+` (coverage 0.874, n=1052, Clopper-Pearson upper 0.893 < 0.90); the static split band fails six groups (three 60d+ cells, `A | all`, `AA | all`, `all | 60d+`). The old I11 passed only because its "unions" were the cells again (A-14).
- Files touched: `src/valuation/{stats,backtest,crisis,pipeline,engine,config}.py`, `config/default.yaml`, tests, `docs/BENCHMARKS.md` (committed on local branch `wip/m7-backtest`, not on main, not pushed, not tagged)
- Why I stopped: §9.5 rules 5 and 6 (algorithm and test-spec change needs the owner).
- Options for the owner:
  1. I11: (a) carry the tracker state across monthly refits (likely cause: it restarts each month and sees about 15 rows per stale cell); (b) add a multiplicity correction (about 24 groups at 5%; Bonferroni passes the tracker `all | 60d+` but not static `AA | 60d+`); (c) accept and document the stale-bucket shortfall.
  2. OQ-30: approve I11 on the shipped (tracker) band instead of the static band, and `backtest.start` 2018-08-01.
  3. D-8: predicted recovery (misses of one cell) and observed recovery (pooled trades, 50-trade window, tolerance 2 pp) are not comparable; choose a per-cell or window-aware measure.
  4. The model loses to B0 (MAE 32.6 vs 28.7 bp, Diebold-Mariano p=0.008) because the §3.7 index move is noisy (anchor MAE 35.6 vs last spread 21.2 bp on anchored rows). Change the anchor spec (median of per-bond changes, or shrink the move) or report it honestly.
- Cut-list impact if unresolved: M7 cannot be tagged; M8 (API) can start on the committed M6 only if the owner accepts building on an untagged M7.
### Resolution (filled by fixer)
- Root cause: the model's anchor carried the whole noisy 20-day index move, and the tracker restarted at each refit so stale cells never adapted.
- Fix (commit `m7-backtest`): owner approved option 1(a) and the OQ-30 items; the anchor carries a learned share of the move (`model.learn_move_weight`) and the tracker carries its correction across refits (`conformal.tracker.carry_over`). Result on the sample: shipped band coverage 0.902, no cell or union under-covered, model MAE 28.0 bp vs B0 28.7 (Diebold-Mariano p=0.010). The crisis recovery metric (item 3) is left as measured and reported.
- Guarding test: `tests/invariants/test_backtest_invariants.py::test_I11_*`, `tests/unit/test_model_config.py::test_move_weight_*`, `tests/unit/test_conformal.py::test_a_carried_tracker_*`
- AI-bug log entry: A-14
