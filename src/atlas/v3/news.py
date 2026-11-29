"""Small allowlisted feed; annual context stays administrator-owned."""
import hashlib
import re
from urllib.parse import urlparse,urlunparse,parse_qsl,urlencode
from xml.etree import ElementTree
from email.utils import parsedate_to_datetime
import pandas as pd
from bs4 import BeautifulSoup
from atlas.http import Fetcher

SOURCES={
 'eia':{'name':'EIA Today in Energy','feed':'https://www.eia.gov/rss/todayinenergy.xml','host':'www.eia.gov','enabled':True},
 'oilprice':{'name':'OilPrice','feed':'https://oilprice.com/rss/main','host':'oilprice.com','enabled':False,'reason':'Automated-use permission pending'},
}

def canonical_url(url):
    u=urlparse(url)
    return urlunparse((u.scheme.lower(),u.netloc.lower(),u.path.rstrip('/'),'',urlencode(sorted((k,v) for k,v in parse_qsl(u.query) if not k.lower().startswith(('utm_','fbclid','gclid')))),''))

def reporting_week(now):
    t=pd.Timestamp(now)
    if t.tzinfo is None: raise ValueError('Cutoff requires timezone')
    t=t.tz_convert('UTC');start=t.normalize()-pd.Timedelta(days=t.weekday())
    return start,start+pd.Timedelta(days=7)

def parse_rss(body,source,cutoff):
    start,end=reporting_week(cutoff); out=[]
    tree=ElementTree.fromstring(body)
    for item in tree.findall('.//item'):
        title=item.findtext('title') or '';url=canonical_url(item.findtext('link') or '')
        if urlparse(url).scheme!='https' or urlparse(url).netloc!=SOURCES[source]['host']: continue
        rawdate=item.findtext('pubDate') or ''
        try:
            date=pd.Timestamp(parsedate_to_datetime(rawdate))
            if date.tzinfo is None:continue # Do not invent times at a reporting boundary.
            date=date.tz_convert('UTC')
        except (ValueError,TypeError):continue
        if not start<=date<min(end,pd.Timestamp(cutoff)):continue
        excerpt=BeautifulSoup(item.findtext('description') or '', 'html.parser').get_text(' ',strip=True)
        if not re.search(r'\b(oil|crude|petroleum|opec|refiner\w*|gasoline|distillate|hormuz)\b',title+' '+excerpt,re.I):continue
        text=(title+'\n'+excerpt)[:2500];rid=hashlib.sha256(url.encode()).hexdigest()
        out.append({'id':rid,'title':title,'url':url,'published_at':date.isoformat(),'source':source,'text':text,'content_level':'rss_excerpt' if excerpt else 'headline_only','content_hash':hashlib.sha256(text.encode()).hexdigest(),'tag':None,'interpretation_status':'not_requested'})
    # Exact syndication detection; event grouping receives explicit IDs separately.
    seen=set();unique=[]
    for a in out:
        titlekey=re.sub(r'\W+',' ',a['title'].lower()).strip()
        if a['id'] in seen or titlekey in seen:continue
        seen.update([a['id'],titlekey]);a['event_id']=hashlib.sha256(titlekey.encode()).hexdigest();unique.append(a)
    return unique

def collect(root,cutoff,offline=False,oilprice_permission=False):
    articles=[];health=[];fetch=Fetcher(root,ttl_hours=6,offline=offline)
    for sid,source in SOURCES.items():
        if not source['enabled'] and not(sid=='oilprice' and oilprice_permission):
            health.append({'source':sid,'status':'disabled','reason':source.get('reason')});continue
        try:
            body,meta=fetch.get('v3_news_'+sid,source['feed'])
            items=parse_rss(body,sid,cutoff)
            for a in items:
                a['fetched_at']=meta['retrieved_at']
                # Official EIA articles: retain a bounded permitted excerpt and provenance.
                if sid=='eia':
                    try:
                        page,article_meta=fetch.get('v3_article_'+a['id'],a['url'])
                        soup=BeautifulSoup(page,'html.parser');node=soup.select_one('.tie-article')
                        if node:
                            for tag in node.select('script,style,nav'):tag.decompose()
                            text=node.get_text(' ',strip=True)
                            if len(text)>100:
                                a['text']=text[:5000];a['content_level']='article_excerpt' if len(text)>5000 else 'full_article'
                                a['content_hash']=hashlib.sha256(a['text'].encode()).hexdigest()
                                a['article_retrieved_at']=article_meta['retrieved_at']
                    except (RuntimeError,ValueError):a['article_fetch_status']='failed_rss_retained'
            articles.extend(items)
            health.append({'source':sid,'status':meta['fetch_mode'],'items':len(items),'retrieved_at':meta['retrieved_at']})
        except (RuntimeError,ValueError,ElementTree.ParseError) as exc:
            health.append({'source':sid,'status':'failed','reason':str(exc)[:200]})
    start,end=reporting_week(cutoff)
    return {'week_start':start.isoformat(),'week_end':end.isoformat(),'cutoff':pd.Timestamp(cutoff).isoformat(),'articles':articles,'health':health,'coverage':'incomplete','summary':'Interpretation unavailable','direction':'unavailable'}

def context_check(market_direction,context_direction,market_start,market_end,context_start,context_end,available=True):
    if not available or context_direction=='unavailable':return 'Insufficient coverage'
    if not all([market_start,market_end,context_start,context_end]):return 'Not directly comparable'
    times=list(map(pd.Timestamp,[market_start,market_end,context_start,context_end]))
    if any(t.tzinfo is None for t in times):raise ValueError('Comparison requires timezone-aware timestamps')
    ms,me,cs,ce=times
    if ms<cs or me>ce:return 'Not directly comparable'
    if context_direction=='mixed':return 'Mixed'
    if context_direction not in ('bullish','bearish') or market_direction not in ('bullish','bearish'):return 'Unclear'
    return 'Supporting' if market_direction==context_direction else 'Opposing'
