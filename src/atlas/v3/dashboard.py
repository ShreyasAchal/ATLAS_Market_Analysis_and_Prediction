"""V3 views inside the existing Streamlit app; source dates and gaps stay visible."""
import os,time
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from atlas.storage import read_json
from atlas.settings import verify_password
from .pipeline import doctor
from .store import Store

@st.dialog('Explanation and evidence',width='large')
def detail(title,payload):
    st.subheader(title)
    if isinstance(payload,str):st.markdown(payload)
    else:st.json(payload)

@st.dialog('Developer sign-in')
def login():
    with st.form('v3_login'):
        password=st.text_input('Developer password',type='password')
        submit=st.form_submit_button('Sign in')
    if submit:
        if time.time()<st.session_state.get('v3_retry',0):st.error('Please wait before retrying.')
        elif verify_password(password,os.getenv('ATLAS_PASSWORD_HASH','')):
            st.session_state.v3_expires=time.time()+1800;st.rerun()
        else:
            st.session_state.v3_retry=time.time()+10;st.error('Password not recognised. Run python -m atlas.cli setup locally.')

def load(root,name,default=None):
    p=root/name
    if os.getenv('ATLAS_RESEARCH_SNAPSHOT')=='1' and name.startswith(('data/','artifacts/')):p=root/'demo/v3'/name
    return read_json(p) if p.exists() else default

