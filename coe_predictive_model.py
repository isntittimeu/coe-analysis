# =============================================================================
# COE Predictive Model — 80/20 Time-Based Split
# =============================================================================
#
# WHAT: Predicts which EU sites will have Late Slam COE events next week,
#       based on rolling 4-week features from historical data.
#
# DATA: Monthly ECFT CSV exports, read from the COE folder subfolders:
#       COE\COE 2025\late_slam_coe_data*.csv   (Jul – Dec 2025)
#       COE\COE 2026\* late_slam_coe_*.csv      (Jan 2026 onwards; May+ = full re-export)
#       De-duplicated by coe_id (highest revision kept), APPROVED ONLY.
#       v2.1 — 7 Dec 2026 (folder reorganised into year subfolders; Nov 2026 added)
#
# APPROACH:
#   1. Build site-week records with rolling features
#   2. 80/20 time-based split (first 80% of weeks = train, last 20% = test)
#   3. Train a weighted scoring model (correlation-based weights)
#   4. Evaluate precision, recall, accuracy
#   5. Generate next-week risk predictions
#
# CONNECTION TO YOUR ML TRAINING:
#   - Same time-based split concept as investment-ml/02_feature_engineering.py
#   - Same feature correlation analysis as investment-ml/03_regression_models.py
#   - Same "does it beat naive baseline?" evaluation as lottery-ml/05_evaluation.py
#   - Unlike lottery (random), COEs DO have patterns — the model should beat naive
#
# USAGE:
#   1. CSVs are read from the repo folder, else ~/OneDrive - amazon.com/Documents/COE
#      (searched recursively, so the COE 2025 / COE 2026 subfolders are picked up)
#   2. python coe_predictive_model.py
#
# =============================================================================

import numpy as np
import pandas as pd
import glob
import os
import re
import json
from collections import Counter

# ---- STEP 1: Load all monthly CSV exports ----
print("=" * 70)
print("STEP 1: Loading data")
print("=" * 70)

DATA_DIR = os.path.dirname(os.path.abspath(__file__))
# Documents are redirected to OneDrive — old ~\Documents\COE no longer resolves
COE_DIR = os.path.expanduser(r"~\OneDrive - amazon.com\Documents\COE")

def find_csvs(folder):
    # Recursive: files now live in COE 2025\ and COE 2026\ and may carry a month-number
    # prefix (e.g. "10 late_slam_coe_all Oct 2026.csv")
    old = glob.glob(os.path.join(folder, "**", "*late_slam_coe_data*.csv"), recursive=True)
    new = glob.glob(os.path.join(folder, "**", "*late_slam_coe_all*.csv"), recursive=True)
    # Full re-exports (May 2026 onwards) supersede any older partial files for those months
    superseded = re.compile(r"(?i)(may|june?|july?|aug)\D*2026")
    old = [f for f in old if not superseded.search(os.path.basename(f))]
    return sorted(old + new)

csv_files = find_csvs(DATA_DIR) or find_csvs(COE_DIR)

if not csv_files:
    print("⚠️ No CSV files found. Place late_slam_coe_data*/late_slam_coe_all* CSVs in:")
    print(f"   {DATA_DIR}")
    print(f"   or {COE_DIR}")
    exit(1)

dfs = [pd.read_csv(f, encoding='utf-8-sig', low_memory=False) for f in csv_files]
all_coe = pd.concat(dfs, ignore_index=True)
raw_rows = len(all_coe)
all_coe['revision_number'] = pd.to_numeric(all_coe['revision_number'], errors='coerce')
all_coe = (all_coe.sort_values('revision_number')
                  .drop_duplicates('coe_id', keep='last'))
all_coe['full_date'] = pd.to_datetime(all_coe['full_date'], utc=True, errors='coerce').dt.tz_localize(None)
all_coe = all_coe.dropna(subset=['full_date'])
# APPROVED ONLY — all other statuses (saved, revised, sent, send_to_review) are deprecated
deduped_rows = len(all_coe)
all_coe = all_coe[all_coe['coe_status'].str.lower() == 'approved'].copy()
all_coe['late_slam_units'] = pd.to_numeric(all_coe['late_slam_units'], errors='coerce')
all_coe['year_week'] = all_coe['full_date'].dt.strftime('%G-W%V')

