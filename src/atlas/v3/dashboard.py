"""ATLAS research interface. User briefing and protected developer diagnostics."""
import os,time
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from atlas.storage import read_json
from atlas.settings import verify_password
from .pipeline import doctor
from . import ui, market_view, introduction, cloud, cloud_ui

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

def snapshot_mode(root):
    return not (root/'.cloud_ready').exists() and (os.getenv('ATLAS_RESEARCH_SNAPSHOT')=='1' or cloud.enabled())

def load(root,name,default=None):
    p=root/name
    if snapshot_mode(root) and name.startswith(('data/','artifacts/')):p=root/'demo/v3'/name
    if name=='artifacts/v3/research_summary.json' and not p.exists():p=root/'demo/v3'/name
    return read_json(p) if p.exists() else default

def goto(page):st.session_state['workspace']=page

def expired(m):
    return bool(m.get('target_close_at')) and pd.Timestamp.now(tz='UTC')>=pd.Timestamp(m['target_close_at'])

@st.dialog('Explanation & evidence',width='large')
def detail(title,payload):
    st.subheader(title)
    if isinstance(payload,str):st.markdown(payload)
    elif isinstance(payload,list):ui.table(pd.DataFrame(payload))
    else:st.json(payload) # Structured diagnostics are invoked only by developer controls.

@st.dialog('Model outlook',width='large')
def forecast_detail(m):
    st.subheader('Three trading sessions ahead')
    st.write('The model estimates whether the same futures contract closes above, within or below a volatility-based movement boundary. These are experimental estimates, not verified confidence levels.')
    if not m:st.info('A current outlook will appear when all required final price inputs are available.');return
    if expired(m):st.warning('This saved outlook has expired. It is historical, not current.')
    if m.get('uses_preliminary'):st.warning('Uses provider-preliminary inputs. Prices or volumes may be revised.')
    if m.get('reconstructed'):st.caption('Reconstructed historical estimate, not a forecast recorded live at the time.')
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
    if cloud.enabled():cloud_ui.login_form();return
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
        with st.container(key='panel_dashboard_1'):market_chart(root,m,snapshot)
    with brief:
        with st.container(key='panel_dashboard_2'):
            ui.panel('Three-session market outlook',outlook_label(m),'Reference '+ui.date(m.get('reference_date'))+' → '+ui.date(m.get('target_date')) if m else 'A dated outlook appears once the required final prices are available.','Experimental' if m else 'Update pending','amber')
            if expired(m):st.warning('This saved outlook has expired. It is historical, not current.')
            if st.button('Understand the outlook',width='stretch'):forecast_detail(m)
        with st.container(key='panel_dashboard_3'):
            st.markdown('**How to read this workspace**')
            st.caption('Market data provides the estimate. EIA fundamentals and news help you examine whether the surrounding evidence agrees. Their different time windows remain separate.')
            st.button('How the components connect',width='stretch',on_click=introduction.open_intro)
    ui.section('02','Independent context')
    a,b=st.columns(2,gap='medium')
    with a:
        with st.container(key='panel_dashboard_4'):
            ui.html('<div class="card-head"><span class="stat-label">PETROLEUM FUNDAMENTALS</span><span class="card-number">EIA / WEEKLY</span></div>')
            ui.panel('Physical-market assessment',assessment_label(f),f.get('summary','The latest EIA assessment has not been loaded.'),'Historical' if f.get('historical_only') else ('Available' if f else 'Pending'),'amber' if f.get('historical_only') else 'gray')
            st.caption('Observation week ending '+ui.date(f.get('observed_week'))+' · Evidence: '+str(f.get('strength','unavailable')))
            st.button('Explore fundamentals →',on_click=goto,args=('Fundamentals',),width='stretch')
    with b:
        with st.container(key='panel_dashboard_5'):
            ui.html('<div class="card-head"><span class="stat-label">NEWS & MARKET CONTEXT</span><span class="card-number">EVENTS / WEEKLY</span></div>')
            ui.panel('Contextual check',str(n.get('direction','Awaiting coverage')).replace('_',' ').title(),n.get('summary','Current-week news has not been assessed.'),'Incomplete coverage' if n.get('coverage')!='complete' else 'Source-backed','amber' if n.get('coverage')!='complete' else 'gray')
            st.caption(str(len(n.get('articles',[])))+' articles in the saved weekly collection')
            st.button('Open news & context →',on_click=goto,args=('News & context',),width='stretch')
    if m:
        from .news import context_check
        check=lambda direction,start,end,available:context_check(m['direction'],direction,m['reference_close_at'],m['target_close_at'],start,end,available)
        st.caption('Fundamentals: '+check(f.get('label','unavailable'),f.get('release_at'),f.get('next_release_at'),bool(f) and not f.get('historical_only',True))+' · News: '+check(n.get('direction','unavailable'),n.get('week_start'),n.get('week_end'),n.get('coverage')=='complete'))

