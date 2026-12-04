# 0004 · DuckDB ASOF joins for the point-in-time store

**Status:** accepted (M4)

**Context.** The most damaging bug in a pricing backtest is look-ahead. Features for date d may use only rows dated before d, ratings included.

**Decision.** Keep eligible daily spreads and rating events in an in-process DuckDB and join with `ASOF` and a strict `>`. `pandas.merge_asof(allow_exact_matches=False)` is the oracle in the tests; shuffled input must give identical output (I5). Every query runs on its own cursor, because a shared connection raised `ResourceInUseException` under concurrent requests (A-16).

**Consequences.** No external database and nothing to configure. The live feed rebuilds the store per eligible print (about 1.5 s), which limits ingest throughput; an incremental update is the stated improvement.
