"""Reader introduction and workflow dialogs."""
import streamlit as st
from . import ui

AGENTS={
 'Market data':{
  'role':'I study how the market is moving.',
  'source':'I read FinzData CL contract prices and volumes, using trading-session and expiry records to keep observations aligned.',
  'inputs':'I look at momentum, price ranges, volatility, trading activity and the relationship between nearby contracts.',
  'process':'I check that prices are final, select the appropriate contract, calculate its features and apply the chosen gradient-boosting model.',
  'output':'I estimate bearish, neutral and bullish probabilities over three trading sessions. I keep the forecast dates visible and wait when required data is missing.'},
 'Fundamentals':{
  'role':'I examine the physical oil market.',
  'source':'I read the official EIA weekly petroleum report and historical indicator series.',
  'inputs':'I connect crude and product inventories with refinery activity, production, imports, exports and implied demand.',
  'process':'I compare weekly changes with recent months and five-year seasonal patterns. Python evaluates the relationships; AI helps explain the verified findings.',
  'output':'I describe conditions as bullish, bearish, mixed, insignificant or insufficiently supported. I provide a contextual check, not another price probability.'},
 'News & context':{
  'role':'I follow the events behind the headlines.',
  'source':'I read enabled, approved feeds and use the curated monthly and annual context. EIA is active; OilPrice depends on automated-access permission.',
  'inputs':'I track supply disruptions, geopolitical developments, policy changes and shifts in demand.',
  'process':'I filter articles by date, remove duplicates and use source-grounded AI summaries where available. I keep the curated historical record separate from weekly updates.',
  'output':'I show article links, directional tags and a contextual reading that may support, oppose or leave the market outlook unclear. I do not change its probabilities.'}}

WORKFLOWS={
 'Market data': {
  'nodes':{'source':'FinzData individual-contract OHLCV','calendar':'Session and expiry registers','quality':'Finality, duplicate, OHLC and gap checks','roll':'End-of-day volume crossover\n5-session expiry safeguard','core':'Seven core features\nMovement / RSI / volatility / range / volume','curve':'Four curve features\nSpread / curvature / spread change / next volume','train':'Offline research: purged chronological splits\n5-year window; frozen 3-session ATR target','model':'Cached HistGradientBoosting model\n150 iterations, 7 leaves, L2 = 10','cal':'Held-out temperature calibration\nNo validated confidence cutoff','gate':'Current features complete?\nTarget before expiry? Final-bar gate passed?','wait':'Retain dated record / wait for updated data','out':'Dated 3-class probabilities\nSeparate logistic and momentum comparisons','audit':'Immutable forecast record → later outcome scoring'},
  'edges':[('source','quality',''),('calendar','quality',''),('quality','roll','eligible'),('quality','wait','invalid / missing'),('roll','core','same contract'),('roll','curve','same-date contracts'),('core','model',''),('curve','model',''),('train','model','offline fit'),('model','cal',''),('cal','gate',''),('gate','out','yes'),('gate','wait','no'),('out','audit','')],
  'ranks':[['source','calendar'],['core','curve','train'],['out','wait']]},
 'Fundamentals':{
  'nodes':{'source':'EIA historical XLS series + weekly report','checks':'Verify series IDs, dates and native units\nReindex missing weeks; preserve gaps','stock':'Stocks / rates: level and 4-week change','flow':'Flows: 4-week mean and change','base':'Five completed years; seasonal ±14-day pool\nMedian / P10–P90; coverage gates','recent':'Previous report + monthly means\nCompleted / partial month flags','rules':'Collective mechanism predicates\nCrude buffer ↔ refinery / products / trade','sensitivity':'Sensitivity: wider seasonal window / 10 years\nAccounting and publication-window checks','label':'Python label + evidence strength\nBullish / bearish / mixed / insignificant / insufficient','ai':'Groq explanation from verified evidence\nSchema, citation and numerical-claim checks','withheld':'Withhold unsupported claims\nRetain valid commentary with warnings','output':'Weekly report card + monthly history + baselines\nWindow-aware contextual check; no probability vote'},
  'edges':[('source','checks',''),('checks','stock',''),('checks','flow',''),('stock','base',''),('flow','base',''),('checks','recent',''),('base','rules',''),('recent','rules','context'),('rules','sensitivity',''),('sensitivity','label',''),('label','ai','explain only'),('ai','withheld','failed checks'),('label','output','calculated result'),('ai','output','accepted text'),('withheld','output','limitations')],
  'ranks':[['stock','flow'],['base','recent'],['label','ai']]},
 'News & context':{
  'nodes':{'source':'Approved RSS / permitted article excerpts','history':'Curated annual + monthly context\nRead-only to the weekly AI process','cutoff':'Source allowlist + publication timestamps\nCurrent-week and information-cutoff filter','dedup':'Canonical URL + exact-title deduplication\nRetain event IDs and source provenance','evidence':'Bounded article text / excerpt / headline\nRecord available content level','ai':'Groq structured summary + mechanism + tag','validate':'Schema / citation / supporting-quote checks','fail':'Unsupported / missing evidence\nShow unavailable; retain source link','cards':'Article cards: summary, date, link\nBullish / bearish / mixed / unclear tags','check':'Check coverage and horizon compatibility\nSupporting / opposing / mixed / unclear','store':'Dated weekly record + source health\nNo independent price probability'},
  'edges':[('source','cutoff',''),('cutoff','dedup',''),('dedup','evidence',''),('evidence','ai',''),('ai','validate',''),('validate','cards','supported'),('validate','fail','not supported'),('history','ai','read-only watchlist context'),('cards','check','weekly context'),('fail','check','coverage limited'),('check','store','')],
  'ranks':[['source','history'],['cards','fail']]}}