@st.dialog('Tentative forecast',width='large')
def tentative_detail(f):
    from .tentative import groups
    st.subheader('What this week’s changes may imply')
    st.caption('Observation week ending '+ui.date(f.get('observed_week'))+' · Conditional price pressure, not a calibrated forecast.')
    st.info('These readings describe the direction of weekly changes, even when they are ordinary seasonal movements. They do not change the main assessment, market probabilities or confirmation checks.')
    if f.get('historical_only'):st.warning('This report is historical context; these indications are not a current-week forecast.')
    for row in groups(f.get('comparisons',{})):
        tone={'Bullish':'green','Bearish':'red','Mixed':'amber'}.get(row['indication'],'gray')
        with st.container(border=True):
            ui.html('<strong>'+ui.text(row['group'])+'</strong> &nbsp; '+ui.badge(row['indication'],tone))
            st.write(row['observed']);st.write(row['explanation'])
            st.caption('Seasonal levels: '+row['seasonal'])
            for i,url in enumerate(dict.fromkeys(row['sources'])):ui.source('EIA evidence '+str(i+1)+' ↗',url)
    st.caption('Read the groups together: no vote count, overall percentage or causal attribution is calculated. Expectations, seasonality and already-priced-in information can reverse the market reaction.')

def indicator_reference(root,f,key,snapshot):
    from .fundamentals import INDICATORS,stats
    evidence=f.get('comparisons',{});item=evidence.get(key,{})
    st.subheader(item.get('name',INDICATORS[key][1]))
    st.write(NOTES.get(key,''))
    path=(root/'demo/v3' if snapshot else root)/'data/v3/eia_history.csv'
    left,right=st.columns([2.5,1],gap='large');year=None
    with left:
        with st.container(key='panel_seasonal'):
            if path.exists():
                d=pd.read_csv(path,index_col=0,parse_dates=True)
                if key in d and not d[key].dropna().empty:
                    year=int(d[key].dropna().index.max().year)
                    series=d[key].rolling(4).mean() if INDICATORS[key][2]=='flow' else d[key]
                    current=series.loc[str(year)].dropna();base=[stats(series,t) for t in current.index]
                    st.markdown(f'**{year} · seasonal variation**');fig=go.Figure()
                    fig.add_trace(go.Scatter(x=current.index,y=[x['p10'] for x in base],line=dict(width=0),showlegend=False,hoverinfo='skip'))
                    fig.add_trace(go.Scatter(x=current.index,y=[x['p90'] for x in base],fill='tonexty',fillcolor='rgba(66,110,84,.13)',name='Historical central 80%',line=dict(width=0)))
                    fig.add_trace(go.Scatter(x=current.index,y=[x['median'] for x in base],name='Seasonal median',line=dict(dash='dot',color='#a67d37',width=1.5)))
                    fig.add_trace(go.Scatter(x=current.index,y=current,name=str(year),line=dict(color='#20584c',width=2.5)))
                    fig.update_yaxes(title=item.get('unit',''));ui.chart(fig,390)
                    st.caption('Previous five completed years · same seasonal date ±14 days. '+('Flow series use four-week means; the latest observation at right is the individual weekly value.' if INDICATORS[key][2]=='flow' else 'The band describes historical indicator levels, not a future price range.'))
                else:st.info('No history is available for this indicator.')
            else:st.info('Seasonal history has not been loaded.')
    with right:
        with st.container(key='panel_indicator_facts'):
            st.metric('Latest observation',ui.number(item.get('value')))
            st.metric('Weekly change',ui.number(item.get('weekly_change')))
            st.caption(item.get('unit','')+(' · weekly changes are percentage points' if key=='utilisation' else ''))
            st.markdown('**Usual seasonal level**');base=item.get('seasonal_level',{})
            if base.get('available'):
                st.write('Historical middle value: **'+ui.number(base.get('median'))+'**.')
                st.write('Central historical range: **'+ui.number(base.get('p10'))+'–'+ui.number(base.get('p90'))+'** '+item.get('unit','')+'.')
                st.caption('Baseline years: '+', '.join(map(str,base.get('years',[]))))
            else:st.caption('A sufficiently supported seasonal baseline is not available.')
            if item.get('url'):ui.source('Official EIA series ↗',item['url'])
    ui.section('02','Month-by-month variation')
    rows=load(root,'data/v3/fundamentals_monthly.json',[])
    selected=[r for r in rows if r['indicator']==key and (year is None or r['month'].startswith(str(year)))]
    clean=[{'Month':pd.Timestamp(r['month']).strftime('%B %Y'),'Average':r['mean'],'Month-end observation':r['last'],'Change from prior month':r['change_from_prior_last'],'Coverage':'Complete' if r['complete_observations'] else 'Partial'} for r in selected]
    if clean:ui.table(pd.DataFrame(clean))
    else:st.info('Monthly observations are not available for this indicator.')
    st.caption('Weekly observations grouped by week-ending month. Incomplete months remain labelled partial.')


