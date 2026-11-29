"""Audit connector CL snapshots without training or certifying candidate registers."""
import hashlib,json
from pathlib import Path
import pandas as pd
import pandas_market_calendars as mcal
from atlas.v3.market import clean_bars,select_contract

ROOT=Path(__file__).resolve().parents[1]
def main():
    folder=ROOT/'data/v3/finz/connector_archive'; out=ROOT/'data/v3/data_audit';out.mkdir(parents=True,exist_ok=True)
    frames=[];manifest=[]
    for p in sorted(folder.glob('*.json')):
        obj=json.loads(p.read_text());r=obj['result']
        if not obj.get('ok') or r.get('truncated') or r.get('next_cursor'):raise ValueError(f'Incomplete {p}')
        d=pd.DataFrame(r['rows'],columns=r['columns']);frames.append(d)
        manifest.append({'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':len(d),'first':d.date.min(),'last':d.date.max(),'snapshot':obj.get('meta',{}).get('snapshot')})
    b=pd.concat(frames,ignore_index=True);b['date']=pd.to_datetime(b.date)
    if b.duplicated(['contract','date']).any():raise ValueError('Duplicate contract dates')
    b.to_parquet(ROOT/'data/v3/finz/bars.parquet',index=False)
    sch=mcal.get_calendar('CMEGlobex_CL').schedule('2008-01-01','2027-03-31')
    cal=pd.DataFrame({'date':sch.index.strftime('%Y-%m-%d'),'eligible':True,'verified':False,'source':'https://github.com/rsheftel/pandas_market_calendars','close_utc':sch.market_close.astype(str).values})
    cal.to_csv(ROOT/'config/v3/sessions.candidate.csv',index=False)
    raw=json.loads((ROOT/'data/v3/reference_evidence/finz_rolls.json').read_text())['result'];rolls=pd.DataFrame(raw['rows'],columns=raw['columns'])
    ex=rolls[['contract','expiry']].rename(columns={'expiry':'last_trade_date'});ex['verified']=False;ex['source']='https://api.finzdata.com/v1/futures/rolls'
    ex.to_csv(ROOT/'config/v3/expiries.candidate.csv',index=False)
    sessions=sch.index
    good,rejected=clean_bars(b,sessions);rejected.to_csv(out/'rejected_bars.csv',index=False)
    gaps=[]
    for k,g in good.groupby('contract'):
        expected=sessions[(sessions>=g.date.min())&(sessions<=g.date.max())]
        for d in expected.difference(pd.DatetimeIndex(g.date)):gaps.append({'contract':k,'date':str(d.date())})
    pd.DataFrame(gaps,columns=['contract','date']).to_csv(out/'within_life_gaps_candidate_calendar.csv',index=False)
    active=None;decisions=[];failures=[]
    # Diagnostic simulation ONLY. Candidate expiries/calendar do not pass production verification.
    known=ex.dropna(subset=['last_trade_date'])
    for day,g in good.groupby('date'):
        try:
            chosen,reason=select_contract(g.set_index('contract'),active,known,sessions,day)
            decisions.append({'date':str(day.date()),'contract':chosen,'reason':reason,'switched':active is not None and active!=chosen});active=chosen
        except ValueError as e:failures.append({'date':str(day.date()),'reason':str(e)})
    pd.DataFrame(decisions).to_csv(out/'roll_simulation_PROVISIONAL.csv',index=False)
    pd.DataFrame(failures).to_csv(out/'roll_failures.csv',index=False)
    b.groupby('contract').agg(first=('date','min'),last=('date','max'),rows=('date','size')).to_csv(out/'contract_coverage.csv')
    audit={'training_started':False,'training_ready':False,'download_chunks':len(manifest),'rows':len(b),'contracts':b.contract.nunique(),'first':str(b.date.min().date()),'last':str(b.date.max().date()),'status_counts':b.status.value_counts().to_dict(),'missing_open_interest':int(b.open_interest.isna().sum()),'zero_volume':int(b.volume.eq(0).sum()),'negative_close':int(b.close.lt(0).sum()),'rejected_rows':len(rejected),'rejection_reasons':rejected.reasons.value_counts().to_dict(),'candidate_calendar_gap_count':len(gaps),'provider_expiries':len(ex),'missing_provider_expiry':ex.loc[ex.last_trade_date.isna(),'contract'].tolist(),'roll_simulation_days':len(decisions),'roll_switches':sum(x['switched'] for x in decisions),'roll_failure_days':len(failures),'calendar_library_version':mcal.__version__,'blockers':['Session trade-date reconciliation incomplete: holiday activity is not necessarily a separate exchange trade date.','Historical provider expiry records are not independently verified exchange dates. Current expiry missing.','Recent finality/revisions require repeated retrieval; this is a single latest-vintage snapshot.'],'manifest':manifest}
    (out/'audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps({k:v for k,v in audit.items() if k!='manifest'},indent=2))
if __name__=='__main__':main()