def main(root):
    st.markdown('''<style>.block-container{max-width:1320px;padding-top:2rem} [data-testid="stMetric"]{border:1px solid #344154;border-radius:14px;padding:16px}h1{letter-spacing:-1px}</style>''',unsafe_allow_html=True)
    dev=time.time()<st.session_state.get('v3_expires',0)
    st.sidebar.title('◈ ATLAS');st.sidebar.caption('V3 · WTI research workspace')
    st.sidebar.write('Market forecast · Fundamentals · News context')
    if dev:
        st.sidebar.success('Developer session')
        if st.sidebar.button('Sign out'):st.session_state.v3_expires=0;st.rerun()
    elif st.sidebar.button('Developer sign-in'):login()
    choices=['Overview','Fundamentals','News & context','Market data']+(['Developer tools'] if dev else [])
    page=st.sidebar.radio('Workspace',choices)
    st.sidebar.caption('Context checks do not alter the market model probabilities. Research prototype.')
    f=load(root,'data/v3/fundamentals.json',{});n=load(root,'data/v3/news.json',{});m=load(root,'data/v3/forecast.json',{})
    st.title(page)
    snapshot=os.getenv('ATLAS_RESEARCH_SNAPSHOT')=='1'
    if snapshot:st.info('Read-only research snapshot · not a live trading service. Dates shown belong to the saved observations.')
    now=pd.Timestamp.now(tz='UTC')
    if f.get('next_release_at') and now>=pd.Timestamp(f['next_release_at']):
        f=dict(f,historical_only=True)
    evaluation=load(root,'artifacts/v3/research_summary.json',{})
    if evaluation:st.caption('Model evaluation: '+evaluation.get('conclusion','Exploratory research'))
    if page=='Overview':
        st.caption('Three-session market direction, with independent petroleum and news context.')
        a,b,c=st.columns(3)
        with a:
            st.subheader('Market data');st.metric('Direction',m.get('display_direction','Awaiting final price data' if evaluation else 'Awaiting evaluated model'))
            st.caption('FinzData daily close · individual CL contracts')
            if m:
                st.caption(m.get('model_name','Market model'))
                if m.get('experimental'):st.warning(m.get('selection_notice','Experimental model; probabilities are not validated confidence.'))
                if m.get('comparison_models') and st.button('Compare market models'):detail('Comparison forecasts',m['comparison_models'])
                st.write(m.get('probabilities',{}));st.caption(m['contract']+' · Reference '+m['reference_date']+' · Target '+m['target_date'])
                st.caption('Calibration: '+m.get('calibration','unavailable'))
                if now>=pd.Timestamp(m['target_close_at']):st.warning('Saved forecast target has passed; this is historical, not a current outlook.')
            else:st.write('An evaluated model is available, but a current forecast requires complete final price inputs.' if evaluation else 'Data and evaluation checks must finish before a forecast is published.')
            state=load(root,'data/v3/market_status.json',{})
            if state.get('status') not in (None,'current'):st.warning(state.get('reason',state['status']))
        with b:
            st.subheader('Fundamentals');st.metric('Assessment',f.get('label','Awaiting EIA data').title())
            st.caption('Evidence: '+f.get('strength','unavailable'))
            if f.get('historical_only'):st.warning('Historical assessment · publication window unverified or no longer current')
            st.write(f.get('summary','Refresh the official EIA series.'))
        with c:
            st.subheader('News & context');st.metric('Context',n.get('direction','unavailable').title())
            st.write(n.get('summary','Weekly interpretation not yet available.'))
        if m:
            from .news import context_check
            check=lambda direction,start,end,available:context_check(m['direction'],direction,m['reference_close_at'],m['target_close_at'],start,end,available)
            st.write('Fundamentals: '+check(f.get('label','unavailable'),f.get('release_at'),f.get('next_release_at'),bool(f) and not f.get('historical_only',True)))
            st.write('News: '+check(n.get('direction','unavailable'),n.get('week_start'),n.get('week_end'),n.get('coverage')=='complete'))
        st.info('No blended forecast. Context never changes the market probabilities. Missing or non-overlapping windows remain explicitly unavailable.')
    elif page=='Fundamentals':
        view=st.radio('View',['Latest weekly report','Reference & baselines','Year & monthly context'],horizontal=True)
        if view=='Latest weekly report':
            if not f:st.info('No EIA assessment stored.');return
            st.subheader(f['label'].title()+' · '+f['strength']+' evidence')
            st.caption('Observed week: '+f['observed_week']+' · Publication: '+str(f.get('release_at') or 'not verified'))
            st.link_button('Open EIA weekly petroleum report',f['source_url'])
            st.write(f['summary'])
            for warning in f['warnings']:st.warning(warning)
            if f.get('next_release_at'):st.caption('Assessment ends at next release: '+f['next_release_at'])
            ai=f.get('ai',{})
            st.subheader('AI commentary · separate from the Python assessment')
            if ai.get('status') in ('accepted','accepted_with_warnings'):
                output=ai['output']
                if ai.get('disagrees_with_python'):
                    st.warning('Alternative AI interpretation: '+output['interpretation']+'. The Python assessment above is unchanged.')
                for title,key in [('Summary','summary'),('Seasonal context','seasonal_context')]:
                    point=output.get(key)
                    if point:
                        st.markdown('**'+title+'**');st.write(point['text'])
                        if point.get('evidence_type')=='methodology':st.caption('ATLAS methodology note · not an EIA observation')
                        for eid in point['evidence_ids']:
                            source=f['comparisons'].get(eid,{})
                            if source.get('url'):st.link_button(source.get('name',eid),source['url'],key='ai_'+key+'_'+eid)
                    else:st.caption(title+' withheld because its claims could not be checked.')
                for title,key in [('Supporting interpretation','supporting_points'),('Opposing interpretation','opposing_points'),('Limitations','limitations')]:
                    for i,point in enumerate(output.get(key,[])):
                        st.markdown('**'+title+'**');st.write(point['text'])
                        if point.get('evidence_type')=='methodology':st.caption('ATLAS methodology note · not an EIA observation')
                        for eid in point['evidence_ids']:
                            source=f['comparisons'].get(eid,{})
                            if source.get('url'):st.link_button(source.get('name',eid),source['url'],key=f'ai_{key}_{i}_{eid}')
                if ai.get('warnings'):
                    st.warning('Some commentary checks raised warnings. Unverifiable points were withheld; other commentary is retained.')
                    if st.button('View commentary warnings'):detail('Commentary checks',ai['warnings'])
                st.caption('AI interpretation is not independently fact-checked and cannot change the Python label, evidence strength or market probabilities.')
                if dev and ai.get('withheld_claims'):
                    if st.button('Inspect withheld claims (developer)'):detail('Unverified AI text — do not treat as facts',ai['withheld_claims'])
            else:st.caption('AI commentary unavailable or not requested. Python assessment is retained.')
            rows=[{'Indicator':x['name'],'Latest':x['value'],'Previous':x['previous'],'Weekly change':x['weekly_change'],'Unit':x['unit'],'Seasonal position':x['level_position']} for x in f['comparisons'].values()]
            st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
            if st.button('How seasonal comparisons work'):detail('Seasonality','We compare the previous five completed years around the same seasonal date. We show both the usual level and the usual four-week rise or fall. P10–P90 is a historical range, not a forecast interval.')
        elif view=='Reference & baselines':
            st.markdown((root/'docs/v3/ATLAS_Fundamentals_Compact_Reference.md').read_text())
        else:
            p=(root/'demo/v3' if snapshot else root)/'data/v3/eia_history.csv'
            if not p.exists():st.info('Retrieve EIA history first.');return
            d=pd.read_csv(p,index_col=0,parse_dates=True);key=st.selectbox('Indicator',list(d.columns))
            from .fundamentals import comparisons,INDICATORS
            year=int(d.index.max().year);current=d.loc[str(year),key].dropna();fig=go.Figure()
            # Same transformation as baseline: four-week means for flows.
            s=d[key].rolling(4).mean() if INDICATORS[key][2]=='flow' else d[key]
            from .fundamentals import stats
            current=s.loc[str(year)].dropna();base=[stats(s,t) for t in current.index]
            fig.add_trace(go.Scatter(x=current.index,y=[x['p10'] for x in base],name='Historical P10',line=dict(width=0)))
            fig.add_trace(go.Scatter(x=current.index,y=[x['p90'] for x in base],fill='tonexty',name='Historical P10–P90',line=dict(width=0)))
            fig.add_trace(go.Scatter(x=current.index,y=[x['median'] for x in base],name='Seasonal median',line=dict(dash='dash')))
            fig.add_trace(go.Scatter(x=current.index,y=current,name=str(year)))
            st.plotly_chart(fig,width='stretch');st.caption('Five completed years · ±14 calendar days · historical comparison, not a forecast band')
            rows=load(root,'data/v3/fundamentals_monthly.json',[])
            st.dataframe(pd.DataFrame([r for r in rows if r['indicator']==key and r['month'].startswith(str(year))]),hide_index=True)
    elif page=='News & context':
        view=st.radio('View',['This week','Monthly watchlist','Annual history'],horizontal=True)
        context=load(root,'docs/v3/news/context_2026.json',{})
        if view=='This week':
            st.caption('Reporting week: '+str(n.get('week_start','not collected'))+' to '+str(n.get('week_end','not collected')))
            st.write(n.get('summary','Interpretation unavailable'));st.caption('Coverage: '+n.get('coverage','unavailable'))
            for a in n.get('articles',[]):
                with st.container(border=True):
                    st.subheader(a['title']);tag=a.get('tag');color={'bullish':'green','bearish':'red','mixed':'orange','unclear':'gray'}.get(tag,'gray')
                    st.markdown(f':{color}-badge[{tag.title() if tag else "Interpretation unavailable"}]')
                    st.caption(a['published_at']+' · '+a['content_level'])
                    st.write(a.get('summary',{}).get('text',a['text']))
                    st.link_button('Read original article',a['url'])
                    if a.get('mechanism') and st.button('Why it matters',key=a['id']):detail('Potential price implication',a['mechanism']['text'])
            if not n.get('articles'):st.info('No eligible articles stored for this reporting week. This does not mean no market developments occurred.')
        elif view=='Monthly watchlist':
            st.warning('Manually maintained context · '+context.get('review_status','unavailable'))
            for x in context.get('watchlist',[]):
                with st.container(border=True):st.subheader(x['event']);st.write(x['implication']);st.caption(x['review_trigger'])
        else:
            st.caption('EIA Cushing WTI spot · USD/barrel · distinct from CL futures training data')
            d=pd.read_csv(root/'docs/v3/news/monthly_wti_2026.csv');fig=go.Figure()
            fig.add_trace(go.Scatter(x=d.month,y=d.low_daily_spot_usd_bbl,line=dict(width=0),name='Lowest daily spot'))
            fig.add_trace(go.Scatter(x=d.month,y=d.high_daily_spot_usd_bbl,fill='tonexty',line=dict(width=0),name='Monthly daily-spot range'))
            fig.add_trace(go.Scatter(x=d.month.iloc[:10],y=d.mean_usd_bbl.iloc[:10],name='Monthly mean'))
            fig.add_trace(go.Scatter(x=d.month.iloc[9:],y=d.mean_usd_bbl.iloc[9:],line=dict(dash='dash'),name='Provisional November'))
            st.plotly_chart(fig,width='stretch');st.caption('Prices through '+context.get('price_cutoff_date','unknown')+'. Shading is the observed daily-spot range, not intraday highs/lows or uncertainty.')
            st.dataframe(d,hide_index=True)
            month=st.selectbox('Month',[x['month'] for x in context.get('months',[])])
            for x in context.get('months',[]):
                if x['month']==month:
                    st.subheader(x['title']);st.write(x['narrative']);st.caption(x['status'])
                    for sid in x.get('source_ids',[]):st.write(context['sources'].get(sid,''))
    elif page=='Market data':
        st.write('Three-session market direction: bearish, neutral or bullish. Fundamentals and news provide separate context checks.')
        if not evaluation:
            st.warning('Evaluation summary is not available in this installation.')
        else:
            st.subheader('What the evaluation shows')
            st.warning(evaluation['conclusion'])
            st.caption(evaluation['period_note'])
            st.dataframe(pd.DataFrame(evaluation['comparison']),hide_index=True,width='stretch')
            if st.button('Understand these results'):detail('Model evaluation', 'Macro-F1 measures performance across all three directions. Balanced accuracy gives each direction equal importance. Higher is better for both. Lower probability loss is better. Compare probabilities against historical frequency: momentum is a hard-label rule, so its one-hot probability loss is not a useful probability benchmark. Reused historical results are exploratory; they do not establish future accuracy.')
            if st.button('How the model was chosen'):detail('Selection and limitations',evaluation['method'])
            if evaluation.get('experiments'):
                st.subheader('Improvement experiments')
                st.write(evaluation['experiment_note'])
                if st.button('Compare the tested approaches'):detail('Development comparison',evaluation['experiments'])
        if st.button('What does neutral mean?'):detail('Neutral and uncertainty','Neutral predicts an endpoint inside a volatility-scaled boundary after three sessions. Uncertainty means the model lacks strong evidence for any class. The boundary is not a predicted price range.')
        if dev:
            quality=load(root,'data/v3/market_quality.json',{})
            if st.button('? Data exclusions and validation'):detail('Data quality',quality)
            report=load(root,'artifacts/v3/development_report.json',{})
            if report and st.button('Inspect original model grid'):detail('Development candidates',report['candidates'])
    else:
        st.caption('Configuration presence is not proof of successful access.')
        st.json(doctor(root))
        if st.button('? Source and AI status'):detail('Source health','A collected article can exist without an accepted AI interpretation. Disabled sources, stale caches and rejected explanations remain visible. Groq cannot edit historical context.')
        st.json(n.get('health',[]))
        if n.get('ai'):st.json(n['ai'])
        if f:st.json({k:f.get(k) for k in ['rule_version','sensitivity','failures','ai_status']})
        st.caption('Run refresh and training commands from the terminal. No training happens when a user opens a page.')
