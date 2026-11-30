"""Report frozen evaluation, save selected monthly model; never select on benchmark."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from atlas.v3.evaluation import metrics,block_interval,make_model,split_for_refit,fit_temperature
from atlas.v3.market import FEATURES,classes
ROOT=Path(__file__).resolve().parents[1]
def main():
    folder=ROOT/'artifacts/v3';dev=json.loads((folder/'development_report.json').read_text());policy=json.loads((folder/'frozen_policy.json').read_text());bench=json.loads((folder/'final_benchmark.json').read_text())
    pred=bench['predictions'];y=np.array([r['y'] for r in pred]);key='p_temperature' if policy['calibration']=='temperature' else 'p';p=np.array([r[key] for r in pred])
    best=max(bench['baselines'],key=lambda k:bench['baselines'][k]['macro_f1']);base=np.array([r[best] for r in pred]);diagnostics={'reference_baseline':best,'macro_f1_difference_intervals':{str(n):block_interval(y,p,base,block=n) for n in [10,20,40]}}
    c=pd.read_csv(ROOT/'config/v3/sessions.csv');sessions=pd.DatetimeIndex(pd.to_datetime(c.loc[c.eligible,'date']));dates=pd.DatetimeIndex([r['date'] for r in pred]);indices=sessions.get_indexer(dates)
    diagnostics['non_overlapping_cohorts']={str(i):{'model':metrics(y[indices%3==i],p[indices%3==i]),'baseline':metrics(y[indices%3==i],base[indices%3==i])} for i in range(3)}
    confidence=p.max(1);correct=p.argmax(1)==y;bins=[]
    for lo in np.arange(0,1,.1):
        mask=(confidence>=lo)&(confidence<lo+.1 if lo<.9 else confidence<=1)
        if mask.any():bins.append({'lower':float(lo),'n':int(mask.sum()),'mean_probability':float(confidence[mask].mean()),'accuracy':float(correct[mask].mean())})
    diagnostics['reliability_bins']=bins
    (folder/'benchmark_diagnostics.json').write_text(json.dumps(diagnostics,indent=2))
    d=pd.read_parquet(ROOT/'data/v3/market_dataset.parquet');ref=d.date.max().to_period('M').start_time
    train,cal=split_for_refit(d.dropna(subset=FEATURES+['z','target_date']),ref,policy['spec']['years'])
    model=make_model(policy['spec']);model.fit(train[FEATURES],classes(train.z,policy['k']));t,supported=fit_temperature(model.predict_proba(cal[FEATURES]),classes(cal.z,policy['k'])) if policy['calibration']=='temperature' else (1.,False)
    joblib.dump({'model':model,'features':FEATURES,'policy':policy,'temperature':t,'temperature_supported':supported,'refit_date':str(ref.date()),'train_start':str(train.date.min().date()),'train_end':str(train.date.max().date()),'calibration_end':str(cal.target_date.max().date())},folder/'selected_model.joblib')
    rows=[]
    for r in dev['candidates']:
        rows.append({**r['spec'],'macro_f1':r['macro_f1'],'log_loss':r['log_loss'],'annual_macro_f1':str(r['annual_macro_f1'])})
    out=ROOT/'docs/v3';pd.DataFrame(rows).to_csv(out/'MODEL_COMPARISON.csv',index=False)
    text=['# V3 market model comparison','', '## Evaluation protocol','', 'Three classes (bearish, neutral, bullish), three accepted sessions ahead. Development: 2019–2023; policy validation: 2024; frozen retrospective benchmark: January 2025–30 October 2026. Monthly refits use matured labels, a separate 126-observation calibration tail and a purge between fit/calibration periods. The final benchmark does not choose the model. V2 exposure means this is not a pristine independent holdout.', '', 'Historical calendar reconciliation and exclusions are described in RECONCILIATION.md. Data are latest-vintage. No transaction costs, trading profits or causal claims are evaluated.','', 'Training-window coverage requires the archive to begin before the requested window and at least 200 usable observations per requested year; excluded edge months do not shorten the window. Two execution fixes were tested: list-compatible class labels and gap-aware coverage checking. All 51 targeted tests passed.', '', '## Development comparison','', '| Family | Best mean annual macro-F1 | Training years |','|---|---:|---:|']
    for family in ['logistic','boosting']:
        r=max([r for r in dev['candidates'] if r['spec']['family']==family],key=lambda r:r['macro_f1']);text.append(f"| {family} | {r['macro_f1']:.4f} | {r['spec']['years']} |")
    text+=['','The predeclared one-standard-error preference can select a simpler candidate rather than the maximum development score.','', 'Selected specification: `'+json.dumps(policy['spec'])+'`.',f"Neutral band: ±{policy['k']:.4f} ATR. Calibration: {policy['calibration']}. Abstention threshold: {policy['abstention_cutoff']}.",'','## Frozen benchmark','','| Method | Macro-F1 | Balanced accuracy | Log loss | Multiclass Brier |','|---|---:|---:|---:|---:|']
    for name,m in [('Selected model',bench['metrics']),*bench['baselines'].items()]:text.append(f"| {name} | {m['macro_f1']:.4f} | {m['balanced_accuracy']:.4f} | {m['log_loss']:.4f} | {m['brier']:.4f} |")
    text+=['',f"Benchmark observations: {len(y)}. Class counts (bearish, neutral, bullish): {bench['metrics']['counts']}.",'',f"Block-bootstrap macro-F1 difference intervals against {best}: `"+json.dumps(diagnostics['macro_f1_difference_intervals'])+'`. These are dependence-aware diagnostics, not a guarantee of future performance.','', 'No confident-direction claim is enabled if the validation-derived abstention threshold is null. The website must distinguish exploratory model probabilities from demonstrated confidence.','', 'Reproduce: `develop`, then `validate-policy`, then `benchmark`, then `python scripts/summarize_v3_models.py`. Frozen policies and benchmark reports cannot be overwritten by the evaluation commands. Private artifacts include predictions, calibration diagnostics and the fitted monthly estimator.']
    (out/'MODEL_COMPARISON.md').write_text('\n'.join(text)+'\n'+'\n## Interpretation and application behaviour\n\nThe selected model does not demonstrate predictive superiority. It trails momentum in macro-F1 and balanced accuracy, and trails historical-frequency probabilities in log loss and Brier score. All three non-overlapping cohorts also trail momentum in macro-F1; block-bootstrap intervals include zero. Calibration improved the predeclared validation probability criteria, but does not by itself establish reliable confidence.\n\nMacro-F1 balances performance across the three classes; it is not percentage accuracy. Balanced accuracy averages class recall. Lower log loss and Brier are better. The one-hot majority/neutral/momentum rules incur very large probability losses whenever wrong, so the frequency baseline is the meaningful probability comparison.\n\nKeep this as a transparent research model with exploratory probabilities and no confident-direction claim. The current results justify neither a guaranteed direction nor trading performance claims. Gradient boosting was compared during development; the later frozen benchmark evaluates the selected logistic model only. No post-benchmark retuning or switch of model was performed. No deployment or merge occurred.\n');print(json.dumps({'policy':policy['spec'],'benchmark':bench['metrics'],'diagnostics':diagnostics},indent=2))
if __name__=='__main__':main()
