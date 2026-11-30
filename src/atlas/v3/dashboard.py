"""ATLAS research interface. User briefing and protected developer diagnostics."""
import os,time
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from atlas.storage import read_json
from atlas.settings import verify_password
from .pipeline import doctor
from . import ui, market_view, introduction

NOTES={
 'crude':'Commercial crude held in storage, excluding the strategic reserve. A build can indicate supply exceeding refinery demand; imports and refinery activity help explain why.',
 'cushing':'Stocks at the Cushing delivery hub for WTI. Local draws can signal tighter availability, but flows and storage conditions also matter.',
 'gas_stock':'Gasoline in storage. Read alongside refinery output and seasonal consumption.',
 'dist_stock':'Distillate stocks, including diesel and heating oil. Freight demand and winter conditions can influence the seasonal pattern.',
 'production':'Estimated domestic crude production. Higher output adds supply, but a weekly change alone does not establish a price direction.',
 'runs':'Crude processed by refineries. Higher runs can draw crude stocks while adding refined products.',
 'utilisation':'How much operable refinery capacity is being used. Maintenance and seasonal demand affect its usual level.',
 'imports':'Crude entering the United States. Shipment timing can make a single week unusually noisy.',
 'exports':'Crude leaving the United States. Strong exports can reduce domestic stocks; port timing can affect weekly figures.',
 'gas_demand':'Gasoline products supplied: an estimate of disappearance from the primary supply system, not a direct measure of retail sales.',
 'dist_demand':'Distillate products supplied: an implied demand measure affected by freight, heating and reporting variation.',
 'total_demand':'Total petroleum products supplied. Four-week averages help reduce weekly noise.',
 'spr':'Government strategic crude stocks. Policy-related releases or purchases are context, not an independent directional vote.'}
TITLES={'Overview':('WTI market briefing','Price direction, petroleum fundamentals and news context. One research workspace.'),'Fundamentals':('The physical market','Read the latest EIA observations against recent changes and the seasonal baseline.'),'News & context':('Events shaping the market','A weekly reading list, a monthly watchlist and the year in perspective.'),'Market data':('Price & outlook','A three-session market estimate, with its assumptions and limitations in view.'),'Developer tools':('Research operations','Source health, evaluation and reproducibility. Restricted developer workspace.')}

def load(root,name,default=None):
    p=root/name
    if os.getenv('ATLAS_RESEARCH_SNAPSHOT')=='1' and name.startswith(('data/','artifacts/')):p=root/'demo/v3'/name
    return read_json(p) if p.exists() else default

def goto(page):st.session_state['workspace']=page

def expired(m):
    return bool(m.get('target_close_at')) and pd.Timestamp.now(tz='UTC')>=pd.Timestamp(m['target_close_at'])

@st.dialog('Explanation & evidence',width='large')
def detail(title,payload):
    st.subheader(title)
    if isinstance(payload,str):st.markdown(payload)
    elif isinstance(payload,list) and payload and isinstance(payload[0],dict):st.dataframe(pd.DataFrame(payload),hide_index=True,width='stretch')
    else:st.json(payload) # Structured diagnostics are invoked only by developer controls.

@st.dialog('Model outlook',width='large')
def forecast_detail(m):
    st.subheader('Three trading sessions ahead')
    st.write('The model estimates whether the same futures contract closes above, within or below a volatility-based movement boundary. These are experimental estimates, not verified confidence levels.')
    if not m:st.info('A current outlook will appear when all required final price inputs are available.');return
    if expired(m):st.warning('This saved outlook has expired. It is historical, not current.')
    st.caption(f"{m.get('contract','CL')} · Reference {ui.date(m.get('reference_date'))} → Target {ui.date(m.get('target_date'))}")
    for col,(label,value) in zip(st.columns(3),m.get('probabilities',{}).items()):col.metric(label.title(),f'{100*value:.1f}%')
    st.caption('Neutral means limited endpoint movement; it does not mean that the price will stay flat along the way.')
    st.warning('Historical testing has not established a reliable advantage over simple benchmarks. This outlook is for research.')
    if m.get('comparison_models'):
        st.markdown('**Comparison forecasts**')
        for name,item in m['comparison_models'].items():st.write(f"{name.title()}: {item.get('direction','unavailable').title()}")
        st.caption('Comparisons are recorded separately. They are not blended into the primary estimate.')

