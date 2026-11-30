"""Reader introduction and workflow dialogs."""
import streamlit as st
from . import ui

AGENTS={
 'Market data':{'role':'The primary directional estimate','source':'FinzData individual CL futures contracts; exchange session and expiry registers.','inputs':'Price movement, momentum, volatility, volume and contract spreads.','process':'Final-bar checks, contract selection, same-contract features and the frozen gradient-boosting model.','output':'Experimental bearish, neutral or bullish probabilities over three trading sessions.','nodes':['FinzData contract bars','Session, finality and expiry checks','Volume-roll contract selection','Same-contract price and spread features','Frozen gradient-boosting model','Three-session outlook + dated probabilities']},
 'Fundamentals':{'role':'The physical-market assessment','source':'Official EIA weekly petroleum series and report links.','inputs':'Crude and product stocks, Cushing, refinery activity, trade flows and implied demand.','process':'Verified calculations compare recent changes with five-year seasonal levels and movements. Python reads the indicators collectively; AI explains the evidence.','output':'Bullish, bearish, mixed, insignificant or insufficient evidence, with an independent contextual check.','nodes':['EIA weekly report and history','Verify series, units and publication window','Previous week + monthly + seasonal comparisons','Deterministic mechanism rules','Weekly assessment and evidence strength','Separate source-grounded AI explanation']},
 'News & context':{'role':'The event and risk monitor','source':'EIA Today in Energy; OilPrice only when automated access is enabled. Curated annual and monthly records.','inputs':'Supply disruptions, geopolitical developments, policy, demand and other oil-market events.','process':'Date-filter and deduplicate articles, then use AI for supported summaries and per-article directional tags. Curated history remains protected.','output':'Article links and bullish/bearish/mixed/unclear tags; a supporting, opposing, mixed or unclear contextual check. No separate price probability.','nodes':['Approved feeds + curated historical context','Publication cutoff and duplicate checks','Current-week evidence passages','AI summaries + individual article tags','Event-level contextual reading','Independent check against market outlook']}}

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
        nodes=item['nodes'];fg='#e6e6df' if ui.dark() else '#182f2c';bg='#202724' if ui.dark() else '#edf1e9'
        dot='digraph { rankdir=TB; bgcolor="transparent"; node [shape=box style="rounded,filled" fontname="Arial" fontsize=14 color="#778776" fontcolor="'+fg+'" fillcolor="'+bg+'" margin="0.25,0.16"]; edge [color="#c7a975"];'
        import json
        for i,n in enumerate(nodes):dot+=f'n{i} [label={json.dumps(n)}];'
        for i in range(len(nodes)-1):dot+=f'n{i} -> n{i+1};'
        st.graphviz_chart(dot+'}',width='stretch')
        st.button('← Back to the three components',on_click=choose_workflow,args=('Introduction',))
    else:
        st.subheader('One commodity. Three complementary perspectives.')
        st.write('ATLAS brings market behaviour, petroleum fundamentals and news into one evidence-based research workspace. Its aim is to examine the main forces affecting WTI crude oil without pretending that one model can capture every influence.')
        st.write('Market data supplies the short-term estimate. EIA fundamentals examine the supply–demand picture. News adds event context and risks. Agreement or disagreement is shown when their time windows are comparable; the components are not averaged into a single confidence percentage.')
        for col,(name,item) in zip(st.columns(3),AGENTS.items()):
            with col:
                with st.container(border=True):
                    ui.html('<div class="agent-heading">'+robot()+'<strong>'+ui.text(name)+'</strong></div>')
                    st.caption(item['role'])
                    for title,key in [('Sources','source'),('What it considers','inputs'),('How it works','process'),('Output','output')]:
                        st.markdown('**'+title+'**');st.markdown('- '+item[key])
                    st.button('See workflow →',key='workflow_'+name,on_click=choose_workflow,args=(name,),width='stretch')
        st.caption('These are three specialised components, not three independently trained AI agents. Python performs the calculations; AI assists with interpretation where available. Research estimates are not trading advice.')
