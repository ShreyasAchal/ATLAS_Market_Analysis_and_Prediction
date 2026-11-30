"""Display-only prices. Never consumed by training or inference."""
import json, os
from pathlib import Path
import numpy as np
import pandas as pd
import requests

MARKETS={'DXY':('US dollar index','Index points'),'CL':('WTI crude','USD/barrel'),'BZ':('Brent crude','USD/barrel'),'NG':('Natural gas','USD/MMBtu'),'GC':('Gold','USD/troy oz')}

def frame(payload):
    if isinstance(payload,dict):
        if payload.get('ok') is False:raise ValueError('Provider rejected request')
        for k in ('truncated','has_more','next_cursor'):
            if payload.get(k):raise ValueError('Incomplete price response')
        for k in ('result','data'):
            if k in payload:return frame(payload[k])
        if 'columns' in payload and 'rows' in payload:return pd.DataFrame(payload['rows'],columns=payload['columns'])
    if isinstance(payload,list):return pd.DataFrame(payload)
    raise ValueError('Unrecognised price response')

def validate(d):
    d=d.copy()
    if not {'date','open','high','low','close'}<=set(d):raise ValueError('Missing OHLC fields')
    if d.empty:raise ValueError('Empty price response')
    d['date']=pd.to_datetime(d.date,errors='raise')
    if d.date.duplicated().any():raise ValueError('Duplicate display timestamp')
    for c in ['open','high','low','close']:d[c]=pd.to_numeric(d[c],errors='raise')
    if not np.isfinite(d[['open','high','low','close']]).all().all():raise ValueError('Nonfinite price')
    if (d.high<d[['open','close','low']].max(axis=1)).any() or (d.low>d[['open','close','high']].min(axis=1)).any():raise ValueError('Invalid OHLC range')
    if 'status' not in d:d['status']='unverified'
    return d.sort_values('date').reset_index(drop=True)

def save(root,name,d,meta):
    folder=root/'data/v3/display';folder.mkdir(parents=True,exist_ok=True)
    d=validate(d);records=json.loads(d.assign(date=d.date.astype(str)).to_json(orient='records'))
    target=folder/(name+'.json');temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps({'meta':meta,'rows':records},indent=2));temp.replace(target)

def read(root,name):
    p=root/'data/v3/display'/(name+'.json')
    if not p.exists():return pd.DataFrame(),{}
    obj=json.loads(p.read_text());return validate(pd.DataFrame(obj['rows'])),obj['meta']

def local_roll(root):
    """Reuse the audited end-of-day contract selection; no independent roll rules."""
    raw=root/'data/v3/finz/bars.parquet';dataset=root/'data/v3/market_dataset.parquet'
    if not raw.exists() or not dataset.exists():return read(root,'cl_atlas')
    b=pd.read_parquet(raw);d=pd.read_parquet(dataset)
    b['date']=pd.to_datetime(b.date);d['date']=pd.to_datetime(d.date)
    b=b[b.status.eq('final')]
    joined=d[['date','contract','roll_reason']].merge(b,on=['date','contract'],validate='one_to_one')
    if joined.empty:return pd.DataFrame(),{}
    return validate(joined),{'label':'ATLAS volume-roll selection · unadjusted daily bars','basis':'Contract selected at each session close using the existing volume crossover / expiry rules. Contract switches can cause price jumps; those jumps are not same-contract returns.','source':'FinzData / ATLAS audited selection','timezone':'Exchange session date'}

def series(root,kind):
    if kind=='Hourly':return read(root,'cl_hourly')
    if kind=='ATLAS volume roll':return local_roll(root)
    return read(root,'cl_daily')

def weekly(d):
    d=d.copy();d['week']=d.date.dt.to_period('W-FRI').dt.end_time.dt.normalize()
    agg={'open':'first','high':'max','low':'min','close':'last','status':lambda s:'final' if s.eq('final').all() else 'unverified'}
    if 'volume' in d:agg['volume']='sum'
    if 'contract' in d:agg['contract']=lambda s:' / '.join(dict.fromkeys(s))
    out=d.groupby('week',sort=True).agg(agg).reset_index().rename(columns={'week':'date'})
    # A last week whose final supplied bar precedes Friday is incomplete.
    out['partial']=out.date>d.date.max().normalize()
    return out

def refresh(root,start,end,contract=None):
    key=os.getenv('FINZDATA_API_KEY')
    if not key:raise ValueError('Configure FINZDATA_API_KEY with the existing private setup first')
    if pd.Timestamp(start)>pd.Timestamp(end):raise ValueError('Start must precede end')
    retrieved=pd.Timestamp.now(tz='UTC').isoformat();health=[]
    def fetch(endpoint,params):
        r=requests.get('https://api.finzdata.com/v1/'+endpoint,params={**params,'format':'json','limit':100000},headers={'X-API-Key':key},timeout=(10,60))
        if r.status_code!=200:raise ValueError('Provider HTTP '+str(r.status_code))
        return validate(frame(r.json()))
    def attempt(name,endpoint,params,meta):
        try:
            d=fetch(endpoint,params)
            if d.date.dt.tz is None and (d.date.max().normalize()>pd.Timestamp(end).normalize() or d.date.min().normalize()<pd.Timestamp(params['start']).normalize()):raise ValueError('Provider returned dates outside request')
            save(root,name,d,{**meta,'source':'FinzData','retrieved_at':retrieved,'request':params});health.append({'series':name,'status':'updated','rows':len(d)});return d
        except (ValueError,requests.RequestException):
            health.append({'series':name,'status':'failed; previous cache retained'});return pd.DataFrame()
    daily=attempt('cl_daily','futures/bars',{'root':'CL','continuous':'true','interval':'1day','start':start,'end':end},{'label':'FinzData continuous CL · back-adjusted','basis':'Provider continuous series; provider rollover and adjustment methodology, not ATLAS training prices.','timezone':'Exchange session date'})
    recent=str(max(pd.Timestamp(start),pd.Timestamp(end)-pd.Timedelta(days=35)).date())
    if not contract and not daily.empty and 'contract' in daily:contract=str(daily.iloc[-1].contract)
    if contract:
        import re
        if not re.fullmatch(r'CL[FGHJKMNQUVXZ]\d{2,4}',contract):raise ValueError('Invalid CL contract identifier')
        attempt('cl_hourly','futures/bars',{'root':'CL','contract':contract,'continuous':'false','interval':'1hour','start':recent,'end':end},{'label':contract+' · hourly provider bars','basis':'Single contract, no rollover. Intraday finality not verified; display only.','timezone':'America/New_York (provider timestamps)'})
    for symbol,(label,unit) in MARKETS.items():
        params={'start':str((pd.Timestamp(end)-pd.Timedelta(days=10)).date()),'end':end,'interval':'1day'}
        params.update({'symbol':symbol} if symbol=='DXY' else {'root':symbol,'continuous':'true'})
        attempt('quote_'+symbol,'index/bars' if symbol=='DXY' else 'futures/bars',params,{'label':label,'unit':unit,'basis':'Index close' if symbol=='DXY' else 'Provider continuous futures close','timezone':'Exchange session date'})
    folder=root/'data/v3/display';folder.mkdir(parents=True,exist_ok=True)
    (folder/'health.json').write_text(json.dumps({'checked_at':retrieved,'results':health},indent=2))
    return {'display_only':True,'results':health}
