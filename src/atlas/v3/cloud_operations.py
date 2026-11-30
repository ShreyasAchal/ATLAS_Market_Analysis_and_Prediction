"""Explicit administrator operations, isolated until a complete release is saved."""
from pathlib import Path
import json
import shutil
import tempfile

import pandas as pd

from atlas.storage import write_json, utc_now
from . import cloud, pipeline, display_data
from .store import Store

ACTIONS = ('Refresh fundamentals', 'Refresh weekly news', 'Refresh display charts',
           'Update market data', 'Generate forecast', 'Score completed forecasts')


def merge_bars(old, new):
    """New provider vintages replace matching rows, including status downgrades.

    Old releases preserve the superseded data. Preliminary observations remain
    preliminary; dataset rebuilding removes their eligibility for inference.
    """
    required = {'contract','date','root','open','high','low','close','volume','status'}
    for frame in [old,new]:
        if not required <= set(frame) or frame.duplicated(['contract','date']).any():
            raise cloud.CloudError('Resolve missing fields or duplicate price observations before updating.')
    old,new=old.copy(),new.copy()
    for frame in [old,new]:
        frame['date']=pd.to_datetime(frame.date,errors='raise')
        if frame.date.isna().any() or frame.duplicated(['contract','date']).any():
            raise cloud.CloudError('Invalid or duplicate normalized session dates.')
    if new.empty:raise cloud.CloudError('No new prices returned; previous archive retained.')
    return pd.concat([old,new]).drop_duplicates(['contract','date'],keep='last').sort_values(['date','contract']).reset_index(drop=True)


def update_market(root, now=None):
    end = pd.Timestamp(now or utc_now()).tz_convert('America/New_York').date()
    path = root/'data/v3/finz/bars.parquet'
    if not path.exists():
        raise cloud.CloudError('Upload the existing historical archive first. Online updates do not download all history.')
    old=pd.read_parquet(path)
    if old.empty:raise cloud.CloudError('The historical archive is empty.')
    latest=pd.to_datetime(old.date).max()
    # A bounded catch-up plus revision overlap; repeated clicks catch up stale archives.
    start=latest-pd.Timedelta(days=14)
    end=min(pd.Timestamp(end),start+pd.Timedelta(days=60))
    if start>end:raise cloud.CloudError('Archive dates are ahead of the current date.')
    with tempfile.TemporaryDirectory() as temp:
        stage=Path(temp)
        pipeline.download_market(stage,str(start.date()),str(end.date()))
        new=pd.read_parquet(stage/'data/v3/finz/bars.parquet')
    dates=pd.to_datetime(new.date)
    if (dates<start).any() or (dates>end).any():
        raise cloud.CloudError('Provider returned prices outside the requested range.')
    merged=merge_bars(old,new);merged.to_parquet(path,index=False)
    audit=pipeline.build_market(root)
    Store(root,'curator').append('observation','cloud-market-update',
        {'start':str(start.date()),'end':str(end.date()),'downloaded_rows':len(new),
         'archive_rows':len(merged),'retrieved_at':utc_now().isoformat(),
         'archive_sha256':cloud.digest(path.read_bytes())})
    return dict(audit,archive_rows=len(merged),downloaded_rows=len(new),through=str(end.date()))


def run(repo, root, action, use_ai=False):
    if action == 'Refresh fundamentals':return pipeline.refresh_fundamentals(root,use_ai=use_ai)
    if action == 'Refresh weekly news':return pipeline.refresh_news(root,use_ai=use_ai)
    if action == 'Refresh display charts':
        now=pd.Timestamp.now(tz='America/New_York')
        # One year of display data; never used as fallback training/inference prices.
        return display_data.refresh(root,str((now-pd.DateOffset(years=1)).date()),str(now.date()))
    if action == 'Update market data':return update_market(root)
    if action == 'Generate forecast':
        from .forecast import generate
        return generate(root,bundle_loader=lambda ref:cloud.frozen_bundle(repo,root,ref))
    if action == 'Score completed forecasts':
        from .primary import score_outcomes
        return score_outcomes(root,utc_now())
    raise cloud.CloudError('Unknown online operation.')


def execute(repo, client, action, use_ai=False, upload=None):
    client.authorize(admin=True)
    expected=client.head()
    if upload is not None and expected:
        raise cloud.CloudError('Initial upload is only allowed before the first release; existing history is protected.')
    with tempfile.TemporaryDirectory(prefix='atlas-operation-') as temp:
        root=Path(temp)
        if expected:
            shutil.copytree(cloud.materialize(repo,client,expected),root,dirs_exist_ok=True)
        else:cloud.scaffold(repo,root)
        if upload is not None:
            cloud.unpack(repo,upload,root)
            result={'status':'private bundle verified','files':sum((root/n).exists() for n in cloud.FILES)}
            action='Initial private bundle'
        else:result=run(repo,root,action,use_ai)
        write_json(root/'data/v3/cloud_operation.json',{'operation':action,'completed_at':utc_now().isoformat(),'result':result})
        revision=client.publish(cloud.pack(repo,root),expected,action)
    return {'revision':revision,'result':result}
