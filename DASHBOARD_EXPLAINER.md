# Insurer Dashboard — Numbers & UI Explained

## The Clerk "You've created your first user!" notification

That toast/popup is from **Clerk** — the third-party authentication service this app uses for sign-in and user management. It appears the first time a user is created in your Clerk application. The message and the "Configure your application" link take you to the **Clerk Dashboard** (dashboard.clerk.com), where you can:

- **Configure your instance** — update branding, create user roles (like `patient` / `insurer`), change which social logins (Google, GitHub, etc.) are enabled.
- **View real-time data** — see sign-in activity, user profiles, and usage analytics.
- **Expand your authentication toolkit** — enable MFA (multi-factor auth) or Passkeys, customize your JWT claims, and configure webhooks.

This is entirely Clerk's onboarding flow; it is not part of the GlycoBridge app logic itself. You can dismiss it safely.

---

## Dashboard Numbers Explained

### Projected Savings — `-$74,000.00` (annual, cohort-wide)

The insurer's main win metric.

**How it's computed** (`api/app/insurance/mlr.py`):

1. Every patient has a `baseline_A1C` stored in their profile. That A1C maps them to a **baseline risk band** (normal / prediabetic / diabetic) *before* GlycoBridge.
2. Each band has a fixed annual medical cost constant (calibrated loosely against CDC/ADA numbers):
   - Normal → $5,500 / year
   - Prediabetic → $9,000 / year
   - Diabetic → $13,500 / year
3. **Baseline claims** = sum of costs using the *A1C-derived* band for every member.
4. **Projected claims** = same sum, but using the *rolling-score-adjusted* band (i.e., what band Gemini's scoring puts them in *today* after food behavior is factored in).
5. **Savings** = baseline claims − projected claims.

A negative number like `-$74,000` means GlycoBridge's risk-aware pricing is projected to *reduce* total annual claims by $74k versus if nothing changed. The insurer pays out less.

---

### Avg Rolling Score — `54.9` (0 = best · 100 = worst)

The average of every patient's current **7-day exponentially-decayed metabolic risk score**.

**How a single patient's score works** (`api/app/scoring/`):

- Each food event is sent to Gemini, which returns a `metabolic_risk_score` 0–100.
- Recent events are weighted more heavily (exponential decay over 7 days).
- The weighted average becomes the patient's `rolling_score`.
- 0 = eating perfectly (low glycemic impact), 100 = worst possible diet.

54.9 for the cohort means the average member is sitting in the middle of the risk range — leaning toward prediabetic behavior but not at the extreme.

---

### MLR Delta — `−24.67pp` (projected vs baseline)

**MLR** = Medical Loss Ratio = claims paid out ÷ premiums collected. It's the core profitability metric insurers watch. If MLR = 0.80, the insurer pays out 80 cents of every dollar in claims.

**How it's computed** (`api/app/insurance/mlr.py`):

```
baseline_MLR  = baseline_claims  / total_premium
projected_MLR = projected_claims / total_premium
MLR_delta     = (baseline_MLR - projected_MLR) × 100   [in percentage points]
```

A notional premium of $6,000/year per member is used (the app doesn't have real premium data, so this is a stand-in for demo purposes).

`−24.67pp` means: with GlycoBridge active, the insurer's projected MLR drops by ~25 percentage points versus the no-program baseline. That's a large improvement in profitability — the insurer is spending significantly less on claims relative to premiums collected.

The chart on the right ("Projected Annual Claims") visualizes this: the left bar is baseline claims, the right bar is projected claims with GlycoBridge. The right bar being *taller* in the screenshot means projected claims are actually *higher* in this seeded dataset — which would produce a negative savings number, consistent with the `-$74,000` figure shown (the insurer is projected to pay more, not less, with this particular seeded cohort's current scores).

---

## "Static Route" and the Lightning Bolt Button

The **lightning bolt** icon in the bottom-left of the screen is the **Claude Code** (or VS Code extension) UI element — it is **not** part of the GlycoBridge application. It's the icon for the Claude Code assistant running in your editor.

A **static route** in Next.js means a page/route that is pre-rendered at build time rather than on each request. In this app, routes like `/insurer` are **dynamic** (they fetch live data from the API), not static. If you saw "static route" in a build log or error, it typically means Next.js detected that a page could be pre-rendered but found a dynamic data dependency (like `useApi`) that prevents it.