def fundamentals(root,f,dev,snapshot,view='Weekly report'):
    evidence=f.get('comparisons',{})
    if view=='Weekly report':
        if not f:st.info('No EIA assessment is available yet.');return
        a,b=st.columns([2,1])
        with a:
            ui.section('01','Weekly assessment');ui.panel('Combined reading',assessment_label(f),f.get('summary',''),'Historical assessment' if f.get('historical_only') else 'Weekly assessment','amber' if f.get('historical_only') else 'gray')
            st.caption('Week ending '+ui.date(f.get('observed_week'))+' · Published '+ui.date(f.get('release_at')))
            if f.get('next_release_at'):st.caption('Assessment window ends '+ui.date(f['next_release_at']))
            else:st.caption('Publication window is unverified. This is historical context, not a current weekly confirmation.')
            limits,tentative=st.columns(2)
            with limits:
                if st.button('Assessment limitations'):detail('What this assessment cannot establish','\n\n'.join(f.get('warnings') or ['The assessment is conditional and is not a price probability.']))
            with tentative:
                if st.button('Tentative forecast'):tentative_detail(f)
        with b:
            with st.container(key='panel_report'):
                st.markdown('**Report & interpretation**');ui.source('Read the EIA weekly report ↗',f.get('source_url'))
                if st.button('Read AI commentary',width='stretch'):ai_detail(f,dev)
                st.caption('Evidence strength: '+f.get('strength','unavailable')+'. AI commentary is separate from the calculated assessment.')
                if f.get('ai',{}).get('warnings'):st.caption('Some AI claims were withheld. Read the commentary limitations before using it.')
                if f.get('ai',{}).get('disagrees_with_python'):st.caption('Alternative AI interpretation is available. The Python assessment is unchanged.')
            with st.container(key='panel_wider'):
                st.markdown('**The wider petroleum picture**');st.caption('Compare all available indicators in one table.')
                if st.button('Open petroleum indicator table',width='stretch'):
                    rows=[{'Indicator':x['name'],'Latest':x['value'],'Weekly change':x['weekly_change'],'Unit':x['unit'],'Seasonal level':x['level_position'].replace('_',' ').title()} for x in evidence.values()]
                    detail('The wider petroleum picture',rows)
        ui.section('02','Key observations')
        keys=[x for x in ['crude','cushing','runs','utilisation'] if x in evidence]
        for col,key in zip(st.columns(max(1,len(keys))),keys):
            x=evidence[key]
            with col:
                with st.container(key='panel_key_'+key):
                    ui.panel(x['name'],ui.number(x['value']),x['unit']);st.caption('Weekly change '+ui.number(x['weekly_change']))
                    if st.button('Details & usual range',key='indicator_'+key,width='stretch'):indicator_detail(key,x)
        if dev and st.button('? Raw evidence and AI checks'):detail('Verified evidence and extraction diagnostics',f)
    else:
        from .fundamentals import INDICATORS
        keys=list(evidence) or list(INDICATORS)
        key=ui.choices('Choose an indicator',keys,'fundamental_indicator',format_func=lambda k:INDICATORS[k][1])
        indicator_reference(root,f,key,snapshot)
        if st.button('How seasonal comparisons work'):detail('The seasonal reference','We compare observations with the previous five completed years around the same seasonal date. Both the usual level and the usual four-week change are checked. The central 80% historical range describes past conditions; it is not a price prediction. Flow indicators use four-week averages. Seasonal movement alone does not imply an unusual supply or demand shock.')
        if dev and st.button('? Full calculation specification'):detail('Implementation reference',(root/'docs/v3/ATLAS_Fundamentals_Compact_Reference.md').read_text())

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