@st.dialog('Indicator reference',width='large')
def indicator_detail(key,item):
    st.subheader(item.get('name',key.replace('_',' ').title()))
    st.write(NOTES.get(key,'Read this observation alongside the other petroleum indicators.'))
    c1,c2=st.columns(2);c1.metric('Latest observation',ui.number(item.get('value')));c2.metric('Weekly change',ui.number(item.get('weekly_change')))
    st.caption(item.get('unit',''))
    base=item.get('seasonal_level',{})
    if base.get('available'):
        st.markdown('**Usual seasonal level**')
        st.write(f"Historical middle value: **{ui.number(base.get('median'))}**. The central historical range is **{ui.number(base.get('p10'))}–{ui.number(base.get('p90'))}** {item.get('unit','')}.")
        st.caption('Based on '+', '.join(map(str,base.get('years',[])))+'. This range describes historical observations, not future price uncertainty.')
    st.write('The assessment checks both the usual seasonal level and the usual four-week rise or fall. A seasonal change is not automatically a bullish or bearish surprise.')
    if item.get('url'):ui.source('Open official EIA series',item['url'])

@st.dialog('AI commentary',width='large')
def ai_detail(f,dev=False):
    ai=f.get('ai',{});output=ai.get('output',{})
    st.subheader('An explanation of the evidence')
    st.caption('AI interpretation is separate from the calculated assessment and does not change the market probabilities.')
    if ai.get('status') not in ('accepted','accepted_with_warnings'):
        st.info('AI commentary is not available for this saved assessment.');return
    if ai.get('disagrees_with_python'):st.warning('Alternative AI interpretation: '+output.get('interpretation','unclear')+'. The calculated assessment is unchanged.')
    for title,key in [('Summary','summary'),('Seasonal context','seasonal_context'),('Supporting interpretation','supporting_points'),('Opposing interpretation','opposing_points'),('Limitations','limitations')]:
        items=output.get(key,[]);items=items if isinstance(items,list) else [items]
        if items:
            st.markdown('**'+title+'**')
            for point in items:
                if not point:continue
                st.write(point.get('text',''))
                if point.get('evidence_type')=='methodology':st.caption('Methodology note · not an EIA observation')
                for eid in point.get('evidence_ids',[]):
                    s=f.get('comparisons',{}).get(eid,{})
                    if s.get('url'):ui.source('EIA · '+s.get('name','Source'),s['url'])
    if ai.get('warnings'):st.warning('Some commentary checks raised warnings. Unverifiable points were withheld; retained text still needs review.')
    if dev:
        st.json({'warnings':ai.get('warnings',[]),'withheld_claims':ai.get('withheld_claims',[])})

@st.dialog('Developer sign-in')
def login():
    st.caption('Protected research controls · 30-minute session')
    with st.form('v3_login'):
        password=st.text_input('Developer password',type='password');submit=st.form_submit_button('Sign in')
    if submit:
        if time.time()<st.session_state.get('v3_retry',0):st.error('Please wait before retrying.')
        elif verify_password(password,os.getenv('ATLAS_PASSWORD_HASH','')):st.session_state.v3_expires=time.time()+1800;st.rerun()
        else:st.session_state.v3_retry=time.time()+10;st.error('Password not recognised. Check the developer password configured for this installation.')