print(f"Loaded {len(csv_files)} CSV files")
print(f"Approved COEs: {len(all_coe)} (of {deduped_rows} unique; {raw_rows} raw rows)")
print(f"Date range: {all_coe['full_date'].min().date()} to {all_coe['full_date'].max().date()}")
print(f"Sites: {all_coe['warehouse_id'].nunique()}")


# ---- STEP 2: Build site-week features ----
# For each site, for each week: compute rolling features from the previous 4 weeks.
# Target: did this site have a COE event THIS week?
#
# WHY 4-WEEK WINDOW:
#   - Too short (1 week): noisy, one-off events dominate
#   - Too long (12 weeks): dilutes recent trends
#   - 4 weeks captures recent patterns without too much smoothing
#
# CONNECTION: Same concept as investment-ml's rolling SMA/EMA indicators.
#   Instead of "20-day moving average of stock price", we compute
#   "4-week moving average of COE events per site".

print("\n" + "=" * 70)
print("STEP 2: Building site-week features")
print("=" * 70)

sites = all_coe['warehouse_id'].unique()
all_weeks = sorted(all_coe['year_week'].unique())
LOOKBACK = 4  # weeks of history for features

rows = []
for site in sites:
    site_data = all_coe[all_coe['warehouse_id'] == site]
    
    for i in range(LOOKBACK, len(all_weeks)):
        week = all_weeks[i]
        prev_weeks = all_weeks[i - LOOKBACK:i]
        prev = site_data[site_data['year_week'].isin(prev_weeks)]
        
        # Rolling features (the "X" in our model)
        events_4w = len(prev)
        units_4w = prev['late_slam_units'].sum()
        exec_ct = len(prev[prev['category'] == 'Execution'])
        mech_ct = len(prev[prev['category'] == 'Mechanical'])
        night_pct = len(prev[prev['shift'] == 'night_shift']) / max(len(prev), 1)
        dwell_ct = len(prev[prev['root_cause'] == 'Dwell Management'])
        staff_ct = len(prev[prev['root_cause'] == 'Staffing'])
        # v2: Transshipment and System/Software Error have surged since May 2026
        tso_ct = len(prev[prev['category'] == 'Transshipment'])
        sys_ct = len(prev[prev['category'] == 'System/Software Error'])
        
        # Trend: last 2 weeks vs previous 2 weeks
        last_2 = site_data[site_data['year_week'].isin(all_weeks[max(0, i-2):i])]
        prev_2 = site_data[site_data['year_week'].isin(all_weeks[max(0, i-4):max(0, i-2)])]
        trend = len(last_2) - len(prev_2)
        
        # Target (the "y" we're predicting)
        this_week = site_data[site_data['year_week'] == week]
        has_event = 1 if len(this_week) > 0 else 0
        
        rows.append({
            'site': site, 'week': week,
            'events_4w': events_4w,
            'units_4w': units_4w,
            'exec_ct': exec_ct,
            'mech_ct': mech_ct,
            'night_pct': night_pct,
            'dwell_ct': dwell_ct,
            'staff_ct': staff_ct,
            'tso_ct': tso_ct,
            'sys_ct': sys_ct,
            'trend': trend,
            'has_event': has_event,
        })

model_df = pd.DataFrame(rows)
print(f"Built {len(model_df)} site-week records")
print(f"Positive rate (weeks WITH events): {model_df['has_event'].mean():.1%}")
print(f"Negative rate (weeks without events): {1 - model_df['has_event'].mean():.1%}")


# ---- STEP 3: 80/20 Time-Based Split ----
# SAME PRINCIPLE as investment-ml/02_feature_engineering.py:
#   Train on the PAST, test on the FUTURE.
#   Never randomly split time-series data — that leaks the future.
#
# Train: first 80% of weeks
# Test: last 20% of weeks (~11 weeks of data)

print("\n" + "=" * 70)
print("STEP 3: 80/20 Time-Based Split")
print("=" * 70)

