import argparse,json
from pathlib import Path
from atlas.settings import settings
from . import pipeline
from .store import Store

def main():
    p=argparse.ArgumentParser(description='ATLAS V3 development commands')
    p.add_argument('command',choices=['doctor','refresh-display','reconcile-market','import-context','fundamentals','news','download-market','build-market','sync','restore','develop','validate-policy','benchmark','forecast','score-outcomes'])
    p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--offline',action='store_true');p.add_argument('--ai',action='store_true')
    p.add_argument('--contract',help='Optional CL contract for the display-only hourly chart');p.add_argument('--start',default='2008-01-01');p.add_argument('--end');p.add_argument('--role',choices=['reader','worker','curator'],default='reader')
    args=p.parse_args();r=args.root.resolve();settings(r)
    try:
        if args.command=='doctor':out=pipeline.doctor(r)
        elif args.command=='refresh-display':
            from .display_data import refresh
            if not args.end:raise ValueError('Provide --start and --end for display history')
            out=refresh(r,args.start,args.end,args.contract)
        elif args.command=='reconcile-market':
            from .reconcile import reconcile
            out=reconcile(r)
        elif args.command=='import-context':out=pipeline.import_context(r)
        elif args.command=='fundamentals':out=pipeline.refresh_fundamentals(r,args.offline,args.ai)
        elif args.command=='news':out=pipeline.refresh_news(r,args.offline,args.ai)
        elif args.command=='download-market':
            if not args.end:raise ValueError('Provide --end explicitly for a reproducible snapshot')
            out=pipeline.download_market(r,args.start,args.end)
        elif args.command=='build-market':out=pipeline.build_market(r)
        elif args.command=='develop':
            from .experiment import develop
            out=develop(r)
        elif args.command=='validate-policy':
            from .experiment import validate_policy
            out=validate_policy(r)
        elif args.command=='benchmark':
            from .experiment import final_benchmark
            out=final_benchmark(r)
        elif args.command=='score-outcomes':
            from .primary import score_outcomes
            from atlas.storage import utc_now
            out=score_outcomes(r,utc_now())
        elif args.command=='forecast':
            from .forecast import generate
            out=generate(r)
        elif args.command=='sync':out=Store(r,args.role).sync()
        else:out={'restored':Store(r,args.role).restore()}
        print(json.dumps(out,indent=2,default=str));return 0
    except Exception as exc:
        print(json.dumps({'status':'stopped','error_type':type(exc).__name__,'reason':str(exc)[:400]}));return 1
if __name__=='__main__':raise SystemExit(main())