def spot_chart(root,height=330):
    path=root/'docs/v3/news/monthly_wti_2026.csv'
    if not path.exists():st.info('Historical price context has not been loaded.');return
    d=pd.read_csv(path);x=pd.to_datetime(d.month);fig=go.Figure()
    fig.add_trace(go.Scatter(x=x,y=d.low_daily_spot_usd_bbl,line=dict(width=0),showlegend=False,hoverinfo='skip'))
    fig.add_trace(go.Scatter(x=x,y=d.high_daily_spot_usd_bbl,fill='tonexty',fillcolor='rgba(66,110,84,.12)',line=dict(width=0),name='Observed daily-price range',hovertemplate='High $%{y:.2f}<extra></extra>'))
    # November is provisional in the supplied, dated research pack.
    complete=~d.month.eq('2026-11')
    fig.add_trace(go.Scatter(x=x[complete],y=d.loc[complete,'mean_usd_bbl'],name='Monthly mean',line=dict(color='#20584c',width=2.5),mode='lines+markers',marker_size=5,hovertemplate='$%{y:.2f}<extra>Monthly mean</extra>'))
    if (~complete).any():
        tail=d.tail(2);fig.add_trace(go.Scatter(x=pd.to_datetime(tail.month),y=tail.mean_usd_bbl,name='Provisional month',line=dict(color='#a67d37',width=2,dash='dot'),mode='lines+markers'))
    fig.update_yaxes(tickprefix='$');fig.update_xaxes(tickformat='%b');ui.chart(fig,height)
    context=load(root,'docs/v3/news/context_2026.json',{})
    st.caption('EIA Cushing WTI spot · USD/barrel · observations through '+ui.date(context.get('price_cutoff_date'))+'. Shading shows the observed daily-price range. This is historical spot data, not a live CL futures chart.')

def market_chart(root,m,snapshot):
    if market_view.chart(root,key='chart_'+st.session_state.get('workspace','Overview')):return
    path=root/'data/v3/finz/bars.parquet';dataset=root/'data/v3/market_dataset.parquet'
    if snapshot or not path.exists() or not dataset.exists():
        st.markdown('**WTI spot · the year in perspective**');spot_chart(root);return
    d=pd.read_parquet(dataset)
    if d.empty:st.info('Final market bars have not been loaded.');return
    contract=m.get('contract') or d.sort_values('date').iloc[-1].contract
    b=pd.read_parquet(path);b=b[b.contract.eq(contract)&b.status.eq('final')].copy();b['date']=pd.to_datetime(b.date);b=b.sort_values('date')
    if b.empty:st.info('No final bars are available for this contract.');return
    st.markdown('**'+contract+' · final daily bars**')
    period=st.radio('Chart window',['1 month','3 months','6 months'],index=1,horizontal=True,key='chart_window')
    months={'1 month':1,'3 months':3,'6 months':6}[period];b=b[b.date>=b.date.max()-pd.DateOffset(months=months)]
    fig=go.Figure(go.Candlestick(x=b.date,open=b.open,high=b.high,low=b.low,close=b.close,increasing_line_color='#20584c',decreasing_line_color='#a45a49',name=contract))
    fig.update_layout(xaxis_rangeslider_visible=False);fig.update_yaxes(tickprefix='$');ui.chart(fig)
    st.caption(f"FinzData supplied daily close · latest final bar {ui.date(b.date.max())}. One contract is shown throughout; gaps and contract differences are not filled with synthetic prices.")

def assessment_label(f):return {'insignificant':'No material signal','insufficient_evidence':'Insufficient evidence','mixed':'Mixed conditions'}.get(f.get('label'),str(f.get('label','Awaiting data')).title())
def outlook_label(m):return m.get('direction','Waiting for data').title() if m else 'Waiting for data'

