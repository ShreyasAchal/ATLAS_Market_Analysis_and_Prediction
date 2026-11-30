"""V3 commands and orchestration. Refresh never trains a model."""
import json,os,hashlib
from pathlib import Path
import pandas as pd
import requests
from atlas.storage import write_json,read_json,utc_now
from .store import Store
from .fundamentals import retrieve,assess,monthly
from .news import collect
from .ai import explain
from .market import dataset


def import_context(root):
    p=root/'docs/v3/news';context=read_json(p/'context_2026.json')
    daily=pd.read_csv(p/'daily_wti_2026_source.csv');table=pd.read_csv(p/'monthly_wti_2026.csv')
    for _,row in table.iterrows():
        vals=daily[daily.date.str.startswith(row['month'])].wti_spot_usd_bbl
        for k,v in [('mean_usd_bbl',vals.mean()),('low_daily_spot_usd_bbl',vals.min()),('high_daily_spot_usd_bbl',vals.max())]:
            if abs(float(row[k])-v)>1e-5:raise ValueError('News context statistics inconsistent')
        if len(vals)!=row.observations:raise ValueError('News context coverage mismatch')
    store=Store(root,'curator')
    rid=store.append('context','news-2026',context)
    return {'context_id':rid,'status':context['review_status'],'months':len(table),'price_cutoff':context['price_cutoff_date']}


def refresh_fundamentals(root,offline=False,use_ai=False):
    d,sources,failures=retrieve(root,offline)
    if d.empty:raise ValueError('No EIA observations available; previous assessment retained')
    output=root/'data/v3';output.mkdir(parents=True,exist_ok=True)
    d.to_csv(output/'eia_history.csv',index_label='week_end')
    latest=d.index.max()
    # Publication times may only come from a reviewed official release register.
    rp=root/'config/v3/eia_releases.csv';release=None;next_release=None
    if rp.exists():
        register=pd.read_csv(rp)
        rows=register[(register.observed_week==str(latest.date()))&register.verified.eq(True)]
        if len(rows)==1:release=rows.iloc[0].release_at;next_release=rows.iloc[0].next_release_at
    result=assess(d,latest,release,next_release)
    result.update(sources=sources,failures=failures,calculated_at=utc_now().isoformat(),data_vintage='latest revised history')
    if failures or any(x.get('fetch_mode')=='cache_after_error' for x in sources.values()):
        result['warnings'].append('Collection incomplete or cached after failure; check source health')
        result['strength']='limited'
    if use_ai:
        result['ai']=explain(root,'fundamentals',result['comparisons'],{k:result[k] for k in ['label','strength','summary','warnings']})
        result['ai_status']=result['ai']['status']
    store=Store(root,'curator')
    rid=store.append('fundamentals',str(latest.date()),result)
    write_json(output/'fundamentals.json',dict(result,record_id=rid))
    write_json(output/'fundamentals_monthly.json',monthly(d))
    return {'record_id':rid,'latest_week':str(latest.date()),'label':result['label'],'warnings':result['warnings'],'ai_status':result['ai_status']}


def refresh_news(root,offline=False,use_ai=False):
    permission=os.getenv('ATLAS_OILPRICE_AUTOMATION_APPROVED')=='true'
    result=collect(root,utc_now(),offline,permission)
    if use_ai and result['articles']:
        evidence={a['id']:a for a in result['articles'][:8]}
        context=read_json(root/'docs/v3/news/context_2026.json')
        result['ai']=explain(root,'news',evidence,{'watchlist':context['watchlist'],'review_status':context['review_status']})
        if result['ai']['status']=='accepted':
            obj=result['ai']['output'];annotations={a['article_id']:a for a in obj['articles']}
            for a in result['articles']:
                if a['id'] in annotations:a.update(annotations[a['id']],interpretation_status='accepted_unreviewed')
            result['summary']=obj['summary']['text'];result['direction']=obj['direction']
        else:result['ai_issue']=result['ai']['reason']
    store=Store(root,'worker');rid=store.append('news_weekly',result['week_start'],result)
    for a in result['articles']:store.append('news_article',a['id'],a)
    write_json(root/'data/v3/news.json',dict(result,record_id=rid))
    return {'record_id':rid,'articles':len(result['articles']),'direction':result['direction'],'health':result['health'],'ai':result.get('ai',{}).get('status','not_requested')}