weeks_sorted = sorted(model_df['week'].unique())
split_idx = int(len(weeks_sorted) * 0.8)
split_week = weeks_sorted[split_idx]

train = model_df[model_df['week'] < split_week]
test = model_df[model_df['week'] >= split_week]

print(f"Split at: {split_week}")
print(f"Train: {len(train)} rows ({weeks_sorted[0]} to {weeks_sorted[split_idx-1]})")
print(f"Test:  {len(test)} rows ({split_week} to {weeks_sorted[-1]})")
print(f"Train positive rate: {train['has_event'].mean():.1%}")
print(f"Test positive rate:  {test['has_event'].mean():.1%}")


# ---- STEP 4: Feature Correlation Analysis ----
# Same as investment-ml/03_regression_models.py — check which features
# correlate with the target before building the model.
#
# CONNECTION: In investment ML, you checked correlations of RSI, MACD, etc.
# with 5-day returns. Here we check correlations of COE features with
# "will there be an event next week?"

print("\n" + "=" * 70)
print("STEP 4: Feature Correlations (train set only)")
print("=" * 70)

# v2 note (16 Nov 2026): tso_ct and sys_ct were tested as extra features on the
# Jul 25–Oct 26 data and did NOT improve the model (accuracy 72.0% vs 72.9%,
# F1 0.636 vs 0.640 without them). They are still computed above for reference,
# but excluded from the model — simpler is better.
feature_cols = ['events_4w', 'units_4w', 'exec_ct', 'mech_ct',
                'night_pct', 'dwell_ct', 'staff_ct', 'trend']

correlations = {}
for f in feature_cols:
    correlations[f] = train[f].corr(train['has_event'])

print(f"\n{'Feature':<20} {'Correlation':>12}  {'Signal'}")
print("-" * 55)
for f, c in sorted(correlations.items(), key=lambda x: abs(x[1]), reverse=True):
    bar = "█" * int(abs(c) * 40)
    strength = "Strong" if abs(c) > 0.35 else "Medium" if abs(c) > 0.2 else "Weak"
    print(f"  {f:<18} {c:>+11.3f}   {bar} ({strength})")


# ---- STEP 5: Build Weighted Scoring Model ----
# We use correlation-weighted features as a simple scoring model.
# This is equivalent to a manual "logistic-style" model without sklearn.
#
# WHY NOT SKLEARN:
#   sklearn isn't available in every environment. This approach works
#   anywhere Python + numpy + pandas are available — including your
#   local machine and the Quick sandbox.
#
# HOW IT WORKS:
#   1. Normalise each feature to [0, 1] using TRAINING min/max
#   2. Weight each feature by its abs(correlation) with the target
#   3. Sum weighted features → risk score
#   4. Threshold to classify: above threshold = "will have event"
#
# CONNECTION: Similar to linear regression (investment-ml/03), but simpler.
#   sklearn's LogisticRegression does the same thing with a sigmoid function
#   and gradient descent to learn optimal weights. Our approach uses
#   correlation as a proxy for learned weights.

print("\n" + "=" * 70)
print("STEP 5: Building Weighted Scoring Model")
print("=" * 70)

# Normalisation parameters from TRAINING data only (no data leakage!)
norm_params = {}
for f in feature_cols:
    norm_params[f] = {'min': train[f].min(), 'max': train[f].max()}
    
# Weights from correlation
weights = {f: abs(correlations[f]) for f in feature_cols}
total_w = sum(weights.values())
weights = {f: w / total_w for f, w in weights.items()}

print("Model weights (normalised):")
for f, w in sorted(weights.items(), key=lambda x: x[1], reverse=True):
    print(f"  {f:<18} {w:.3f}")

def compute_risk_score(df, norm_params, weights):
    """Compute risk score for each row using normalised weighted features."""
    scores = np.zeros(len(df))
    for f in feature_cols:
        mn, mx = norm_params[f]['min'], norm_params[f]['max']
        if mx > mn:
            normalised = (df[f].values - mn) / (mx - mn)
        else:
            normalised = np.zeros(len(df))
        normalised = np.clip(normalised, 0, 1)  # Clip for test data safety
        scores += normalised * weights[f]
    return scores