def workflow_dot(name):
    import json
    spec=WORKFLOWS[name];fg='#e6e6df' if ui.dark() else '#182f2c';bg='#202724' if ui.dark() else '#edf1e9'
    dot='digraph { rankdir=TB; bgcolor="transparent"; nodesep=.25; ranksep=.35; graph [pad=.1]; node [shape=box style="rounded,filled" fontname="Arial" fontsize=11 color="#8f9e93" fontcolor="'+fg+'" fillcolor="'+bg+'" margin="0.16,0.10"]; edge [color="#b6a378" fontcolor="'+fg+'" fontname="Arial" fontsize=9];'
    for key,label in spec['nodes'].items():dot+=key+' [label='+json.dumps(label)+'];'
    for nodes in spec['ranks']:dot+='{rank=same; '+'; '.join(nodes)+';}'
    for src,dst,label in spec['edges']:dot+=src+' -> '+dst+' [label='+json.dumps(label)+'];'
    return dot+'}'

def open_intro():st.session_state['atlas_intro']='Introduction'
def close_intro():st.session_state['atlas_intro']=None
def choose_workflow(name):st.session_state['atlas_intro']=name

def robot():
    return '<svg class="agent-icon" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 8V3m-3 0h6M10 20H5v12h5m28-12h5v12h-5M15 39v5m18-5v5" fill="none" stroke="currentColor" stroke-width="2"/><rect x="10" y="10" width="28" height="29" rx="8" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="18" cy="23" r="2" fill="currentColor"/><circle cx="30" cy="23" r="2" fill="currentColor"/><path d="M19 31h10" stroke="currentColor" stroke-width="2"/></svg>'

@st.dialog('Inside ATLAS',width='large',on_dismiss=close_intro)
def show():
    view=st.session_state.get('atlas_intro','Introduction')
    if view in AGENTS:
        item=AGENTS[view];st.subheader(view+' · source to assessment')
        st.caption('The workflow for this component. The three-session market model remains separate from contextual assessments.')
        enlarged=st.checkbox('Larger technical diagram',value=False,key='workflow_large')
        st.graphviz_chart(workflow_dot(view),width='stretch',height=760 if enlarged else 480,alt=view+' technical workflow')
        if view=='Market data':
            st.markdown('**Core inputs:** ATR-scaled 1/5/20-session movement, RSI-14, volatility ratio, range position and relative volume. **Curve inputs:** spread/ATR, curvature/ATR, five-session spread change and next-contract log volume.')
            st.latex(r'z_t = (C_{t+3}-C_t)/ATR_{20,t}, \qquad y_t = \begin{cases} \mathrm{bearish} & z_t < -k \\ \mathrm{neutral} & |z_t| \le k \\ \mathrm{bullish} & z_t > k \end{cases}')
            st.caption('C is the close of the same contract. The movement threshold k is frozen in the approved policy; chart display settings do not change it.')
        elif view=='Fundamentals':
            st.caption('A seasonal pool needs at least 20 observations across four or more historical years. Flows use four-week means; stock/rate series retain their appropriate level transformation. Accounting gaps and unverified publication windows limit the assessment.')
        else:
            st.caption('Publication dates control eligibility, not retrieval dates. The weekly worker cannot rewrite curated annual or monthly context. Missing or rejected evidence remains visible as a coverage limitation.')
        st.caption('Offline research and runtime checks are shown separately. A successful pipeline run does not establish forecast accuracy.')
        st.button('← Back to the three components',on_click=choose_workflow,args=('Introduction',))
    else:
        st.subheader('One commodity. Three complementary perspectives.')
        st.write('ATLAS brings market behaviour, petroleum fundamentals and news into one evidence-based research workspace. Its aim is to examine the main forces affecting WTI crude oil without pretending that one model can capture every influence.')
        st.write('Market data supplies the short-term estimate. EIA fundamentals examine the supply–demand picture. News adds event context and risks. Agreement or disagreement is shown when their time windows are comparable; the components are not averaged into a single confidence percentage.')
        for col,(name,item) in zip(st.columns(3),AGENTS.items()):
            with col:
                with st.container(key='panel_agent_'+name):
                    ui.html('<div class="agent-heading">'+robot()+'<strong>'+ui.text(name)+'</strong></div>')
                    st.caption(item['role'])
                    for title,key in [('My sources','source'),('What I look for','inputs'),('How I work','process'),('What I give you','output')]:
                        st.markdown('**'+title+'**');st.markdown('- '+item[key])
                    st.button('See workflow →',key='workflow_'+name,on_click=choose_workflow,args=(name,),width='stretch')
        st.caption('These are three specialised components, not three independently trained AI agents. Python performs the calculations; AI assists with interpretation where available. Research estimates are not trading advice.')