def download_market(root,start,end):
    key=os.getenv('FINZDATA_API_KEY')
    if not key:raise ValueError('Configure FINZDATA_API_KEY privately before downloading')
    folder=root/'data/v3/finz';folder.mkdir(parents=True,exist_ok=True);frames=[]
    for month in pd.period_range(start,end,freq='M'):
        a=max(month.start_time,pd.Timestamp(start));b=min(month.end_time,pd.Timestamp(end))
        params={'root':'CL','interval':'1d','continuous':'false','adjust':'none','start':str(a.date()),'end':str(b.date()),'limit':100000,'format':'json'}
        response=requests.get('https://api.finzdata.com/v1/futures/bars',params=params,headers={'X-API-Key':key},timeout=(10,60))
        if response.status_code!=200:raise ValueError('FinzData HTTP '+str(response.status_code)+'; previous data retained')
        obj=response.json()
        if isinstance(obj,dict) and any(obj.get(k) for k in ['truncated','has_more','next_cursor']):raise ValueError('Incomplete FinzData response; narrow the download range')
        data=obj.get('data',obj) if isinstance(obj,dict) else obj
        if isinstance(data,dict) and 'columns' in data and 'rows' in data:frame=pd.DataFrame(data['rows'],columns=data['columns'])
        elif isinstance(data,list):frame=pd.DataFrame(data)
        else:raise ValueError('Unsupported FinzData response shape')
        if frame.empty or len(frame)>=100000:raise ValueError('Empty or potentially truncated monthly data')
        digest=hashlib.sha256(response.content).hexdigest();(folder/(digest+'.json')).write_bytes(response.content)
        Store(root,'curator').append('observation','finz-'+str(month),{'sha256':digest,'raw_path':str(Path('data/v3/finz')/(digest+'.json')),'retrieved_at':utc_now().isoformat(),'rows':len(frame),'params':params})
        frames.append(frame)
    allbars=pd.concat(frames,ignore_index=True)
    if allbars.duplicated(['contract','date']).any():raise ValueError('Duplicate market observations require review')
    allbars.to_parquet(folder/'bars.parquet',index=False)
    return {'rows':len(allbars),'contracts':allbars.contract.nunique(),'start':allbars.date.min(),'end':allbars.date.max()}


def build_market(root):
    p=root/'config/v3';paths=[root/'data/v3/finz/bars.parquet',p/'sessions.csv',p/'expiries.csv']
    if any(not x.exists() for x in paths):raise ValueError('Need FinzData archive, verified sessions.csv and expiries.csv; see docs/v3/SETUP.md')
    d,audit=dataset(pd.read_parquet(paths[0]),pd.read_csv(paths[1]),pd.read_csv(paths[2]))
    d.to_parquet(root/'data/v3/market_dataset.parquet',index=False)
    write_json(root/'data/v3/market_quality.json',audit)
    return {'eligible_origins':len(d),'excluded':len(audit['excluded_origins']),'rejected_bars':len(audit['rejected_bars'])}


def doctor(root):
    return {'version':'3.0-development','credentials_present':{k:bool(os.getenv(k)) for k in ['FINZDATA_API_KEY','GROQ_API_KEY','ATLAS_V3_READER_DATABASE_URL','ATLAS_V3_WORKER_DATABASE_URL','ATLAS_V3_CURATOR_DATABASE_URL']},
      'inputs_present':{p:(root/p).exists() for p in ['config/v3/sessions.csv','config/v3/expiries.csv','config/v3/eia_releases.csv','data/v3/finz/bars.parquet','data/v3/market_dataset.parquet','artifacts/v3/frozen_policy.json']},
      'oilprice_automation_enabled':os.getenv('ATLAS_OILPRICE_AUTOMATION_APPROVED')=='true','notice':'Presence is not a successful connection or a validated model.'}