def news(root,n,dev,view='This week'):
    context=load(root,'docs/v3/news/context_2026.json',{})
    if view=='This week':
        ui.section('01','Weekly reading list');ui.panel('Contextual check',str(n.get('direction','unavailable')).replace('_',' ').title(),n.get('summary','Current-week context has not been assessed.'),'Coverage incomplete' if n.get('coverage')!='complete' else 'Assessed','amber' if n.get('coverage')!='complete' else 'gray')
        st.caption(ui.date(n.get('week_start'))+' → '+ui.date(n.get('week_end'))+' · Dates belong to the saved collection.')
        for i,a in enumerate(n.get('articles',[])):
            with st.container(key='panel_dashboard_6'+str(i)):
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
        watchlist=context.get('watchlist',[])
        for offset in range(0,len(watchlist),4):
            with st.container(key='watchlist_row_'+str(offset)):
                for col,(i,x) in zip(st.columns(min(4,len(watchlist)-offset),gap='medium'),enumerate(watchlist[offset:offset+4],start=offset)):
                    with col:
                        with st.container(key='panel_watch_'+str(i)):
                            ui.html('<div class="source-label">WATCH '+str(i+1).zfill(2)+'</div>')
                            st.subheader(x['event']);st.write(ui.prose(x['implication']))
                            st.markdown('**What to watch next**');st.write(ui.prose(x['review_trigger']))
        if not watchlist:st.info('The monthly watchlist has not been loaded.')
    else:
        chart_col,context_col=st.columns([1.9,1],gap='large')
        with chart_col:
            ui.section('01','The year in perspective')
            with st.container(key='panel_annual_chart'):
                spot_chart(root,420)
                if st.button('View monthly price table'):
                    prices=pd.read_csv(root/'docs/v3/news/monthly_wti_2026.csv')
                    columns={'month':'Month','mean_usd_bbl':'Average ($/bbl)','low_daily_spot_usd_bbl':'Lowest daily price ($/bbl)','high_daily_spot_usd_bbl':'Highest daily price ($/bbl)','mean_change_pct':'Average change from prior month (%)','observations':'Daily observations','last_observation':'Last observation','status':'Record status'}
                    prices=prices[[c for c in columns if c in prices]].rename(columns=columns)
                    if 'Record status' in prices:prices['Record status']=prices['Record status'].str.replace('_',' ').str.capitalize()
                    detail('Historical WTI spot prices',prices.to_dict('records'))
        with context_col:
            ui.section('02','Month-by-month context');months=context.get('months',[])
            if not months:st.info('The annual context record has not been loaded.');return
            with st.container(key='panel_annual_context'):
                month=ui.choices('Month',[x['month'] for x in months],'news_month',format_func=lambda m:pd.Timestamp(m).strftime('%b'))
                x=next(x for x in months if x['month']==month)
                st.subheader(x['title']);st.caption('Retrospective research · '+('Draft awaiting review' if 'pending' in x.get('status','') else x.get('status','').replace('_',' ')))
                st.write(ui.prose(x['narrative']))
                if st.button('Read supporting sources'):context_sources(context.get('sources',{}),x.get('source_ids',[]))

