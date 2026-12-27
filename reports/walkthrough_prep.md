# Walkthrough Prep

**1. A cleaning decision.** Refund rows (`status = REFUNDED`, negative `gmv`, `order_id` ending `-R`)
are **not** dropped as noise and **not** counted as standalone orders. They are separated into a
`refunds` table keyed by the base `order_id` (the `-R` suffix stripped), so refunded GMV feeds Q2/Q9
without polluting delivered-order counts. Deduplication happens **before** joining
`experiment_assignment.csv` or aggregating refunds, so a duplicate can never double-count a user.

**2. How margin was computed.** Net revenue = `0.22 x (GMV - discount) + delivery_fee`. Contribution
margin/order = net revenue - rider cost (by hour from `cost_rider_by_hour.csv`) - packaging (₹7) -
night store cost. Night store cost = ₹2,300 per **night-enabled store-night since launch**, allocated
over that store-night's night orders; a `store_id x night_date` spine guarantees store-nights with
**zero** orders still carry the ₹2,300, which is what makes the night number honest. Precedence:
`cost_sheet.json` overrides `cost_rider_by_hour.csv`.

**3. Could the experiment result be wrong?** Yes, plausibly. Risks: a **novelty effect** inflating
early lift; **SRM/balance** failures (if assignment isn't ~50/50, or groups differ on city/pre-launch
behaviour, lift is confounded); **spillover** between users in the same city; and **marginal** users
driving conversion without real habit. The readout therefore reports SRM chi-square, city and
pre-launch balance, 95% CIs, and a week-by-week novelty trend — treat a positive lift as a hypothesis
to re-test, not proof.
