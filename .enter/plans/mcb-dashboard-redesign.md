# Metabolic Circuit Breaker Dashboard Redesign Plan

## Context
The user wants to redesign the existing MCB dashboard with a modern dark navy + electric green color scheme featuring a Bloomberg terminal aesthetic. The current implementation has basic functionality in place with patient/insurer views, food logging, score tracking, and Clerk authentication. The API backend provides all necessary data endpoints.

## Design System Changes

### 1. Update `web/app/globals.css`
**Goal:** Implement dark navy + electric green color scheme with glassmorphism support

**Changes:**
- Replace current color variables with navy + electric green palette
- Add glassmorphism utilities (backdrop blur, translucent backgrounds, subtle gradients)
- Add green accent colors for primary actions and highlights
- Define gradient variables for card backgrounds
- Add subtle glow effects for premium feel
- Include responsive typography tokens

**Color Palette:**
- Background: Deep navy (#0a0f1e, #0d1321)
- Panels: Semi-transparent navy with blur (rgba(15, 23, 42, 0.7))
- Electric green: #00ff88 (primary accent)
- Green variations: #00dd77, #00cc66 (hover states)
- Borders: rgba(0, 255, 136, 0.15)
- Text: Slate grays for hierarchy

### 2. Update `web/tailwind.config.ts`
**Goal:** Extend Tailwind with custom utilities for the new design system

**Changes:**
- Add green accent color palette
- Add glassmorphism backdrop-blur utilities
- Add custom gradient utilities
- Keep existing band colors (normal/prediabetic/diabetic)
- Add animation utilities for smooth transitions

## Component Development

### 3. Create New Components

#### **`web/components/MetabolicHealthScore.tsx`**
Circular gauge showing 0-100 score with:
- Large circular progress ring (electric green fill)
- Center numeric score display
- Risk band label below
- Animated transitions
- Responsive sizing

#### **`web/components/InsuranceCreditCounter.tsx`**
Live credit counter showing:
- Large dollar amount saved this month
- Animated counter with green glow
- Small comparison text ("vs baseline")
- Subtle pulsing animation on updates

#### **`web/components/RiskTrendChart.tsx`**
30-day line chart using recharts:
- Single line showing rolling score trend
- Dark navy grid
- Electric green line with glow
- Tooltip on hover
- Responsive container

#### **`web/components/FoodPurchaseFeed.tsx`**
Redesigned food log with metabolic impact tags:
- Card-based layout instead of table
- Color-coded tags: green (low impact), yellow (medium), red (high)
- Item name, merchant, timestamp
- Impact score badge
- Collapsible reasoning section
- Glassmorphism cards

#### **`web/components/RiskDivergenceChart.tsx`**
Before/after projection chart:
- Two diverging lines starting from same point
- Red line: "Current Path" trending up to ESRD
- Green line: "Your Path With MCB" trending down
- Cost annotations on endpoints
- Time labels on X-axis (months)
- Dramatic visual contrast

#### **`web/components/PrivacySplitPanel.tsx`**
Side-by-side comparison:
- Left: "What your insurer sees" - green checkmark + compliance score only
- Right: "What stays private" - blurred grocery list with lock icon
- Clear visual separation
- Zero-knowledge badge

#### **`web/components/ComplianceTable.tsx`**
Population table for insurer view:
- Anonymized patient IDs
- Compliance score column
- Predicted claim reduction (% and $)
- MLR improvement %
- Sortable columns
- Dense data layout
- No raw health data exposed

## Page Implementations

### 4. Redesign `web/app/(patient)/dashboard/page.tsx`

**New Layout:**
```
Header (brand + navigation + user button)
↓
3-column grid (lg screens):
  - MetabolicHealthScore (circular 0-100)
  - InsuranceCreditCounter ($ saved this month)
  - RiskTrendChart (30-day mini trend)
↓
Full-width FoodPurchaseFeed (recent purchases with tags)
```

**Features:**
- Keep existing useApi hook for data loading
- Keep socket.io real-time updates
- Replace ScoreGauge with MetabolicHealthScore
- Replace PremiumSavingsCard with InsuranceCreditCounter
- Remove ManualFoodForm and KnotLinkButton from main view (move to secondary screen)
- Use FoodPurchaseFeed instead of FoodLogTable

### 5. Create `web/app/(patient)/dashboard/risk-trajectory/page.tsx`

**New Page:**
- Header with back link to dashboard
- Hero section with dramatic text:
  - "Current Path: ESRD in 18 months — $94,000/year"
  - "Your Path With MCB: Risk reduced 40% — saving $67,000"
- RiskDivergenceChart (main visual)
- Calculation explanation cards below

**Data:**
- Calculate from user profile baseline_A1C and current rolling_score
- Use ANNUAL_COST_BY_BAND from API to compute cost projections
- Time projection based on score trend velocity

### 6. Update `web/app/(insurer)/insurer/page.tsx`

**Changes:**
- Replace member list section with ComplianceTable component
- Remove direct display of emails and A1C values
- Show only: anonymized IDs, compliance scores, projected savings, MLR improvement
- Add "Zero-Knowledge Verified" badge in header
- Keep cohort-level metrics at top
- Update styling to match new design system

### 7. Create `web/app/(patient)/dashboard/privacy/page.tsx`

**New Page:**
- Header with "Privacy Shield" title
- PrivacySplitPanel component (main content)
- Explanation section below:
  - How zero-knowledge verification works
  - What data is encrypted
  - What signals are shared with insurer
  - Compliance verification process
- Link back to dashboard

## Styling Standards

**All components must:**
- Use glassmorphism: `bg-white/5 backdrop-blur-xl border border-white/10`
- Apply rounded corners: `rounded-xl` or `rounded-2xl`
- Use electric green (`text-green-400` or custom `text-electric`) for accents
- Include subtle gradients in backgrounds
- Support dark mode only (no light mode)
- Be mobile-responsive with proper breakpoints
- Use lucide-react icons (never emoji)
- Apply smooth transitions: `transition-all duration-300`

**Typography:**
- Headers: `font-semibold tracking-tight`
- Metrics: `text-4xl font-bold tabular-nums`
- Labels: `text-xs uppercase tracking-wider text-slate-400`
- Body: `text-sm text-slate-300`

**Glassmorphism Cards:**
```tsx
className="bg-slate-900/70 backdrop-blur-xl border border-green-500/20 rounded-xl p-6 hover:border-green-500/40 transition-all"
```

## API Integration

**No API changes needed.** Existing endpoints provide all required data:
- `/patient/dashboard` - score, premium, events
- `/patient/trends?days=30` - historical scores
- `/insurer/cohort` - cohort metrics
- `/insurer/members` - member list

**For Risk Trajectory calculations:**
- Use client-side computation from existing data
- baseline_A1C from user profile → baseline risk
- current rolling_score → current risk  
- Project forward using score velocity from trends
- Use ANNUAL_COST_BY_BAND constants (replicate from API)

## Navigation Updates

### Update navigation links:
- Dashboard header: add "Risk Trajectory" and "Privacy" links
- Insurer header: emphasize "Zero-Knowledge Verified"
- Keep existing Clerk UserButton integration

## File Structure Summary

**New files to create:**
```
web/components/MetabolicHealthScore.tsx
web/components/InsuranceCreditCounter.tsx
web/components/RiskTrendChart.tsx
web/components/FoodPurchaseFeed.tsx
web/components/RiskDivergenceChart.tsx
web/components/PrivacySplitPanel.tsx
web/components/ComplianceTable.tsx
web/app/(patient)/dashboard/risk-trajectory/page.tsx
web/app/(patient)/dashboard/privacy/page.tsx
```

**Files to modify:**
```
web/app/globals.css (design system)
web/tailwind.config.ts (custom utilities)
web/app/(patient)/dashboard/page.tsx (redesign)
web/app/(insurer)/insurer/page.tsx (update for compliance focus)
```

**Files to keep as-is:**
```
web/lib/api.ts (no changes)
web/lib/socket.ts (no changes)
web/lib/utils.ts (may add helper functions)
web/app/layout.tsx (no changes)
```

## Verification

**Test checklist:**
1. Design system colors render correctly (navy + green)
2. Glassmorphism effects visible (blur, transparency)
3. All components are mobile responsive
4. Real-time updates work via socket.io
5. Patient Dashboard shows: circular score, credit counter, 30-day trend, food feed
6. Risk Trajectory page shows diverging paths with cost projections
7. Insurer View shows compliance table with anonymized data only
8. Privacy Shield page renders split panel correctly
9. Navigation links work between all pages
10. No emoji characters appear anywhere
11. All icons use lucide-react
12. Data loads correctly from API
13. No console errors

## Key Principles
- **No backend changes** - pure frontend redesign
- **Reuse existing API data** - no new endpoints
- **Data-dense but clean** - Bloomberg terminal aesthetic
- **Mobile-first responsive** - works on all screen sizes
- **Real-time updates preserved** - keep socket.io integration
- **Zero stock photos** - only icons and data visualizations
- **Glassmorphism everywhere** - modern, premium feel
