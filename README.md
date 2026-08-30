# COE Analysis Dashboard

Interactive analysis of EU Late Slam COE data — 2,811 events across 88 sites over 14 months (Jul 2025 – Aug 2026).

## Dashboard

Open `index.html` in any browser to view the interactive dashboard. It works standalone — no server needed.

**Charts included:**
- Monthly trend (events + total units)
- Category breakdown (pie)
- Shift distribution (pie)
- Top 10 root causes (bar)
- Top 15 sites by events (column + spline)
- Category × Month heatmap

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
