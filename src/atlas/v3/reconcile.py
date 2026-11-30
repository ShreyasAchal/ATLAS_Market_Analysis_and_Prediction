"""Historical rule reconciliation, distinct from official live verification."""
import hashlib,json
import pandas as pd
import pandas_market_calendars as mcal

RULE='historical-reconciliation-1'
CME_RULE='https://www.cmegroup.com/rulebook/NYMEX/2/200.pdf'

def expiry_from_rule(contract,business_days):
    year=2000+int(contract[3:]);month='FGHJKMNQUVXZ'.index(contract[2])+1
    reference=pd.Timestamp(year,month,1)-pd.DateOffset(months=1)+pd.Timedelta(days=24)
    anchor=business_days[business_days<=reference][-1]
    return business_days[business_days<anchor][-3]

def reconcile(root):
    p=root/'config/v3';out=root/'data/v3';bars=pd.read_parquet(out/'finz/bars.parquet')
    dates=pd.DatetimeIndex(pd.to_datetime(bars.date.unique()))
    first,last=dates.min(),dates.max()
    schedule=mcal.get_calendar('CMEGlobex_CL').schedule(first,'2027-12-31')
    # NYSE is a business-day cross-check, not an assertion of CME trading hours.
    business=mcal.get_calendar('NYSE').schedule('2007-01-01','2028-12-31').index
    official=pd.read_csv(p/'sessions.verified-current.csv').set_index('date')
    cal=[];exceptions=[]
    for date,row in schedule.iterrows():
        key=str(date.date());eligible=True;status='rule_reconciled';verified=False
        close=row.market_close.isoformat();source='https://github.com/rsheftel/pandas_market_calendars'
        if key>=official.index.min():
            if key in official.index:
                r=official.loc[key];eligible=bool(r.eligible);verified=True;status='official';close=r.close_utc;source=r.source
            else:eligible=False;status='official_non_session';verified=True;source='https://www.cmegroup.com/trading-hours.html'
        elif date not in dates:
            if date not in business:
                eligible=False;status='holiday_reconciled'
                exceptions.append({'kind':'holiday_without_provider_bar','key':key,'action':'not a daily observation; no OHLC merged'})
            else:
                # Keep missing regular dates in the sequence so feature/target logic cannot bridge them.
                exceptions.append({'kind':'missing_regular_session','key':key,'action':'preserve gap'})
        elif date not in business:
            # CME can trade while equities are closed. Preserve the row but quarantine
            # its measurements pending specific date-convention evidence.
            status='quarantined'
            exceptions.append({'kind':'holiday_with_provider_bar','key':key,'action':'quarantine bar; preserve session gap'})
        cal.append(dict(date=key,eligible=eligible,verified=verified,source=source,close_utc=close,reconciliation_status=status))
    cal=pd.DataFrame(cal)
    extra=dates.difference(schedule.index)
    if len(extra):raise ValueError('Provider dates outside calendar require explicit review: '+str(extra.tolist()))
    obj=json.loads((out/'reference_evidence/finz_rolls.json').read_text())['result']
    raw=pd.DataFrame(obj['rows'],columns=obj['columns']).rename(columns={'expiry':'last_trade_date'})
    current=pd.read_csv(p/'expiries.verified-current.csv')
    ex=[]
    for _,r in raw.iterrows():
        if r.contract in set(current.contract):continue
        proposed=expiry_from_rule(r.contract,business)
        matches=pd.notna(r.last_trade_date) and pd.Timestamp(r.last_trade_date)==proposed
        ex.append(dict(contract=r.contract,last_trade_date=r.last_trade_date,verified=False,source=CME_RULE,
            reconciliation_status='rule_reconciled' if matches else 'quarantined',rule_date=str(proposed.date())))
        if not matches:exceptions.append({'kind':'expiry_disagreement','key':r.contract,'provider':r.last_trade_date,'rule':str(proposed.date()),'action':'exclude active/next comparisons involving this contract'})
    current['reconciliation_status']='official';ex=pd.concat([pd.DataFrame(ex),current],ignore_index=True)
    cal.to_csv(p/'sessions.csv',index=False);ex.to_csv(p/'expiries.csv',index=False)
    report={'rule':RULE,'snapshot':hashlib.sha256((out/'finz/bars.parquet').read_bytes()).hexdigest(),
        'calendar_library':mcal.__version__,'sessions':cal.reconciliation_status.value_counts().to_dict(),
        'expiries':ex.reconciliation_status.value_counts().to_dict(),'exceptions':exceptions,
        'assumptions':['Historical calendar reconciled to provider daily observation dates; not an official historical intraday schedule.',
        'NYSE business-day proxy used only as rule cross-check; provider agreement required for expiry acceptance.',
        'Latest-vintage data; reconciliation does not establish historical real-time availability.']}
    (out/'reconciliation.json').write_text(json.dumps(report,indent=2));return {k:v for k,v in report.items() if k not in ['exceptions','assumptions']}