def overview(root,f,n,m,snapshot):
    ui.section('01','Market pulse')
    chart_col,brief=st.columns([2.15,1],gap='large')
    with chart_col:
        with st.container(border=True):market_chart(root,m,snapshot)
    with brief:
        with st.container(border=True):
            ui.panel('Three-session market outlook',outlook_label(m),'Reference '+ui.date(m.get('reference_date'))+' → '+ui.date(m.get('target_date')) if m else 'A dated outlook appears once the required final prices are available.','Experimental' if m else 'Update pending','amber')
            if expired(m):st.warning('This saved outlook has expired. It is historical, not current.')
            if st.button('Understand the outlook',width='stretch'):forecast_detail(m)
        with st.container(border=True):
            st.markdown('**How to read this workspace**')
            st.caption('Market data provides the estimate. EIA fundamentals and news help you examine whether the surrounding evidence agrees. Their different time windows remain separate.')
            st.button('How the components connect',width='stretch',on_click=introduction.open_intro)
    ui.section('02','Independent context')
    a,b=st.columns(2,gap='medium')
    with a:
        with st.container(border=True):
            ui.html('<div class="card-head"><span class="stat-label">PETROLEUM FUNDAMENTALS</span><span class="card-number">EIA / WEEKLY</span></div>')
            ui.panel('Physical-market assessment',assessment_label(f),f.get('summary','The latest EIA assessment has not been loaded.'),'Historical' if f.get('historical_only') else ('Available' if f else 'Pending'),'amber' if f.get('historical_only') else 'gray')
            st.caption('Observation week ending '+ui.date(f.get('observed_week'))+' · Evidence: '+str(f.get('strength','unavailable')))
            st.button('Explore fundamentals →',on_click=goto,args=('Fundamentals',),width='stretch')
    with b:
        with st.container(border=True):
            ui.html('<div class="card-head"><span class="stat-label">NEWS & MARKET CONTEXT</span><span class="card-number">EVENTS / WEEKLY</span></div>')
            ui.panel('Contextual check',str(n.get('direction','Awaiting coverage')).replace('_',' ').title(),n.get('summary','Current-week news has not been assessed.'),'Incomplete coverage' if n.get('coverage')!='complete' else 'Source-backed','amber' if n.get('coverage')!='complete' else 'gray')
            st.caption(str(len(n.get('articles',[])))+' articles in the saved weekly collection')
            st.button('Open news & context →',on_click=goto,args=('News & context',),width='stretch')
    if m:
        from .news import context_check
        check=lambda direction,start,end,available:context_check(m['direction'],direction,m['reference_close_at'],m['target_close_at'],start,end,available)
        st.caption('Fundamentals: '+check(f.get('label','unavailable'),f.get('release_at'),f.get('next_release_at'),bool(f) and not f.get('historical_only',True))+' · News: '+check(n.get('direction','unavailable'),n.get('week_start'),n.get('week_end'),n.get('coverage')=='complete'))

