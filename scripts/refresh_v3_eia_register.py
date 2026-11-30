import requests,re
import pandas as pd
from bs4 import BeautifulSoup
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parents[1];out=root/'data/v3/reference_evidence'
u='https://www.eia.gov/petroleum/supply/weekly/'
s=BeautifulSoup(requests.get(u,timeout=30).text,'html.parser')
links=[('https://www.eia.gov'+a['href']) for a in s.find_all('a',href=True) if '/archive/2026/' in a['href']]
exception={'2026-11-06':'2026-11-12','2026-10-09':'2026-10-15'}
def one(url):
 text=requests.get(url,timeout=30).text;name=url.split('/')[-1];(out/(name+'.html')).write_text(text)
 t=BeautifulSoup(text,'html.parser').get_text(' ',strip=True)
 m=re.search(r'Data for week ending\s+([A-Za-z]+ \d+, \d{4}).*?Release Date:\s+([A-Za-z]+ \d+, \d{4})',t,re.S)
 if not m:raise ValueError(url)
 week=pd.Timestamp(m[1]);release=pd.Timestamp(m[2]);hour=12 if str(week.date()) in exception else 10
 dt=(release+pd.Timedelta(hours=hour,minutes=0 if hour==12 else 30)).tz_localize('America/New_York').tz_convert('UTC')
 return dict(observed_week=str(week.date()),release_at=dt.isoformat(),verified=True,source=url)
rows=list(ThreadPoolExecutor(4).map(one,links));d=pd.DataFrame(rows).sort_values('release_at');assert d.iloc[-1].observed_week=='2026-11-20', 'Snapshot-specific register builder: review new schedule before running';d['next_release_at']=d.release_at.shift(-1);d.loc[d.index[-1],'next_release_at']='2026-12-02T15:30:00+00:00';d['schedule_source']='https://www.eia.gov/petroleum/supply/weekly/schedule.php'
d.to_csv(root/'config/v3/eia_releases.csv',index=False);print(d.to_string(index=False))
