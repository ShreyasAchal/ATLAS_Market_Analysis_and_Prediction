"""Inference on a frozen policy; stale data never advances forecast dates."""
import hashlib
import numpy as np
import pandas as pd
from atlas.storage import read_json,write_json,utc_now
from .market import FEATURES,classes,validate_registers
from .evaluation import make_model,split_for_refit,temperature,fit_temperature
from .store import Store


def generate(root,now=None,bundle_loader=None):
    now=pd.Timestamp(now or utc_now())
    if now.tzinfo is None:raise ValueError('Issue time requires timezone')
    if (root/'config/v3/market_primary.json').exists():
        from .inference import generate_available
        return generate_available(root,now,bundle_loader)
    out=root/'data/v3/forecast.json';policy_path=root/'artifacts/v3/frozen_policy.json'
    def waiting(reason,diagnostics=None):
        old=read_json(out) if out.exists() else None
        state={'status':'waiting_for_updated_data','reason':reason,'checked_at':now.isoformat(),'last_forecast_id':old.get('id') if old else None}
        if diagnostics is not None:state['diagnostics']=diagnostics
        if old and pd.Timestamp(old['target_close_at'])<now:state['status']='historical_forecast_outcome_pending'
        write_json(root/'data/v3/market_status.json',state)
        return state
    if not policy_path.exists():return waiting('Policy validation and model freeze not completed')
    primary=(root/'config/v3/market_primary.json').exists()
    if bundle_loader is not None and not primary:return waiting('Online inference requires the approved primary policy')
    if primary:
        from .primary import policy as primary_policy
        policy=primary_policy(root)
    else:policy=read_json(policy_path)
    if policy.get('status')!='frozen':return waiting('Policy is not frozen')
    calendar=pd.read_csv(root/'config/v3/sessions.verified-current.csv');expiries=pd.read_csv(root/'config/v3/expiries.verified-current.csv')
    sessions=validate_registers(calendar,expiries)
    calendar['date']=pd.to_datetime(calendar.date);calendar['close_utc']=pd.to_datetime(calendar.close_utc,utc=True)
    eligible=calendar[calendar.eligible.eq(True)&(calendar.close_utc<now)]
    if eligible.empty:return waiting('No verified completed session')
    reference=eligible.date.max()
    # The daily gate cannot turn an unknown/preliminary provider status into final.
    ny=now.tz_convert('America/New_York')
    ref_ny=eligible.loc[eligible.date==reference,'close_utc'].iloc[0].tz_convert('America/New_York')
    if ny.date()<=ref_ny.date() or ny.hour<8:return waiting('Awaiting next-day 08:00 New York final-bar check')
    d=pd.read_parquet(root/'data/v3/market_dataset.parquet');d['date']=pd.to_datetime(d.date);d['target_date']=pd.to_datetime(d.target_date)
    row=d[d.date==reference]
    if len(row)!=1:
        raw_path=root/'data/v3/finz/bars.parquet';diagnostics={'required_session':str(reference.date()),'eligible_rows_for_session':len(row),'latest_feature_session':str(d.date.max().date()) if not d.empty else None}
        if raw_path.exists():
            raw=pd.read_parquet(raw_path);raw['date']=pd.to_datetime(raw.date)
            recent=raw[raw.date==reference]
            diagnostics['provider_status_counts']=recent.status.fillna('missing').value_counts().to_dict()
            diagnostics['latest_raw_session']=str(raw.date.max().date()) if not raw.empty else None
        audit=root/'data/v3/market_quality.json'
        if audit.exists():diagnostics['exclusion_reasons']=[x for x in read_json(audit).get('excluded_origins',[]) if str(x.get('date'))[:10]==str(reference.date())]
        return waiting('Required final contract bars or features unavailable',diagnostics)
    row=row.iloc[0];future=sessions[sessions>reference][:3]
    if len(future)!=3:return waiting('Verified calendar does not cover the target')
    expiry=pd.Timestamp(expiries.set_index('contract').loc[row.contract,'last_trade_date'])
    if future[-1]>=expiry:return waiting('Target reaches contract expiry')
    refit=reference.to_period('M').start_time
    comparisons={};model_signature=None
    if primary:
        from .primary import inputs,fitted,predict,COLUMNS
        enhanced=inputs(root,d)
        current=enhanced[enhanced.date==reference].iloc[0]
        if not np.isfinite(current[COLUMNS].astype(float)).all():return waiting('Final same-date companion-contract prices or volume unavailable')
        raw=pd.read_parquet(root/'data/v3/finz/bars.parquet')
        selected=raw[(pd.to_datetime(raw.date)==reference)&raw.contract.eq(row.contract)]
        if len(selected)!=1 or selected.iloc[0]['status']!='final' or not np.isclose(float(selected.iloc[0].close),float(row.close),rtol=0,atol=1e-10):return waiting('Rebuild market dataset: current raw bar and features disagree')
        bundle=bundle_loader(reference) if bundle_loader is not None else fitted(root,enhanced,refit,policy)
        refit=pd.Timestamp(bundle['refit_date'])
        p,comparisons=predict(bundle,current,policy);supported=bundle['supported'];model_signature=bundle['signature']
    else:
        matured=d.dropna(subset=FEATURES+['z','target_date'])
        base,cal=split_for_refit(matured,refit,policy['spec']['years'])
        model=make_model(policy['spec']);y=classes(base.z,policy['k'])
        if len(set(y))!=3:return waiting('Missing base-training class')
        model.fit(base[FEATURES],y)
        t=1.;supported=False
        if policy['calibration']=='temperature':t,supported=fit_temperature(model.predict_proba(cal[FEATURES]),classes(cal.z,policy['k']))
        p=temperature(model.predict_proba(row[FEATURES].to_frame().T.astype(float)),t)[0]
    names=['bearish','neutral','bullish'];direction=names[int(p.argmax())]
    cutoff=policy.get('abstention_cutoff')
    confident=cutoff is not None and float(p.max())>=cutoff
    result={'direction':direction,'display_direction':(direction.title()+' · experimental') if primary else (direction if confident else 'No confident forecast'),'confidence_policy_supported':cutoff is not None,
      'model_name':policy.get('model_name','Logistic regression'),'experimental':bool(primary),'model_signature':model_signature,'comparison_models':comparisons,'selection_notice':policy.get('selection_notice','Exploratory probability estimates'),
      'probabilities':dict(zip(names,map(float,p))),'calibration':'temperature' if supported else 'uncalibrated',
      'contract':row.contract,'reference_date':str(reference.date()),'reference_close':float(row.close),'reference_close_at':eligible.loc[eligible.date==reference,'close_utc'].iloc[0].isoformat(),
      'issued_at':now.isoformat(),'target_date':str(future[-1].date()),'target_close_at':calendar.loc[calendar.date==future[-1],'close_utc'].iloc[0].isoformat(),
      'neutral_lower':float(row.close-policy['k']*row.atr20),'neutral_upper':float(row.close+policy['k']*row.atr20),
      'policy_id':policy['policy_id'],'refit_date':str(refit.date()),'price_definition':'FinzData supplied daily close; precise semantics unconfirmed'}
    store=Store(root,'curator')
    key=row.contract+':'+str(reference.date())+':'+policy['policy_id']
    prior=[r for r in store.records('forecast') if r['key']==key]
    if prior:
        write_json(out,dict(prior[0]['payload'],id=prior[0]['id']))
        write_json(root/'data/v3/market_status.json',{'status':'current','checked_at':now.isoformat(),'forecast_id':prior[0]['id']})
        return {'status':'already_issued','forecast_id':prior[0]['id']}
    rid=store.append('forecast',key,result);write_json(out,dict(result,id=rid))
    write_json(root/'data/v3/market_status.json',{'status':'current','checked_at':now.isoformat(),'forecast_id':rid})
    return {'status':'issued','forecast_id':rid,'direction':result['display_direction']}
