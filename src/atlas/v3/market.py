"""Same-contract daily features, verified session/expiry gates and forward roll."""
import numpy as np
import pandas as pd

FEATURES=['move_1','move_5','move_20','ma_distance','ma_slope','rsi14','acceleration','atr20','volatility_ratio','range_position','relative_volume','volume_change']

def validate_registers(calendar,expiries,allow_reconciled=False):
    if not {'date','eligible','verified','source','close_utc'}<=set(calendar):raise ValueError('Incomplete session register')
    if not {'contract','last_trade_date','verified','source'}<=set(expiries):raise ValueError('Incomplete expiry register')
    for df,col in [(calendar,'date'),(expiries,'contract')]:
        if df[col].duplicated().any():raise ValueError('Duplicate register key')
        official=df.verified.eq(True)&df.source.astype(str).str.startswith('https://www.cmegroup.com/')
        accepted=official
        if allow_reconciled and 'reconciliation_status' in df:
            accepted=official|df.reconciliation_status.isin(['rule_reconciled','holiday_reconciled','quarantined'])
        if not accepted.all():raise ValueError('Unverified exchange register')
    pd.to_datetime(calendar.close_utc,utc=True,errors='raise')
    return pd.DatetimeIndex(pd.to_datetime(calendar.loc[calendar.eligible.eq(True),'date'])).sort_values()

def clean_bars(bars,sessions,allow_preliminary=False):
    required={'contract','date','root','open','high','low','close','volume','status'}
    if not required<=set(bars):raise ValueError('Missing FinzData fields')
    b=bars.copy();b['date']=pd.to_datetime(b.date)
    if b.duplicated(['contract','date']).any():raise ValueError('Duplicate contract-date; resolve record vintages first')
    numbers=['open','high','low','close','volume']
    for k in numbers:b[k]=pd.to_numeric(b[k],errors='coerce')
    flags=pd.DataFrame(index=b.index)
    flags['not_final']=~b.status.isin(['final','preliminary'] if allow_preliminary else ['final'])
    flags['wrong_contract']=b.root.ne('CL')|~b.contract.str.fullmatch(r'CL[FGHJKMNQUVXZ]\d{2,4}')
    flags['nonfinite']=~np.isfinite(b[numbers]).all(axis=1)
    flags['volume_invalid']=b.volume.lt(0)
    flags['bounds']=b.high.lt(b[['open','close','low']].max(axis=1))|b.low.gt(b[['open','close','high']].min(axis=1))
    flags['outside_sessions']=~b.date.isin(sessions)
    bad=flags.any(axis=1)
    rejected=b.loc[bad,['contract','date','status']].copy()
    rejected['reasons']=[','.join(r.index[r]) for _,r in flags.loc[bad].iterrows()]
    return b.loc[~bad].sort_values(['date','contract']),rejected

def wilder_rsi(c):
    delta=c.diff();gain=delta.clip(lower=0);loss=-delta.clip(upper=0)
    out=pd.Series(np.nan,index=c.index)
    if len(c)<15:return out
    g,l=gain.iloc[1:15].mean(),loss.iloc[1:15].mean()
    for i in range(14,len(c)):
        if i>14:g,l=(13*g+gain.iloc[i])/14,(13*l+loss.iloc[i])/14
        out.iloc[i]=50 if g+l==0 else 100*g/(g+l)
    return out

def features(bars,sessions):
    """Missing required observations restart all recursive state and 60-bar warm-up."""
    b=bars.copy().set_index('date').sort_index().reindex(sessions)
    valid=b[['open','high','low','close','volume']].notna().all(axis=1)
    groups=(~valid).cumsum();out=[]
    for _,g in b.loc[valid].groupby(groups[valid]):
        c,h,l,v=g.close,g.high,g.low,g.volume;delta=c.diff();ma=c.rolling(20).mean()
        tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
        atr=tr.rolling(20).mean().replace(0,np.nan);f=pd.DataFrame(index=g.index)
        for n in [1,5,20]:f[f'move_{n}']=(c-c.shift(n))/atr
        f['ma_distance']=(c-ma)/atr;f['ma_slope']=(ma-ma.shift(5))/(5*atr)
        f['rsi14']=(wilder_rsi(c)-50)/50;f['acceleration']=(c-2*c.shift(5)+c.shift(10))/atr
        f['atr20']=atr;f['volatility_ratio']=delta.rolling(5).std()/delta.rolling(20).std().replace(0,np.nan)
        hi=h.shift().rolling(20).max();lo=l.shift().rolling(20).min()
        f['range_position']=(c-lo)/(hi-lo).replace(0,np.nan)
        f['relative_volume']=v/v.shift().rolling(20).mean().replace(0,np.nan)
        f['volume_change']=np.log1p(v)-np.log1p(v.shift(5))
        f.loc[f.index[:59],FEATURES]=np.nan
        f['close']=c;f['volume']=v;f['z']=(c.shift(-3)-c)/atr
        f['target_date']=pd.Series(g.index,index=g.index).shift(-3)
        f['momentum3']=(c-c.shift(3))/atr
        out.append(f)
    return pd.concat(out).reindex(sessions) if out else pd.DataFrame(index=sessions,columns=FEATURES+['close','volume','z','target_date','momentum3'])