def market(root,m,evaluation,dev,snapshot):
    ui.section('01','Market history')
    chart_col,brief=st.columns([2.25,1],gap='large')
    with chart_col:
        with st.container(key='panel_market_chart'):
            from .monthly_market import chart as monthly_chart
            monthly_chart(root,m)
    with brief:
        with st.container(key='panel_dashboard_9'):
            ui.panel('Three-session outlook',outlook_label(m),'Based on available daily prices for the selected CL contract; preliminary bars are permitted.','Experimental','amber')
            if m:st.caption('Reference '+ui.date(m.get('reference_date'))+' · Target '+ui.date(m.get('target_date')))
            if expired(m):st.warning('This saved outlook has expired. It is historical, not current.')
            if m.get('uses_preliminary'):st.caption('Includes preliminary inputs · subject to revision.')
            if m.get('reconstructed'):st.caption('Reconstructed historical estimate.')
            if st.button('View forecast details',width='stretch'):forecast_detail(m)
        with st.container(key='panel_dashboard_10'):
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
    if cloud.enabled():cloud_ui.controls(st.session_state.cloud_repo)
    ui.section('01','Runtime readiness');st.caption('Presence of a credential or file does not prove a successful connection.')
    if st.button('? What these checks show'):detail('Runtime readiness','These checks report configuration presence and required files. They do not expose secret values. Source health describes retrieval success; AI status describes whether an interpretation passed its checks. These are engineering diagnostics, not forecast accuracy.')
    st.json(doctor(root));ui.section('02','Sources and interpretation')
    st.json({'news_source_health':n.get('health',[]),'news_ai':n.get('ai',{}),'fundamentals':{k:f.get(k) for k in ['rule_version','sensitivity','failures','ai_status']}})
    if st.button('? Inspect fundamentals evidence'):detail('Fundamentals diagnostics',f)
    st.caption('Opening a page never trains a model. Online operations use the frozen research artifact; retraining remains a separate reviewed task.' if cloud.enabled() else 'Refresh, training and outcome scoring are explicit terminal operations. Opening a page never trains a model.')

def landing(root,m,snapshot):
    ui.html('<section class="atlas-hero"><div class="hero-kicker">ENERGY INTELLIGENCE / INDEPENDENT RESEARCH</div><div class="atlas-hero-title">ATLAS</div><p class="atlas-hero-subtitle">Understand crude oil through price, fundamentals and the events shaping its future.</p></section>')
    _,centre,_=st.columns([1.3,1,1.3])
    with centre:
        st.button('Start analysing →',key='start_analysis',type='primary',width='stretch',on_click=goto,args=('Overview',))
        st.button('How ATLAS works',key='about_atlas',width='stretch',on_click=introduction.open_intro)
    ui.html('<div class="landing-divider"></div>')
    left,right=st.columns([3.2,1],gap='large')
    with left:
        with st.container(key='panel_landing_chart'):market_chart(root,m,snapshot)
    with right:
        with st.container(key='panel_landing_prices'):market_view.pulse(root)
    st.caption('Explore the chart, then enter the research workspace. Stored prices carry their own observation dates and may be preliminary.')


def sign_out():
    if cloud.enabled():cloud_ui.sign_out()
    st.session_state.v3_expires=0
    if st.session_state.get('workspace')=='Developer tools':goto('Overview')