def fundamentals(root,f,dev,snapshot):
    view=st.radio('View',['Latest weekly report','Reference & baselines','Year & monthly context'],horizontal=True)
    evidence=f.get('comparisons',{})
    if view=='Latest weekly report':
        if not f:st.info('No EIA assessment is available yet.');return
        a,b=st.columns([2,1])
        with a:
            ui.section('01','Weekly assessment');ui.panel('Combined reading',assessment_label(f),f.get('summary',''),'Historical assessment' if f.get('historical_only') else 'Weekly assessment','amber' if f.get('historical_only') else 'gray')
            st.caption('Week ending '+ui.date(f.get('observed_week'))+' · Published '+ui.date(f.get('release_at')))
            if f.get('next_release_at'):st.caption('Assessment window ends '+ui.date(f['next_release_at']))
            else:st.caption('Publication window is unverified. This is historical context, not a current weekly confirmation.')
        with b:
            with st.container(border=True):
                st.markdown('**Report & interpretation**');ui.source('Read the EIA weekly report ↗',f.get('source_url'))
                if st.button('Read AI commentary',width='stretch'):ai_detail(f,dev)
                st.caption('Evidence strength: '+f.get('strength','unavailable')+'. AI commentary is separate from the calculated assessment.')
                if f.get('ai',{}).get('warnings'):st.caption('Some AI claims were withheld. Read the commentary limitations before using it.')
                if f.get('ai',{}).get('disagrees_with_python'):st.caption('Alternative AI interpretation is available. The Python assessment is unchanged.')
        if f.get('warnings'):
            if st.button('Assessment limitations'):detail('What this assessment cannot establish','\n\n'.join(f['warnings']))
        ui.section('02','Key observations')
        keys=[x for x in ['crude','cushing','runs','utilisation'] if x in evidence]
        for col,key in zip(st.columns(max(1,len(keys))),keys):
            x=evidence[key]
            with col:
                with st.container(border=True):
                    ui.panel(x['name'],ui.number(x['value']),x['unit']);st.caption('Weekly change '+ui.number(x['weekly_change']))
                    if st.button('Details & usual range',key='indicator_'+key,width='stretch'):indicator_detail(key,x)
        ui.section('03','The wider petroleum picture')
        rows=[{'Indicator':x['name'],'Latest':round(x['value'],3),'Weekly change':round(x['weekly_change'],3),'Unit':x['unit'],'Seasonal level':x['level_position'].replace('_',' ').title()} for x in evidence.values()]
        st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
        if evidence:
            key=st.selectbox('Explore an indicator',list(evidence),format_func=lambda k:evidence[k]['name'])
            if st.button('Open indicator explanation'):indicator_detail(key,evidence[key])
        if dev and st.button('? Raw evidence and AI checks'):detail('Verified evidence and extraction diagnostics',f)
    elif view=='Reference & baselines':
        ui.section('01','A guide to the indicators')
        st.write('Use the same definitions and seasonal reference each week. A build or draw is read alongside supply, refinery activity and product conditions—not counted as a standalone vote.')
        if evidence:
            key=st.selectbox('Choose an indicator',list(evidence),format_func=lambda k:evidence[k]['name'])
            with st.container(border=True):
                st.subheader(evidence[key]['name']);st.write(NOTES.get(key,''));st.caption('Reported in '+evidence[key]['unit'])
                if st.button('View stored seasonal baseline'):indicator_detail(key,evidence[key])
        if st.button('How seasonal comparisons work'):detail('The seasonal reference','We compare observations with the previous five completed years around the same seasonal date. Both the usual level and the usual four-week change are checked. The central 80% historical range describes past conditions; it is not a price prediction. Flow indicators use four-week averages. Seasonal movement alone does not imply an unusual supply or demand shock.')
        if dev and st.button('? Full calculation specification'):detail('Implementation reference',(root/'docs/v3/ATLAS_Fundamentals_Compact_Reference.md').read_text())
    else:
        path=(root/'demo/v3' if snapshot else root)/'data/v3/eia_history.csv'
        if not path.exists():st.info('Historical EIA observations have not been loaded.');return
        from .fundamentals import INDICATORS,stats
        d=pd.read_csv(path,index_col=0,parse_dates=True);key=st.selectbox('Indicator',list(d.columns),format_func=lambda k:INDICATORS.get(k,('',k))[1]);year=int(d.index.max().year)
        s=d[key].rolling(4).mean() if INDICATORS[key][2]=='flow' else d[key];current=s.loc[str(year)].dropna();base=[stats(s,t) for t in current.index]
        ui.section('01',f'{year} against the seasonal range');fig=go.Figure()
        fig.add_trace(go.Scatter(x=current.index,y=[x['p10'] for x in base],line=dict(width=0),showlegend=False,hoverinfo='skip'))
        fig.add_trace(go.Scatter(x=current.index,y=[x['p90'] for x in base],fill='tonexty',fillcolor='rgba(66,110,84,.13)',name='Usual seasonal range',line=dict(width=0)))
        fig.add_trace(go.Scatter(x=current.index,y=[x['median'] for x in base],name='Seasonal middle',line=dict(dash='dot',color='#a67d37',width=1.5)))
        fig.add_trace(go.Scatter(x=current.index,y=current,name=str(year),line=dict(color='#20584c',width=2.5)));ui.chart(fig,390)
        st.caption('Five completed years · same seasonal date ±14 days · historical central 80% range. Values describe petroleum conditions, not predicted prices.')
        rows=load(root,'data/v3/fundamentals_monthly.json',[]);selected=[r for r in rows if r['indicator']==key and r['month'].startswith(str(year))]
        ui.section('02','Monthly record')
        clean=[{'Month':pd.Timestamp(r['month']).strftime('%B'),'Average':r['mean'],'Month-end observation':r['last'],'Change from prior month':r['change_from_prior_last'],'Coverage':'Complete' if r['complete_observations'] else 'Partial'} for r in selected]
        st.dataframe(pd.DataFrame(clean),hide_index=True,width='stretch');st.caption('Weekly observations grouped by week-ending month. Partial months are not treated as completed summaries.')

