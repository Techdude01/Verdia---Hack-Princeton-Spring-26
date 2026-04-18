
Band rules are in mlr.py:
A1C 6.5 or higher -> diabetic
A1C 5.7 to 6.4 -> prediabetic
Below 5.7 -> normal
Then each band maps to an annual cost estimate:
normal: 5,500
prediabetic: 9,000
diabetic: 13,500

Why negative -74,000 happens (what is actually happening)
The formula is:
savings = baseline claims - projected claims
This is in mlr.py.
So if you see -74,000, it means projected claims are 74,000 higher than baseline.
Plain English: with the current seeded cohort and current rolling scores, the model expects the insurer to pay more, not less.
So that number is not “good savings” in this run, it is a projected extra cost of 74,000 versus baseline.

A negative number like `-$74,000` means MCB's risk-aware pricing is projected to *reduce* total annual claims by $74k versus if nothing changed. The insurer pays out less.

Projected claims = same sum, but using the *rolling-score-adjusted* band (i.e., what band Gemini's scoring puts them in *today* after food behavior is factored in).
5. **Savings** = baseline claims − projected claims.


Avg Rolling Score (0 = best · 100 = worst)

The average of every patient's current 7-day exponentially-decayed metabolic risk score.

**How a single patient's score works** (`api/app/scoring/`):

- Each food event is sent to Gemini, which returns a `metabolic_risk_score` 0–100.
- Recent events are weighted more heavily (exponential decay over 7 days).
- The weighted average becomes the patient's `rolling_score`.
- 0 = eating perfectly (low glycemic impact), 100 = worst possible diet.
Inside those 7 days, it also uses decay weighting, so yesterday matters more than 6 days ago.


MLR Delta — `−24.67pp` (projected vs baseline)
**MLR** = Medical Loss Ratio = claims paid out ÷ premiums collected. It's the core profitability metric insurers watch. If MLR = 0.80, insurer spends 80 cents on claims for each 1 dollar premium.

WHat is Premium: You pay the insurer a fixed amount (monthly or yearly) to stay covered.
In return, insurer pays medical claims when covered events happen.
Premium is assumed as $6,000 per member per year in api/app/insurance/mlr.py.

Claims are “money going out.”
MLR compares those two:
low MLR = less payout vs premium (better for insurer)
high MLR = more payout vs premium (worse for insurer)

Baseline MLR: claim ratio before MCB effect (the “old scenario”).
Projected MLR: claim ratio after applying current MCB-adjusted risk bands (the “new scenario”).
MLR = claims paid / premium collected

MLR delta = baseline MLR - projected MLR
So insurer is expected to pay a larger share of premium dollars as claims.

So -24.67pp means projected is 24.67 percentage points higher than baseline. so basically, you paid more claims that baseline, so in loss or insurance. 
Example math:

Baseline MLR = 0.70

For every $1 premium collected, insurer pays $0.70 in claims.
Money left after claims = $0.30
Projected MLR = 0.9467

For every $1 premium collected, insurer pays $0.9467 in claims.
Money left after claims = $0.0533
What changed:

Extra claims paid per $1 premium = 0.9467 - 0.70 = 0.2467
That is 24.67 cents more per $1
This is why delta is -24.67 percentage points (baseline minus projected)

insurer is expected to pay a bigger share of premium dollars as claims under the projected scenario. That is worse profitability.