def select_contract(day,active,expiries,sessions,date):
    date=pd.Timestamp(date)
    if not date in sessions:raise ValueError('Reference session not in calendar')
    ex=expiries.copy();ex['last_trade_date']=pd.to_datetime(ex.last_trade_date)
    eligible=ex[ex.last_trade_date>date].sort_values('last_trade_date')
    if eligible.empty:raise ValueError('No verified future expiry')
    def remaining(contract):
        expiry=ex.set_index('contract').loc[contract,'last_trade_date']
        if expiry>sessions.max():raise ValueError('Session register does not cover expiry')
        return int(((sessions>date)&(sessions<=expiry)).sum())
    ids=eligible.contract.tolist()
    if active is None:active=ids[0]
    if active not in ids:active=ids[0] # Resume after an excluded expiry interval; never move backwards.
    def checked(contract):
        r=ex.set_index('contract').loc[contract]
        if r.get('reconciliation_status','official')=='quarantined':raise ValueError('Unresolved expiry: '+contract)
    checked(active)
    if remaining(active)<=5:
        chosen=None
        for candidate in ids[ids.index(active)+1:]:
            checked(candidate)
            if remaining(candidate)>5:
                chosen=candidate;break
        if chosen is None:raise ValueError('No contract beyond expiry buffer')
        reason='expiry safeguard'
    else:
        later=ids[ids.index(active)+1:]
        if not later:raise ValueError('Missing next contract expiry')
        nxt=later[0];checked(nxt)
        if active not in day.index or nxt not in day.index:raise ValueError('Required roll comparison bars missing')
        chosen=nxt if day.loc[nxt,'volume']>day.loc[active,'volume'] else active
        reason='volume crossover' if chosen!=active else 'retain'
    checked(chosen)
    if chosen not in day.index or day.loc[chosen,'volume']<=0:raise ValueError('Chosen contract has no eligible volume')
    return chosen,reason

def dataset(bars,calendar,expiries,allow_preliminary=False):
    sessions=validate_registers(calendar,expiries,allow_reconciled=True)
    quarantined=pd.to_datetime(calendar.loc[calendar.get('reconciliation_status',pd.Series('',index=calendar.index)).eq('quarantined'),'date'])
    keep=~pd.to_datetime(bars.date).isin(quarantined)
    good,rejected=clean_bars(bars.loc[keep],sessions,allow_preliminary=allow_preliminary)
    q=bars.loc[~keep,['contract','date','status']].copy();q['reasons']='quarantined_calendar_date'
    rejected=pd.concat([rejected,q],ignore_index=True)
    by_contract={k:features(g,sessions) for k,g in good.groupby('contract')}
    active=None;rows=[];excluded=[]
    for date,day in good.groupby('date',sort=True):
        day=day.set_index('contract')
        try:
            chosen,reason=select_contract(day,active,expiries,sessions,date)
            # Decision is for next session, using selected contract's own reference close.
            active=chosen;f=by_contract[chosen].loc[date]
            if not np.isfinite(f[FEATURES].astype(float)).all():raise ValueError('Missing features or warm-up')
            rows.append({'date':date,'contract':chosen,'roll_reason':reason,**f.to_dict()})
        except ValueError as exc:excluded.append({'date':str(date.date()),'reason':str(exc)})
    return pd.DataFrame(rows),{'rejected_bars':rejected.assign(date=rejected.date.astype(str)).to_dict('records'),'excluded_origins':excluded}

def classes(z,k):
    if not np.isfinite(k) or k<=0:raise ValueError('Threshold must be positive and fitted on development data')
    z=np.asarray(z,dtype=float)
    return np.where(z>k,2,np.where(z < -k,0,1)) # bearish, neutral, bullish