@st.dialog('Sources for this context',width='large')
def context_sources(sources,ids):
    st.subheader('Read the original sources')
    for sid in ids:
        label,url=ui.source_record(sources.get(sid,''));ui.source(label,url)

@st.dialog('Article context',width='large')
def article_detail(a):
    st.subheader(a.get('title','Article'));st.caption(ui.date(a.get('published_at')))
    st.write((a.get('mechanism') or {}).get('text','No supported price-impact explanation is available.'))
    st.caption('This tag describes a potential implication, not a separate forecast or probability. Publisher outlook and ATLAS interpretation may differ.')
    ui.source('Read the original article ↗',a.get('url'))

def news(root,n,dev):
    view=st.radio('View',['This week','Monthly watchlist','Annual history'],horizontal=True);context=load(root,'docs/v3/news/context_2026.json',{})
    if view=='This week':
        ui.section('01','Weekly reading list');ui.panel('Contextual check',str(n.get('direction','unavailable')).replace('_',' ').title(),n.get('summary','Current-week context has not been assessed.'),'Coverage incomplete' if n.get('coverage')!='complete' else 'Assessed','amber' if n.get('coverage')!='complete' else 'gray')
        st.caption(ui.date(n.get('week_start'))+' → '+ui.date(n.get('week_end'))+' · Dates belong to the saved collection.')
        for i,a in enumerate(n.get('articles',[])):
            with st.container(border=True):
                tag=a.get('tag') or 'Unassessed';tone={'bullish':'green','bearish':'red','mixed':'amber'}.get(tag,'gray')
                ui.html('<div class="card-head"><span class="source-label">'+ui.text(a.get('source','Original publisher'))+' · '+ui.text(ui.date(a.get('published_at')))+'</span>'+ui.badge(tag.title(),tone)+'</div>')
                st.subheader(a['title']);summary=a.get('summary',{});summary=summary.get('text') if isinstance(summary,dict) else summary
                st.write(summary or 'No checked summary is available. Open the original article to read the source directly.')
                st.caption('Available material: '+str(a.get('content_level','source excerpt')).replace('_',' '))
                c1,c2=st.columns(2)
                with c1:ui.source('Read article ↗',a.get('url'))
                with c2:
                    if st.button('Why it matters',key='news_'+str(i),width='stretch'):article_detail(a)
        if not n.get('articles'):ui.html('<div class="empty-note"><strong>The weekly reading list is awaiting an update.</strong><br>Historical context remains available in the other views. An empty list does not mean that no market events occurred.</div>')
        if dev and st.button('? Collection and interpretation checks'):detail('News diagnostics',n)
    elif view=='Monthly watchlist':
        ui.section('01','Developments to follow');st.caption('Manually maintained context · '+('Awaiting review' if 'pending' in context.get('review_status','') else context.get('review_status','Not reviewed').replace('_',' ')))
        for i,x in enumerate(context.get('watchlist',[])):
            with st.container(border=True):
                ui.html('<div class="source-label">WATCH '+str(i+1).zfill(2)+'</div>');st.subheader(x['event']);st.write(x['implication']);st.markdown('**What to watch next**');st.write(x['review_trigger'])
        if not context.get('watchlist'):st.info('The monthly watchlist has not been loaded.')
    else:
        ui.section('01','The year in perspective');spot_chart(root,390)
        if st.button('View monthly price table'):
            prices=pd.read_csv(root/'docs/v3/news/monthly_wti_2026.csv')
            columns={'month':'Month','mean_usd_bbl':'Average ($/bbl)','low_daily_spot_usd_bbl':'Lowest daily price ($/bbl)','high_daily_spot_usd_bbl':'Highest daily price ($/bbl)','mean_change_pct':'Average change from prior month (%)','observations':'Daily observations','last_observation':'Last observation','status':'Record status'}
            prices=prices[[c for c in columns if c in prices]].rename(columns=columns)
            if 'Record status' in prices:prices['Record status']=prices['Record status'].str.replace('_',' ').str.capitalize()
            detail('Historical WTI spot prices',prices.to_dict('records'))
        ui.section('02','Month-by-month context');months=context.get('months',[])
        if not months:st.info('The annual context record has not been loaded.');return
        month=st.selectbox('Month',[x['month'] for x in months],format_func=lambda m:pd.Timestamp(m).strftime('%B %Y'))
        x=next(x for x in months if x['month']==month)
        with st.container(border=True):
            st.subheader(x['title']);st.caption('Retrospective research · '+('Draft awaiting review' if 'pending' in x.get('status','') else x.get('status','').replace('_',' ')))
            st.write(ui.prose(x['narrative']))
            if st.button('Read supporting sources'):context_sources(context.get('sources',{}),x.get('source_ids',[]))

