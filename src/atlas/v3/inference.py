"""Inference-only preliminary policy, dated fallback and monthly replay cache.

Training, evaluation and outcome scoring retain their final-bar policy. Provider
statuses are never rewritten. Replays use current data vintages and are not a
claim that these observations were available historically in this exact form.
"""
import hashlib
import numpy as np
import pandas as pd
from atlas.storage import read_json, write_json
from .market import dataset, validate_registers
from .primary import policy, predict, COLUMNS
from .research_cycle3 import enrich
from .store import Store, canonical


def bundle_valid(bundle, reference):
    reference=pd.Timestamp(reference)
    return (pd.Timestamp(bundle['refit_date'])<=reference and
            pd.Timestamp(bundle['last_training_target'])<reference and
            pd.Timestamp(bundle['last_calibration_target'])<reference)


def prepare(root, now):
    calendar=pd.read_csv(root/'config/v3/sessions.csv')
    expiries=pd.read_csv(root/'config/v3/expiries.csv')
    raw=pd.read_parquet(root/'data/v3/finz/bars.parquet').copy()
    raw['date']=pd.to_datetime(raw.date)
    closed=pd.to_datetime(calendar.loc[pd.to_datetime(calendar.close_utc,utc=True)<now,'date'])
    raw=raw[raw.date.isin(closed)] # never infer from an unfinished session
    d,audit=dataset(raw,calendar,expiries,allow_preliminary=True)
    if not d.empty:
        # Bound replay work; all earlier bars remain available for causal warm-up.
        d=d[d.date>=pd.Timestamp(now.tz_convert('America/New_York').date())-pd.DateOffset(years=1)]
        if not d.empty:d=enrich(d,raw,calendar,expiries,allow_preliminary=True)
    return raw,d,audit


def replay(row,bundle,p,calendar,expiries,raw,now):
    reference=pd.Timestamp(row.date)
    if not bundle_valid(bundle,reference):return None,'No model trained before this reference date'
    if not np.isfinite(row[COLUMNS].astype(float)).all():return None,'Required price, volume or nearby-contract features unavailable'
    future=calendar[calendar.date>reference].head(3)
    if len(future)!=3:return None,'Verified calendar does not cover three target sessions'
    target=future.iloc[-1]
    ex=expiries.set_index('contract')
    if row.contract not in ex.index or target.date>=pd.Timestamp(ex.loc[row.contract,'last_trade_date']):return None,'Target reaches an unverified or expired contract'
    selected=raw[(raw.date==reference)&raw.contract.eq(row.contract)]
    if len(selected)!=1 or selected.iloc[0].status not in ('final','preliminary') or not np.isclose(float(selected.iloc[0].close),float(row.close),rtol=0,atol=1e-10):return None,'Raw price and features disagree'
    probability,comparisons=predict(bundle,row,p)
    direction=['bearish','neutral','bullish'][int(probability.argmax())]
    # Conservatively flag any provisional bar in the input history, including
    # roll/curve inputs. Exact origin-to-contract trace remains in the raw archive.
    provisional=raw[(raw.date<=reference)&raw.status.eq('preliminary')]
    fingerprint=hashlib.sha256(canonical({'features':{k:float(row[k]) for k in COLUMNS},'contract':row.contract,'close':float(row.close),'atr20':float(row.atr20),'provisional_dates':sorted(provisional.date.dt.strftime('%Y-%m-%d').unique().tolist()),'model':bundle['signature']}).encode()).hexdigest()
    return {'direction':direction,'display_direction':direction.title()+' · experimental',
        'probabilities':dict(zip(['bearish','neutral','bullish'],map(float,probability))),
        'contract':row.contract,'reference_date':str(reference.date()),'reference_close':float(row.close),
        'reference_close_at':calendar.loc[calendar.date==reference,'close_utc'].iloc[0].isoformat(),
        'target_date':str(target.date.date()),'target_close_at':target.close_utc.isoformat(),
        'issued_at':now.isoformat(),'reconstructed':True,'data_vintage':'latest available; historical revisions may be included',
        'uses_preliminary':not provisional.empty,'provider_status':str(selected.iloc[0].status),
        'input_fingerprint':fingerprint,'model_signature':bundle['signature'],'refit_date':bundle['refit_date'],
        'neutral_lower':float(row.close-p['k']*row.atr20),'neutral_upper':float(row.close+p['k']*row.atr20),
        'policy_id':p['policy_id'],'model_name':p.get('model_name','Gradient boosting'),
        'comparison_models':comparisons,'experimental':True,'confidence_policy_supported':False,
        'calibration':'temperature' if bundle['supported'] else 'uncalibrated',
        'price_definition':'FinzData daily close; preliminary bars accepted for inference'},None


