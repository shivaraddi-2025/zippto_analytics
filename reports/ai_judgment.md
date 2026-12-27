# AI Judgment

**Where AI helped.** Scaffolding the pipeline (clean -> margin -> SQL -> experiment -> dashboard),
drafting the store-night-spine SQL, and enumerating the data-mess checklist (UTC vs IST, `-R` refund
rows, city spelling variants, test flags) faster than manual review.

**How I checked it.** Every AI-produced number was re-derived independently: the raw UTC count and
duplicate count were recounted directly from `orders.csv`; the cleaned row count and since-launch GMV
were reconciled across Python output, the DuckDB SQL and the dashboard (see `src/reconcile.py`
assertions); the margin formula was recomputed by hand on a single order; and night/day bucketing was
re-verified after the UTC->IST conversion.

**One specific place AI was wrong.** An early draft bucketed night/day **before** converting the
`legacy_pos` UTC timestamps to IST. That mis-assigned every `legacy_pos` row (~a quarter of the data)
to the wrong hour band, inflating apparent night volume. Fix: convert UTC->IST (+05:30) **first**, then
apply the `00:00–03:59:59` IST rule. Caught by reconciling the night-share percentage against a manual
IST-correct recount.
