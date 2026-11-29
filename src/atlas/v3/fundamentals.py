"""FND-1.0 historical baselines and explicit mechanism rules; no price votes."""
from io import BytesIO
import numpy as np
import pandas as pd
from atlas.http import Fetcher

INDICATORS = {
 'crude':('WCESTUS1','Commercial crude stocks','stock'),
 'cushing':('W_EPC0_SAX_YCUOK_MBBL','Cushing stocks','stock'),
 'gas_stock':('WGTSTUS1','Gasoline stocks','stock'),
 'dist_stock':('WDISTUS1','Distillate stocks','stock'),
 'production':('WCRFPUS2','Crude production','descriptive'),
 'runs':('WCRRIUS2','Refinery crude inputs','flow'),
 'utilisation':('WPULEUS3','Refinery utilisation','rate'),
 'imports':('WCRIMUS2','Crude imports','flow'),
 'exports':('WCREXUS2','Crude exports','flow'),
 'gas_demand':('WGFUPUS2','Gasoline products supplied','flow'),
 'dist_demand':('WDIUPUS2','Distillate products supplied','flow'),
 'total_demand':('WRPUPUS2','Total products supplied','flow'),
 'spr':('WCSSTUS1','Strategic petroleum reserve stocks','descriptive'),
}

def retrieve(root, offline=False):
    """Historical XLS series have an explicit series-ID cell; preserve native values."""
    fetch=Fetcher(root,offline=offline); values={}; sources={}; failures={}
    for key,(sid,name,kind) in INDICATORS.items():
        url=f'https://www.eia.gov/dnav/pet/hist_xls/{sid}w.xls'
        try:
            body,meta=fetch.get('v3_eia_'+sid,url)
            frame=pd.read_excel(BytesIO(body),sheet_name=1,header=None)
            if str(frame.iloc[1,1]).strip()!=sid: raise ValueError('EIA series identifier mismatch')
            dates=pd.to_datetime(frame.iloc[3:,0],errors='raise')
            s=pd.Series(pd.to_numeric(frame.iloc[3:,1],errors='raise').to_numpy(),index=dates,name=key).sort_index()
            if s.index.duplicated().any(): raise ValueError('Duplicate observation date')
            if not np.isfinite(s.dropna()).all(): raise ValueError('Nonfinite observation')
            values[key]=s if kind=='rate' else s/1000
            sources[key]={**meta,'series_id':sid,'native_label':str(frame.iloc[2,1]),'display_divisor':1 if kind=='rate' else 1000}
        except (ValueError,RuntimeError,IndexError) as exc: failures[key]=str(exc)[:200]
    return pd.DataFrame(values).sort_index(),sources,failures

def weekly(frame):
    d=frame.copy();d.index=pd.DatetimeIndex(d.index)
    if d.index.duplicated().any(): raise ValueError('Duplicate weekly dates')
    d=d.sort_index()
    if len(d) and not (d.index.dayofweek==4).all(): raise ValueError('Expected Friday week-ending dates')
    return d.reindex(pd.date_range(d.index.min(),d.index.max(),freq='W-FRI'))

def pool(series,date,years=5,window=14):
    t=pd.Timestamp(date)
    h=series[(series.index.year>=t.year-years)&(series.index.year<t.year)].dropna()
    phase=lambda x:pd.Timestamp(2000,x.month,x.day).dayofyear
    delta=np.abs(np.array([phase(d) for d in h.index])-phase(t))
    return h[np.minimum(delta,366-delta)<=window]

def stats(series,date,years=5,window=14):
    p=pool(series,date,years,window)
    ok=len(p)>=20 and p.index.year.nunique()>=4
    return {'available':bool(ok),'n':len(p),'years':sorted(set(p.index.year.tolist())),
            'p10':float(p.quantile(.1)) if ok else None,'median':float(p.median()) if ok else None,'p90':float(p.quantile(.9)) if ok else None}

def position(value,b):
    if pd.isna(value) or not b['available']: return 'unavailable'
    return 'low' if value<b['p10'] else 'high' if value>b['p90'] else 'usual'

def comparisons(frame,date,years=5,window=14):
    d=weekly(frame);t=pd.Timestamp(date);out={}
    if t not in d.index: return out
    for key,(sid,name,kind) in INDICATORS.items():
        if key not in d: continue
        s=d[key]; sm=s.rolling(4,min_periods=4).mean() if kind=='flow' else s
        move=sm-sm.shift(4);level=stats(sm,t,years,window);movement=stats(move,t,years,window)
        num=lambda v:float(v) if pd.notna(v) else None
        v=sm.loc[t];m=move.loc[t]
        out[key]={'id':key,'series_id':sid,'name':name,'unit':'percent' if kind=='rate' else ('million barrels' if kind=='stock' or key=='spr' else 'million barrels/day'),
          'value':num(s.loc[t]),'previous':num(s.shift(1).loc[t]),'weekly_change':num(s.diff().loc[t]),
          'comparison_value':num(v),'movement_4w':num(m),'seasonal_level':level,'seasonal_movement':movement,
          'level_position':position(v,level),'movement_position':position(m,movement),
          'seasonal_difference':num(m-movement['median']) if movement['available'] else None,
          'directional_trigger_allowed':kind!='descriptive','url':f'https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s={sid}&f=W'}
    return out

