# COE Analysis Dashboard

Interactive analysis and prediction of EU Late Slam COEs — 2,811 events across 88 sites over 14 months (Jul 2025 – Aug 2026).

## Dashboards

Open in any browser — standalone, no server needed:

- **`index.html`** — Historical analysis dashboard (trends, categories, sites, heatmap)
- **`predictions.html`** — Predictive analysis (risk scores, root cause chains, prevention actions)

## Predictive Model
Model uses 4-week rolling features (event count, execution/dwell/mechanical rates, night shift proportion, trend) to predict next-week COE probability per site. Accuracy: 78%, Precision: 78%.

**Charts included:**
- Monthly trend (events + total units)
- Category breakdown (pie)
- Shift distribution (pie)
- Top 10 root causes (bar)
- Top 15 sites by events (column + spline)
- Category × Month heatmap

**Predictions page includes:**
- Next-week risk scores for all sites
- Root cause mechanism frequency (mined from 2,801 Five Whys texts)
- Co-occurring mechanism pairs
- 5 common failure chains with prevention actions
- Predictive feature importance

## Root Cause Chains (from Five Whys text mining)
1. **Pick/Pack Imbalance → Buffer → Late Slams** (57% of COEs)
2. **TRB Activation → Labour Redeployment → Throughput Drop** (30%)
3. **Ship Sorter Recirculation → Downstream Block** (14%, highest severity)
4. **Post-Break Ramp → Pick/Pack Desync** (6%)
5. **Late Pick / Pick SLA Miss** (38%)

## Key Findings

| Metric | Value |
|--------|-------|
| Total events | 2,811 |
| Total late slams | 7,867,729 |
| Avg per event | 2,801 units |
| Sites affected | 88 |
| Top category | Execution (49%) |
| Top root cause | Dwell Management (20%) |
| Worst shift | Night (66% of events) |
| Worst month | March 2026 (1.74M units) |
| Most frequent site | LCY3 (276 events) |
| Highest impact/event | Ship Sorter (avg 10,316 units) |

## Insights

1. **Execution dominates** — Dwell Management + Staffing cover 75% of Execution events
2. **Night shift** has highest volume AND highest severity (3,030 avg units)
3. **LCY3** has nearly double the events of any other site
4. **Mechanical events** are rare but costly — Ship Sorter averages 10,316 units/event
5. **March 2026** was the worst month — investigate what drove the spike

## Data Sources

Built from 14 monthly ECFT CSV exports (`late_slam_coe_data_*.csv`). Data not included in this repo for confidentiality.

## Tech

- [Highcharts](https://www.highcharts.com/) — interactive charts
- Responsive design — works on mobile
- Dark mode support (follows system preference)