train_scores = compute_risk_score(train, norm_params, weights)
test_scores = compute_risk_score(test, norm_params, weights)

# Scale to [0, 1]
max_score = train_scores.max()
if max_score > 0:
    train_scores = train_scores / max_score
    test_scores = test_scores / max_score


# ---- STEP 6: Find Optimal Threshold ----
# Try multiple thresholds and pick the one with the best F1 score on training.
#
# CONNECTION: Same concept as investment-ml/04_classification_signals.py
#   where you tune the decision boundary for buy/sell signals.

print("\n" + "=" * 70)
print("STEP 6: Threshold Optimisation (on training set)")
print("=" * 70)

best_f1 = 0
best_thresh = 0.3

for thresh in np.arange(0.15, 0.65, 0.05):
    preds = (train_scores > thresh).astype(int)
    tp = ((preds == 1) & (train['has_event'].values == 1)).sum()
    fp = ((preds == 1) & (train['has_event'].values == 0)).sum()
    fn = ((preds == 0) & (train['has_event'].values == 1)).sum()
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0
    
    if f1 > best_f1:
        best_f1 = f1
        best_thresh = thresh

print(f"Best threshold: {best_thresh:.2f} (F1: {best_f1:.3f})")


# ---- STEP 7: Evaluate on Test Set ----
# THIS IS THE KEY MOMENT — does the model generalise to unseen data?
#
# COMPARE WITH LOTTERY:
#   In lottery ML, the model CAN'T beat naive (random data).
#   In COE prediction, it SHOULD beat naive (real patterns exist).
#   If it doesn't, we need better features or a different approach.
#
# METRICS (same as investment-ml/04):
#   Accuracy  — % correct overall
#   Precision — of predicted events, how many were real?
#   Recall    — of real events, how many did we catch?
#   F1        — balanced metric

print("\n" + "=" * 70)
print("STEP 7: TEST SET EVALUATION (80/20 split)")
print("=" * 70)

test_preds = (test_scores > best_thresh).astype(int)
y_true = test['has_event'].values

tp = ((test_preds == 1) & (y_true == 1)).sum()
fp = ((test_preds == 1) & (y_true == 0)).sum()
fn = ((test_preds == 0) & (y_true == 1)).sum()
tn = ((test_preds == 0) & (y_true == 0)).sum()

accuracy = (tp + tn) / len(y_true)
precision = tp / (tp + fp) if (tp + fp) > 0 else 0
recall = tp / (tp + fn) if (tp + fn) > 0 else 0
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

# Naive baseline: always predict majority class
naive_acc = max(y_true.mean(), 1 - y_true.mean())

print(f"\nModel Performance:")
print(f"  Accuracy:   {accuracy:.1%}  (naive baseline: {naive_acc:.1%})")
print(f"  Precision:  {precision:.1%}  (of predicted COEs, how many were real?)")
print(f"  Recall:     {recall:.1%}  (of real COEs, how many did we catch?)")
print(f"  F1 Score:   {f1:.3f}")
print(f"  Threshold:  {best_thresh:.2f}")
print()
print(f"  Confusion Matrix:")
print(f"                    Predicted NO    Predicted YES")
print(f"  Actual NO    {tn:>10}    {fp:>10}")
print(f"  Actual YES   {fn:>10}    {tp:>10}")

# Does it beat naive?
print()
if accuracy > naive_acc:
    improvement = (accuracy - naive_acc) / naive_acc * 100
    print(f"  ✅ Model beats naive baseline by {improvement:.1f}%")
    print(f"     Unlike the lottery (random data), COEs have REAL patterns")
    print(f"     that the model can learn from.")
else:
    print(f"  ⚠️ Model doesn't beat naive baseline.")
    print(f"     Try: more features, longer lookback, or a different model.")


# ---- STEP 8: Next-Week Risk Predictions ----
# Use the latest data to predict which sites are most at risk.

print("\n" + "=" * 70)
print("STEP 8: Next-Week Risk Predictions")
print("=" * 70)