RULE_VERSION='FND-1.0-predicates-1'
def mechanisms(c):
    """No indicator counts: crude buffer must be explained by downstream conditions.

Predicates use seasonal tails and observed levels/movement together. These are
implementation rules requiring report review, not empirically fitted effects.
"""
    needed=['crude','gas_stock','dist_stock','gas_demand','dist_demand','runs','imports','exports']
    if any(k not in c or c[k]['movement_4w'] is None or not c[k]['seasonal_level']['available'] or not c[k]['seasonal_movement']['available'] for k in needed):
        return 'insufficient evidence',[],['Required seasonal comparisons missing']
    low=lambda k:c[k]['movement_position']=='low'
    high=lambda k:c[k]['movement_position']=='high'
    firm=lambda k:c[k]['comparison_value']>=c[k]['seasonal_level']['median']
    tight=low('crude') or (c['crude']['level_position']=='low' and c['crude']['movement_4w']<0)
    loose=high('crude') or (c['crude']['level_position']=='high' and c['crude']['movement_4w']>0)
    downstream_tight=any(low(s) and firm(q) for s,q in [('gas_stock','gas_demand'),('dist_stock','dist_demand')])
    downstream_loose=any(high(s) and not firm(q) for s,q in [('gas_stock','gas_demand'),('dist_stock','dist_demand')])
    shipping_only=low('imports') and not downstream_tight
    support=[];oppose=[]
    if tight and firm('runs') and downstream_tight and not shipping_only: support.append('Crude tightening corroborated by refinery activity and product demand/stocks')
    if loose and downstream_loose: oppose.append('Crude accumulation corroborated by product accumulation and weaker demand proxies')
    if (tight and downstream_loose) or (loose and downstream_tight):
        return 'mixed',['Crude and downstream conditions point in different directions'],[]
    if support and oppose:return 'mixed',support,oppose
    if support:return 'bullish',support,oppose
    if oppose:return 'bearish',support,oppose
    return 'insignificant',[],['No corroborated material mechanism; ordinary seasonal movement remains context']

def assess(frame,date,release_at=None,next_release_at=None,accounting_verified=False,as_of=None):
    c=comparisons(frame,date);label,support,opposition=mechanisms(c)
    sensitivities=[]
    for years,window in [(5,28),(10,14)]:
        label2,_,_=mechanisms(comparisons(frame,date,years,window))
        sensitivities.append({'years':years,'window_days':window,'label':label2})
    previous=mechanisms(comparisons(frame,pd.Timestamp(date)-pd.Timedelta(days=7)))[0]
    stable=all(x['label']==label for x in sensitivities)
    warnings=[]
    if not stable:warnings.append('Conclusion changes or coverage fails under an alternative baseline')
    if not accounting_verified:warnings.append('Adjustment/transfer balance not verified; attribution and evidence strength limited')
    current=False
    if not release_at or not next_release_at:
        warnings.append('Publication window not verified; historical assessment only')
    else:
        try:
            start,end=pd.Timestamp(release_at),pd.Timestamp(next_release_at)
            now=pd.Timestamp.now(tz='UTC') if as_of is None else pd.Timestamp(as_of)
            if start.tzinfo is None or end.tzinfo is None or now.tzinfo is None or end<=start:
                raise ValueError('Invalid release interval')
            current=start<=now<end
            if not current:warnings.append('Outside verified publication window; historical assessment only')
        except (ValueError,TypeError):
            warnings.append('Invalid publication window; historical assessment only')
    strength='limited' if warnings or label=='insufficient evidence' else ('strong' if previous==label and label in ('bullish','bearish') else 'moderate')
    return {'rule_version':RULE_VERSION,'observed_week':str(pd.Timestamp(date).date()),'release_at':release_at,'next_release_at':next_release_at,
      'label':label,'strength':strength,'comparisons':c,'supporting':support,'opposing':opposition,'warnings':warnings,
      'sensitivity':sensitivities,'ai_status':'not_requested','historical_only':not current,
      'summary':'; '.join(support+opposition) or 'Insufficient evidence',
      'source_url':'https://www.eia.gov/petroleum/supply/weekly/'}

def monthly(frame):
    d=weekly(frame);rows=[]
    for key in d:
        for period,g in d[key].groupby(d.index.to_period('M')):
            valid=g.dropna()
            if valid.empty:continue
            prev=d.loc[d.index<g.index[0],key].dropna()
            expected=len(pd.date_range(period.start_time,period.end_time,freq='W-FRI'))
            rows.append({'month':str(period),'indicator':key,'mean':float(valid.mean()),'last':float(valid.iloc[-1]),'n':len(valid),
              'change_from_prior_last':float(valid.iloc[-1]-prev.iloc[-1]) if len(prev) else None,
              'complete_observations':len(valid)==expected,'method':'week-ending allocation; weekly-derived'})
    return rows
