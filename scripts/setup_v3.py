"""Run locally. Secrets are entered without echo and are never printed."""
from pathlib import Path
import getpass,json,os
from dotenv import dotenv_values
root=Path(__file__).resolve().parents[1];path=root/'.env'
values=dict(dotenv_values(path)) if path.exists() else {}
for key in ['FINZDATA_API_KEY','GROQ_API_KEY','ATLAS_V3_READER_DATABASE_URL','ATLAS_V3_WORKER_DATABASE_URL','ATLAS_V3_CURATOR_DATABASE_URL']:
    value=getpass.getpass(key+' (Enter keeps existing; input hidden): ').strip()
    if value:values[key]=value
path.write_text('\n'.join(k+'='+json.dumps(str(v)) for k,v in values.items() if v is not None)+'\n',encoding='utf-8')
if os.name!='nt':path.chmod(0o600)
print('Saved private local settings. Restart Streamlit. No keys were printed.')