pred_rows = []
for site in sites:
    site_data = all_coe[all_coe['warehouse_id'] == site]
    last_4 = all_weeks[-LOOKBACK:]
    prev = site_data[site_data['year_week'].isin(last_4)]
    last_2 = site_data[site_data['year_week'].isin(all_weeks[-2:])]
    prev_2 = site_data[site_data['year_week'].isin(all_weeks[-4:-2])]
    
    top_rc = prev['root_cause'].value_counts().index[0] if len(prev) > 0 else 'N/A'
    top_cat = prev['category'].value_counts().index[0] if len(prev) > 0 else 'N/A'
    
    pred_rows.append({
        'site': site, 'top_rc': top_rc, 'top_cat': top_cat,
        'events_4w': len(prev),
        'units_4w': prev['late_slam_units'].sum(),
        'exec_ct': len(prev[prev['category'] == 'Execution']),
        'mech_ct': len(prev[prev['category'] == 'Mechanical']),
        'night_pct': len(prev[prev['shift'] == 'night_shift']) / max(len(prev), 1),
        'dwell_ct': len(prev[prev['root_cause'] == 'Dwell Management']),
        'staff_ct': len(prev[prev['root_cause'] == 'Staffing']),
        'tso_ct': len(prev[prev['category'] == 'Transshipment']),
        'sys_ct': len(prev[prev['category'] == 'System/Software Error']),
        'trend': len(last_2) - len(prev_2),
    })

pred_df = pd.DataFrame(pred_rows)
risk_scores = compute_risk_score(pred_df, norm_params, weights)
if max_score > 0:
    risk_scores = np.clip(risk_scores / max_score, 0, 1)
pred_df['risk_score'] = risk_scores
pred_df = pred_df.sort_values('risk_score', ascending=False)

print(f"\n{'':>3}{'Site':<8} {'Risk':>6} {'Events':>7} {'Units':>10} {'Trend':>6} {'Top Root Cause':<22} {'Category'}")
print("-" * 80)
for _, row in pred_df.head(20).iterrows():
    e = "🔴" if row['risk_score'] > 0.5 else "🟡" if row['risk_score'] > 0.25 else "🟢"
    print(f"{e} {row['site']:<7} {row['risk_score']:>5.0%} {int(row['events_4w']):>7} "
          f"{int(row['units_4w']):>10,} {int(row['trend']):>+5}  {row['top_rc']:<22} {row['top_cat']}")


# ---- STEP 9: Root Cause Text Mining ----
# Mine the Five Whys text for recurring failure mechanisms.

print("\n" + "=" * 70)
print("STEP 9: Root Cause Text Mining (Five Whys)")
print("=" * 70)

comments = all_coe['coe_comment'].dropna().tolist()
patterns = {
    'C7/buffer build-up':       r'(?i)c7|buffer|build.?up|above.?(?:max|threshold)',
    'Late pick / pick SLA':     r'(?i)(?:late\s*pick|pick\s*sla)',
    'TRB activated':            r'(?i)trb\s*(?:activ|trigger|fired)',
    'Mechanical SEV':           r'(?i)sev\s*[23]|mechanical\s*(?:issue|failure|event)',
    'Ship sorter recirculation': r'(?i)(?:ship\s*sorter|recirc)',
    'Post-break ramp':          r'(?i)(?:post.?break|ramp.?(?:up|down|back))',
    'HC above plan':            r'(?i)(?:more.?picker|hc.{0,10}above|over.?staff)',
    'HC below plan':            r'(?i)(?:hc|headcount|staffing).{0,20}(?:below|under|short|less|fewer|deficit)',
    'SLAM station failure':     r'(?i)slam.?(?:station|failure|down|jam|e.?stop)',
    'Pick outpacing pack':      r'(?i)pick.{0,30}(?:exceed|outpac|above.?pack|more.?than.?pack)',
    'Tote sorter':              r'(?i)tote\s*sorter',
    'TSO / trans capacity':     r'(?i)\btso\b|trans(?:shipment)?\s*cap',
    'System error / SEV ticket':r'(?i)system\s*(?:error|issue|outage)|software|\bsdc\b|network\s*(?:outage|issue)',
    'New hire / flexi impact':  r'(?i)new\s*hire|\bnh\b|flexi',
    'Pending / open final why': r'(?i)pending|ops\s*insight|feedback\s*required',
}

