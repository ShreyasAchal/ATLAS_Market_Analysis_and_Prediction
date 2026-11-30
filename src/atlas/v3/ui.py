"""Presentation helpers: escaped text, accessible labels and consistent chart styling."""
from pathlib import Path
from html import escape
from urllib.parse import urlparse
import math,re
import pandas as pd
import streamlit as st
ASSETS=Path(__file__).parent/'assets'

def dark():return st.session_state.get('dark_appearance',True)

def toggle_theme():st.session_state['dark_appearance']=not dark()

def choices(label,options,key,format_func=str,disabled=False,label_visibility='visible'):
    if st.session_state.get(key) not in options:st.session_state[key]=options[0]
    with st.container(key='choices_'+key):
        return st.radio(label,options,key=key,horizontal=True,format_func=format_func,disabled=disabled,label_visibility=label_visibility)

def style():
    st.markdown('<style>'+(ASSETS/'fonts.css').read_text()+'\n'+(ASSETS/'dashboard.css').read_text()+'\n'+(ASSETS/'trading.css').read_text()+'\n'+(ASSETS/'workspace.css').read_text()+('\n'+(ASSETS/'dark.css').read_text() if dark() else '')+'\n'+(ASSETS/'surfaces.css').read_text()+'</style>',unsafe_allow_html=True)

def table(frame):
    # Small reader reference tables use HTML cells so both appearance modes can
    # style headers and body. Developer evaluation retains its interactive grid.
    st.table(frame,hide_index=True)

def html(s):st.markdown(s,unsafe_allow_html=True)
def text(s):return escape(str(s))
def date(s):
    if not s:return 'Not available'
    try:return pd.Timestamp(s).strftime('%d %b %Y')
    except (ValueError,TypeError):return 'Date not recorded'
def number(v,digits=2):
    try:return f'{float(v):,.{digits}f}' if math.isfinite(float(v)) else '—'
    except (ValueError,TypeError):return '—'
def badge(label,tone='gray'):
    tone=tone if tone in ['gray','amber','red','green'] else 'gray'
    return f'<span class="pill {tone}">{text(label)}</span>'
def section(n,title):html(f'<div class="section-heading"><span class="section-index">{text(n)}</span><span class="section-title">{text(title)}</span></div>')
def panel(label,value,note='',tag=None,tone='gray'):
    html(f'<div class="stat-label">{text(label)}</div><div class="stat-value">{text(value)}</div>'+ (badge(tag,tone) if tag else '')+f'<p class="stat-note">{text(note)}</p>')
def chart(fig,height=330,interactive=False,**selection):
    ink="#d9dfdc" if dark() else "#344e43"; grid="#333b3e" if dark() else "#e3e7de"
    if dark():
        for trace in fig.data:
            if hasattr(trace,"line") and getattr(trace.line,"color",None)=="#20584c":trace.line.color="#9ed3b8"
            if hasattr(trace,"fillcolor") and trace.fillcolor:trace.fillcolor="rgba(137,185,155,.15)"
    fig.update_layout(template='plotly_dark' if dark() else 'plotly_white',height=height,margin=dict(l=8,r=12,t=20,b=20),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(family='Atlas Sans, sans-serif',color=ink,size=12),colorway=['#20584c','#b58b46','#698a7b','#ad6c58'],hovermode='x unified',hoverlabel=dict(bgcolor='#1c2326' if dark() else '#fffef9',font_size=12),legend=dict(orientation='h',y=-.16,x=0,font=dict(size=11,color=ink)),modebar=dict(bgcolor='rgba(0,0,0,0)'))
    fig.update_layout(xaxis_rangeselector=dict(bgcolor='#242d31' if dark() else '#edf1e9',activecolor='#665d43' if dark() else '#d5e1d0',font=dict(color=ink)))
    fig.update_xaxes(showgrid=False,zeroline=False,showline=False,tickfont=dict(color=ink),title_font=dict(color=ink))
    fig.update_yaxes(gridcolor=grid,zeroline=False,automargin=True,tickfont=dict(color=ink),title_font=dict(color=ink))
    return st.plotly_chart(fig,width='stretch',**selection,config={'displaylogo':False,'scrollZoom':interactive,'modeBarButtonsToRemove':['select2d','lasso2d']})
def source(label,url,key=None):
    if isinstance(url,str) and urlparse(url).scheme in ('https','http'):st.link_button(label,url,width='stretch')
    else:st.caption('Original source link unavailable.')
def source_record(value):
    if isinstance(value,dict):return str(value.get('title','Original source')),str(value.get('url',''))
    value=str(value);m=re.search(r'https?://[^\s;]+',value)
    if not m:return value or 'Original source',''
    return value[:m.start()].strip(' .:') or 'Original source',m.group(0)
def prose(s):return re.sub(r'\s*\[\d+(?:,\s*\d+)*\]','',str(s))