def generate_available(root,now,bundle_loader=None):
    now=pd.Timestamp(now)
    if now.tzinfo is None:raise ValueError('Issue time requires timezone')
    out=root/'data/v3/forecast.json';old=read_json(out) if out.exists() else None
    def waiting(reason):
        state={'status':'waiting_for_updated_data','reason':reason,'checked_at':now.isoformat(),'last_forecast_id':old.get('id') if old else None}
        if old and pd.Timestamp(old['target_close_at'])<now:state['status']='historical_forecast_outcome_pending'
        write_json(root/'data/v3/market_status.json',state);return state
    required=['artifacts/v3/frozen_policy.json','data/v3/finz/bars.parquet','config/v3/sessions.csv','config/v3/expiries.csv']
    if any(not (root/n).exists() for n in required):return waiting('Required archive, model policy or reference registers unavailable')
    p=policy(root)
    if p.get('status')!='frozen':return waiting('Policy is not frozen')
    calendar=pd.read_csv(root/'config/v3/sessions.verified-current.csv');expiries=pd.read_csv(root/'config/v3/expiries.verified-current.csv')
    validate_registers(calendar,expiries)
    calendar=calendar[calendar.eligible.eq(True)].copy()
    calendar['date']=pd.to_datetime(calendar.date);calendar['close_utc']=pd.to_datetime(calendar.close_utc,utc=True)
    calendar=calendar.sort_values('date');closed=calendar[calendar.close_utc<now]
    if closed.empty:return waiting('No verified completed session')
    latest=closed.date.max()
    raw,d,audit=prepare(root,now)
    if d.empty:return waiting('No complete feature window, including preliminary bars')
    d=d[d.date.isin(closed.date)].sort_values('date')
    if d.empty:return waiting('No feature dates in the verified calendar')
    # A single approved cloud artifact is reused, but cannot be applied before
    # its training/calibration cutoffs. No online model training.
    if bundle_loader is None:
        from .primary import fitted, inputs
        final=pd.read_parquet(root/'data/v3/market_dataset.parquet')
        enhanced=inputs(root,final)
        bundle=fitted(root,enhanced,latest.to_period('M').start_time,p)
    else:bundle=bundle_loader(latest)
    store=Store(root,'curator');saved={}
    for r in store.records('forecast'):
        f=dict(r['payload'],id=r['id'])
        if f.get('policy_id')==p['policy_id'] and not f.get('reconstructed'):saved.setdefault(f['reference_date'],f)
    rows=[];unavailable=[]
    for _,row in d.iterrows():
        date=str(row.date.date())
        if date in saved and row.date<latest:rows.append(saved[date]);continue
        f,reason=replay(row,bundle,p,calendar,expiries,raw,now)
        if f:rows.append(f)
        else:unavailable.append({'date':date,'reason':reason})
    write_json(root/'data/v3/monthly_forecasts.json',{'generated_at':now.isoformat(),'rows':rows,'unavailable':unavailable,
        'notice':'Reconstructed estimates use current historical data vintages and the approved model only after its training cutoff. They are not a live track record.'})
    if not rows:return waiting('No eligible historical forecast with a model trained before its reference date')
    candidate=max(rows,key=lambda r:r['reference_date'])
    # Preserve a later saved forecast if data has become temporarily unavailable.
    if old and old.get('reference_date','')>candidate['reference_date']:return waiting('Newer inputs unavailable; retaining the last saved forecast')
    date=candidate['reference_date'];fallback=pd.Timestamp(date)<latest
    if 'id' not in candidate:
        key=candidate['contract']+':'+date+':'+p['policy_id']+':'+candidate['input_fingerprint']
        prior=[r for r in store.records('forecast') if r['key']==key]
        if prior:candidate=dict(prior[-1]['payload'],id=prior[-1]['id'])
        else:
            # Only a new forecast for the latest completed session with its target
            # still ahead may enter future scoring; older replays never do.
            candidate['reconstructed']=fallback or now>=pd.Timestamp(candidate['target_close_at'])
            rid=store.append('forecast',key,candidate);candidate=dict(candidate,id=rid)
    write_json(out,candidate)
    state={'status':'latest_available' if fallback else 'current','forecast_id':candidate['id'],
        'reference_date':date,'target_date':candidate['target_date'],'checked_at':now.isoformat(),
        'uses_preliminary':candidate.get('uses_preliminary',False),'required_session':str(latest.date()),
        'reason':'Latest valid dated forecast; newer inputs unavailable' if fallback else 'Preliminary bars permitted; provider status preserved',
        'monthly_forecasts':len(rows),'latest_exclusions':[r for r in audit['excluded_origins'] if r['date']==str(latest.date())]}
    write_json(root/'data/v3/market_status.json',state);store.db.close();return state