print(f"Mined {len(comments)} COE narratives\n")
print(f"{'Mechanism':<35} {'Count':>6} {'% of COEs':>10}")
print("-" * 55)
for name, pattern in sorted(patterns.items(),
    key=lambda x: sum(1 for c in comments if re.search(x[1], str(c))), reverse=True):
    count = sum(1 for c in comments if re.search(pattern, str(c)))
    pct = count / len(comments) * 100
    if count > 10:
        print(f"  {name:<33} {count:>6} {pct:>9.1f}%")

# Co-occurrence of mechanisms in the same COE
hits = {n: [bool(re.search(p, str(c))) for c in comments] for n, p in patterns.items()}
pair_counts = Counter()
names = list(patterns)
for i in range(len(comments)):
    present = [n for n in names if hits[n][i]]
    for a in range(len(present)):
        for b in range(a + 1, len(present)):
            pair_counts[tuple(sorted((present[a], present[b])))] += 1
print("\nTop co-occurring mechanisms:")
for (a, b), n in pair_counts.most_common(10):
    print(f"  {a} ↔ {b}: {n}")

mech_stats = sorted(
    [{'name': n, 'count': int(sum(h)), 'pct': round(sum(h) / len(comments) * 100, 1)} for n, h in hits.items()],
    key=lambda x: x['count'], reverse=True)


# ---- Summary ----
print("\n" + "=" * 70)
print("SUMMARY")
print("=" * 70)
print(f"""
  Data:        {len(all_coe)} COEs across {len(sites)} sites ({len(csv_files)} months)
  Features:    {len(feature_cols)} rolling features (4-week window)
  Split:       80/20 time-based ({split_week})
  Accuracy:    {accuracy:.1%} (naive: {naive_acc:.1%})
  Precision:   {precision:.1%}
  Recall:      {recall:.1%}
  F1:          {f1:.3f}
  
  KEY DIFFERENCE FROM LOTTERY ML:
  - Lottery: model CAN'T beat naive (data is random)
  - COEs:    model {'BEATS' if accuracy > naive_acc else "doesn't beat"} naive (patterns {'exist' if accuracy > naive_acc else 'need better features'})
  
  Top risk sites: {', '.join(pred_df.head(5)['site'].tolist())}
  #1 predictive feature: {max(correlations, key=lambda k: abs(correlations[k]))} (r={max(abs(c) for c in correlations.values()):.3f})
""")

# ---- Export for predictions.html ----
export = {
    'meta': {'records': int(len(all_coe)), 'sites': int(len(sites)), 'files': len(csv_files),
             'date_min': str(all_coe['full_date'].min().date()), 'date_max': str(all_coe['full_date'].max().date()),
             'split_week': split_week, 'last_week': all_weeks[-1], 'narratives': len(comments)},
    'metrics': {'accuracy': round(float(accuracy), 3), 'naive': round(float(naive_acc), 3),
                'precision': round(float(precision), 3), 'recall': round(float(recall), 3),
                'f1': round(float(f1), 3), 'threshold': round(float(best_thresh), 2),
                'cm': [int(tn), int(fp), int(fn), int(tp)]},
    'weights': [{'feature': f, 'weight': round(weights[f], 3), 'correlation': round(float(correlations[f]), 3)}
                for f in sorted(feature_cols, key=lambda k: abs(correlations[k]), reverse=True)],
    'predictions': [{'site': r.site, 'risk_score': round(float(r.risk_score), 2), 'events_4w': int(r.events_4w),
                     'units_4w': int(r.units_4w or 0), 'trend': int(r.trend), 'top_rc': r.top_rc, 'top_cat': r.top_cat}
                    for r in pred_df.head(20).itertuples()],
    'mechanisms': mech_stats,
    'cooccurrences': [{'pair': list(k), 'count': int(v)} for k, v in pair_counts.most_common(10)],
}
print("JSON_EXPORT_START")
print(json.dumps(export))
print("JSON_EXPORT_END")
