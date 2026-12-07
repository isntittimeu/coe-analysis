# COE Analysis Dashboard

Interactive analysis and prediction of EU Late Slam COEs — **approved COEs only**: 2,874 across 87 sites over 17 months (Jul 2025 – Nov 2026). Saved/revised/sent COEs (1,166 of 4,040) are deprecated and excluded. Updated 7 Dec 2026.

## Dashboards

Open in any browser — standalone, no server needed:

- **`index.html`** — Historical analysis dashboard (trends, categories, sites, heatmap, right-first-time)
- **`predictions.html`** — Predictive analysis (site watch-list, root cause chains, prevention actions)

## Predictive Model
Model uses 4-week rolling features (event count, execution/dwell/mechanical/staffing counts, night shift proportion, trend) to predict next-week COE probability per site.

| Version | Data | Test window | Accuracy | Naive | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| v2.1 (7 Dec 2026) | Approved only, Jul 25–Nov 26 | W35–W49 (Sep–Nov 26) | 70.3% | **76.9%** | 40.9% | 64.5% | 0.50 |
| v2 (16 Nov 2026) | Approved only, Jul 25–Oct 26 | W31–W44 | 72.7% | 77.6% | 42.8% | 65.4% | 0.52 |
| v1 (Aug 2026) | All statuses, Jul 25–Aug 26 | — | 78% | — | 78% | — | — |

The model does **not** beat the naive "always predict no COE" baseline on approved-only data — use the risk table as a **watch-list**, not a forecast.

**Charts included:**
- Monthly trend (approved COEs + total units)
- Category breakdown (pie)
- Shift distribution (pie)
- Top 10 root causes (bar)
- What changed: root causes per month, Jul 25–Apr 26 vs May–Nov 26 (bar)
- Top 15 sites by approved COEs (column + spline)
- Category × Month heatmap
- Revisions to approval by month (right-first-time trend)

**Predictions page includes:**
- Site watch-list (top 15) going into December 2026
- Root cause mechanism frequency (mined from 2,866 approved Five Whys texts)
- Co-occurring mechanism pairs
- 6 common failure chains with prevention actions
- Predictive feature importance

## Root Cause Chains (from approved Five Whys text mining)
1. **Pick/Pack Imbalance → Buffer → Late Slams** (57% of approved COEs mention C7/buffer build-up)
2. **Late Pick / Pick SLA Miss** (36%)
3. **TRB Activation → Labour Redeployment → Throughput Drop** (27%)
4. **TSO / Trans Capacity → Under-picked Arcs** (17%)
5. **Ship Sorter Recirculation → Downstream Block** (13%, highest severity)
6. **Post-Break Ramp → Pick/Pack Desync** (5%)

## Key Findings

| Metric | Value |
|--------|-------|
| Approved COEs | 2,874 |
| Total late slams | 8,305,563 |
| Avg per COE | 2,890 units |
| Sites affected | 87 |
| Top category | Execution (45%) |
| Top root cause | Dwell Management (526) |
| Worst shift | Night (64%) |
| Worst month | March 2026 by units (1.67M) · Nov 2025 by count (272) |
| Most frequent site | LCY3 (237) · most units ERF1 (881K) |
| Highest impact/COE | Fire Evacuation (10,166) · Ship Sorter (8,628) · Network SEV1 (8,108) |
| Right first time | 56% (409 of 730 with revision recorded) · Nov 2026 45% |

## Insights

1. **Nov 2026 = 265 approved** — highest month of 2026 by count, and still rising as Nov COEs get approved
2. **Transshipment stayed high** — 63 approved in Oct, 61 in Nov (previous high 40); TSO - Trans Cap now #4 root cause
3. **System/Software Error at a new high** — 34 approved in Nov
4. **Execution still dominates** — Dwell, Staffing, Rate = 42% of approved COEs
5. **Night shift** = 64%; late shift has highest avg impact (3,543 units)
6. **Right first time falling** — 51% in May–Nov 2026; Nov avg 2.32 revisions, the worst month

## Data Sources

Built from 17 monthly ECFT CSV exports, read recursively from `OneDrive - amazon.com\Documents\COE\`:
- `COE 2025\late_slam_coe_data*.csv` (Jul–Dec 2025)
- `COE 2026\<n> late_slam_coe_data_*.csv` (Jan–Apr 2026) and `COE 2026\<n> late_slam_coe_all *.csv` (May 2026 onwards, full re-export)

De-duplicated by COE ID (highest revision kept), filtered to `coe_status = approved`. Data not included in this repo for confidentiality.

## Tech

- [Highcharts](https://www.highcharts.com/) — interactive charts
- Responsive design — works on mobile
- Dark mode support (follows system preference)