def navigation(page,dev):
    with st.container(key='top_navigation'):
        columns=st.columns([.45,1,1.2,1.4,1.15,.35,.45,1.4],gap='small')
        with columns[0]:st.button('⌂',key='nav_Home',help='Return to landing page',on_click=goto,args=('Home',),width='stretch')
        for col,name in zip(columns[1:5],['Overview','Fundamentals','News & context','Market data']):
            with col:st.button(name,key='nav_'+name,type='primary' if page==name else 'secondary',on_click=goto,args=(name,),width='stretch')
        with columns[6]:st.button('☀' if ui.dark() else '☾',key='appearance',help='Switch light / dark appearance',on_click=ui.toggle_theme,width='stretch')
        with columns[7]:
            if dev:
                with st.popover('Developer mode',width='stretch'):
                    st.caption('Protected session · 30-minute limit')
                    st.button('Research operations',key='nav_Developer tools',on_click=goto,args=('Developer tools',),width='stretch')
                    st.button('Sign out',on_click=sign_out,width='stretch')
            elif st.button('Developer mode',key='developer_login',width='stretch'):login()


def main(root):
    st.session_state.cloud_repo=root
    root=cloud_ui.resolve_root(root)
    ui.style();dev=cloud_ui.active() if cloud.enabled() else time.time()<st.session_state.get('v3_expires',0);snapshot=snapshot_mode(root)
    if st.session_state.get('cloud_read_warning'):st.warning(st.session_state.cloud_read_warning)
    choices=['Home','Overview','Fundamentals','News & context','Market data']+(['Developer tools'] if dev else [])
    if 'workspace' not in st.session_state:st.session_state['workspace']='Home'
    elif st.session_state['workspace'] not in choices:st.session_state['workspace']='Overview'
    page=st.session_state['workspace']
    f=load(root,'data/v3/fundamentals.json',{});n=load(root,'data/v3/news.json',{});m=load(root,'data/v3/forecast.json',{});evaluation=load(root,'artifacts/v3/research_summary.json',{})
    now=pd.Timestamp.now(tz='UTC')
    if f.get('next_release_at') and now>=pd.Timestamp(f['next_release_at']):f=dict(f,historical_only=True)
    if page=='Home':
        landing(root,m,snapshot)
        if st.session_state.get('atlas_intro'):introduction.show()
        return
    navigation(page,dev)
    ui.html('<div class="eyebrow">WTI CRUDE OIL &nbsp; / &nbsp; '+ui.text(page.upper())+'</div>')
    head,views=st.columns([1.65,1.35],vertical_alignment='bottom')
    with head:st.title(TITLES[page][0])
    view=None
    with views:
        if page=='Fundamentals':view=ui.choices('View',['Weekly report','Reference & history'],'fundamental_view',label_visibility='collapsed')
        elif page=='News & context':view=ui.choices('View',['This week','Monthly watchlist','Annual history'],'news_view',label_visibility='collapsed')
    ui.html('<p class="page-deck">'+ui.text(TITLES[page][1])+'</p>')
    ui.html('<div class="status-strip">'+ui.badge('Saved research snapshot' if snapshot else 'Research prototype','amber')+'<span><strong>Market horizon</strong> &nbsp;3 trading sessions</span><span><strong>EIA observation</strong> &nbsp;'+ui.text(ui.date(f.get('observed_week')))+'</span><span><strong>Mode</strong> &nbsp;'+('Developer' if dev else 'Reader')+'</span></div>')
    if snapshot:st.caption('Saved observations · no live refresh in this preview. Dates on each panel show the evidence available.')
    if page=='Overview':overview(root,f,n,m,snapshot)
    elif page=='Fundamentals':fundamentals(root,f,dev,snapshot,view)
    elif page=='News & context':news(root,n,dev,view)
    elif page=='Market data':market(root,m,evaluation,dev,snapshot)
    else:developer(root,f,n)
    if st.session_state.get('atlas_intro'):introduction.show()
    ui.html('<div class="footer"><span>ATLAS &nbsp; / &nbsp; Energy intelligence</span><span>Research estimates · not trading recommendations</span></div>')
