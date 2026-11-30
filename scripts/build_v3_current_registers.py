"""Convert saved official CME responses; intentionally does not certify older history."""
import json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
def main():
    rows=[]
    for year in [2026,2027]:
        obj=json.loads((ROOT/f'data/v3/reference_evidence/cme_sessions_{year}.json').read_text())
        for product in obj['products']:
            if product['globex']!='CL':continue
            for schedule in product['tradingHours']['schedules']:
                for event in schedule['events']:
                    if event['marketEventType']=='closed':
                        close=pd.Timestamp(schedule['eventDate']+' '+event['eventTime']).tz_localize('America/Chicago').tz_convert('UTC')
                        rows.append({'date':event['tradingDate'],'eligible':True,'verified':True,'source':f'https://www.cmegroup.com/services/trading-hours-by-product?id=425&fromEventDate={year}-01-01&toEventDate={year}-12-31','close_utc':close.isoformat()})
    calendar=pd.DataFrame(rows).sort_values('close_utc').drop_duplicates('date',keep='last').sort_values('date')
    calendar.to_csv(ROOT/'config/v3/sessions.verified-current.csv',index=False)
    raw=json.loads((ROOT/'data/v3/reference_evidence/cme_expiries.json').read_text())
    expiry=pd.DataFrame([{'contract':r['productCode'],'last_trade_date':str(pd.Timestamp(r['lastTrade']).date()),'verified':True,'source':'https://www.cmegroup.com/CmeWS/mvc/ProductCalendar/Future/425'} for r in raw])
    expiry.to_csv(ROOT/'config/v3/expiries.verified-current.csv',index=False)
    bars=pd.read_parquet(ROOT/'data/v3/finz/bars.parquet');dates=pd.to_datetime(bars.date).dt.strftime('%Y-%m-%d')
    outside=bars[dates.between('2026-01-01','2026-11-27')&~dates.isin(calendar.date)]
    outside.to_csv(ROOT/'data/v3/data_audit/bars_outside_official_2026_trade_dates.csv',index=False)
    print({'sessions':len(calendar),'expiries':len(expiry),'outside_2026_dates':len(outside)})
if __name__=='__main__':main()