def market(root,m,evaluation,dev,snapshot):
    ui.section('01','Market history');market_chart(root,m,snapshot)
    a,b=st.columns([1.4,1])
    with a:
        with st.container(border=True):
            ui.panel('Three-session outlook',outlook_label(m),'Based on final daily prices for the selected CL contract.','Experimental','amber')
            if m:st.caption('Reference '+ui.date(m.get('reference_date'))+' · Target '+ui.date(m.get('target_date')))
            if expired(m):st.warning('This saved outlook has expired. It is historical, not current.')
            if st.button('View forecast details',width='stretch'):forecast_detail(m)
    with b:
        with st.container(border=True):
            st.markdown('**A research estimate**');st.write('The market model has not established a reliable advantage over simple benchmarks. Treat the direction and probabilities as experimental.')
            if st.button('How the model was chosen',width='stretch'):detail('Model choice','The primary model uses gradient boosting with 11 price, volatility, volume and contract-spread inputs. It was chosen after reviewing historical experiments. Logistic regression and momentum are retained as separate comparisons. This choice has not been independently validated on new observations.')
            if st.button('What does neutral mean?',width='stretch'):detail('Neutral and uncertainty','Neutral means the target close falls inside a volatility-scaled movement boundary. It does not predict a flat path. Uncertainty is different: the model may lack strong evidence for any direction. The neutral boundary is not a price-confidence interval.')
    if dev:
        ui.section('02','Developer evaluation')
        if evaluation:
            st.caption(evaluation.get('period_note',''));st.dataframe(pd.DataFrame(evaluation.get('comparison',[])),hide_index=True,width='stretch')
            if st.button('Understand these results'):detail('Model evaluation','Macro-F1 balances precision and recall across all directions. Balanced accuracy gives each direction equal importance. Lower log loss is better for probability quality. Compare probabilities with historical frequency; momentum is a hard-label rule. Reused historical periods do not establish future accuracy.')
            if st.button('Compare the tested approaches'):detail('Development experiments',evaluation.get('experiments',[]))
        if st.button('? Data exclusions and validation'):detail('Data-quality diagnostics',load(root,'data/v3/market_quality.json',{}))
        report=load(root,'artifacts/v3/development_report.json',{})
        if report and st.button('Inspect original model grid'):detail('Development candidates',report.get('candidates',[]))
        if st.button('? Saved forecast record'):detail('Forecast and provenance',m)

def developer(root,f,n):
    ui.section('01','Runtime readiness');st.caption('Presence of a credential or file does not prove a successful connection.')
    if st.button('? What these checks show'):detail('Runtime readiness','These checks report configuration presence and required files. They do not expose secret values. Source health describes retrieval success; AI status describes whether an interpretation passed its checks. These are engineering diagnostics, not forecast accuracy.')
    st.json(doctor(root));ui.section('02','Sources and interpretation')
    st.json({'news_source_health':n.get('health',[]),'news_ai':n.get('ai',{}),'fundamentals':{k:f.get(k) for k in ['rule_version','sensitivity','failures','ai_status']}})
    if st.button('? Inspect fundamentals evidence'):detail('Fundamentals diagnostics',f)
    st.caption('Refresh, training and outcome scoring are explicit terminal operations. Opening a page never trains a model.')

def landing(root,m,snapshot):
    ui.html('<section class="atlas-hero"><div class="hero-kicker">ENERGY INTELLIGENCE / INDEPENDENT RESEARCH</div><div class="atlas-hero-title">ATLAS</div><p class="atlas-hero-subtitle">Understand crude oil through price, fundamentals and the events shaping its future.</p></section>')
    left,right=st.columns([3,1],gap='large')
    with left:
        with st.container(border=True):market_chart(root,m,snapshot)
    with right:
        with st.container(border=True):market_view.pulse(root)
    _,centre,_=st.columns([1,1,1])
    with centre:
        st.button('Start analysis →',type='primary',width='stretch',on_click=goto,args=('Overview',))
        st.button('Discover how ATLAS works',width='stretch',on_click=introduction.open_intro)
    st.caption('Explore the chart, then open the research workspace. Observations carry their own dates; the market clock does not imply that prices are live.')


def main(root):
    ui.style();dev=time.time()<st.session_state.get('v3_expires',0);snapshot=os.getenv('ATLAS_RESEARCH_SNAPSHOT')=='1'
    with st.sidebar:
        ui.html('<div class="wordmark">ATLAS</div><div class="brand-caption">ENERGY & MARKET RESEARCH</div><div class="sidebar-rule"></div><div class="sidebar-label">RESEARCH WORKSPACE</div>')
        st.toggle('Dark appearance',value=True,key='dark_appearance')
        choices=['Home','Overview','Fundamentals','News & context','Market data']+(['Developer tools'] if dev else [])
        if 'workspace' not in st.session_state:st.session_state['workspace']='Home'
        elif st.session_state['workspace'] not in choices:st.session_state['workspace']='Overview'
        page=st.radio('Workspace',choices,key='workspace',label_visibility='collapsed')
        ui.html('<div class="sidebar-rule"></div><div class="sidebar-label">COVERAGE</div><div class="sidebar-note">WTI crude oil<br>Daily observations<br>Three-session market horizon</div><div class="sidebar-rule"></div>')
        if dev:
            st.caption('Developer access · active session')
            if st.button('Sign out',width='stretch'):st.session_state.v3_expires=0;st.rerun()
        elif st.button('Developer sign-in',width='stretch'):login()
        ui.html('<p class="sidebar-note" style="margin-top:20px">An independent research prototype.<br>Evidence first. Uncertainty visible.</p>')
    f=load(root,'data/v3/fundamentals.json',{});n=load(root,'data/v3/news.json',{});m=load(root,'data/v3/forecast.json',{});evaluation=load(root,'artifacts/v3/research_summary.json',{})
    now=pd.Timestamp.now(tz='UTC')
    if f.get('next_release_at') and now>=pd.Timestamp(f['next_release_at']):f=dict(f,historical_only=True)
    if page=='Home':
        landing(root,m,snapshot)
        if st.session_state.get('atlas_intro'):introduction.show()
        return
    ui.html('<div class="eyebrow">WTI CRUDE OIL &nbsp; / &nbsp; '+ui.text(page.upper())+'</div>');st.title(TITLES[page][0]);ui.html('<p class="page-deck">'+ui.text(TITLES[page][1])+'</p>')
    ui.html('<div class="status-strip">'+ui.badge('Saved research snapshot' if snapshot else 'Research prototype','amber')+'<span><strong>Market horizon</strong> &nbsp;3 trading sessions</span><span><strong>EIA observation</strong> &nbsp;'+ui.text(ui.date(f.get('observed_week')))+'</span><span><strong>Mode</strong> &nbsp;'+('Developer' if dev else 'Reader')+'</span></div>')
    if snapshot:st.caption('Saved observations · no live refresh in this preview. Dates on each panel show the evidence available.')
    if page=='Overview':overview(root,f,n,m,snapshot)
    elif page=='Fundamentals':fundamentals(root,f,dev,snapshot)
    elif page=='News & context':news(root,n,dev)
    elif page=='Market data':market(root,m,evaluation,dev,snapshot)
    else:developer(root,f,n)
    if st.session_state.get('atlas_intro'):introduction.show()
    ui.html('<div class="footer"><span>ATLAS &nbsp; / &nbsp; Energy intelligence</span><span>Research estimates · not trading recommendations</span></div>')
