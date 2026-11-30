"""Presentation helpers: escaped text, accessible labels and consistent chart styling."""
from pathlib import Path
from html import escape
from urllib.parse import urlparse
import math,re
import pandas as pd
import streamlit as st
ASSETS=Path(__file__).parent/'assets'

def style():
    st.markdown('<style>'+(ASSETS/'fonts.css').read_text()+'\n'+(ASSETS/'dashboard.css').read_text()+'</style>',unsafe_allow_html=True)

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
def chart(fig,height=330):
    fig.update_layout(template='plotly_white',height=height,margin=dict(l=8,r=12,t=20,b=20),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(family='Atlas Sans, sans-serif',color='#344e43',size=12),colorway=['#20584c','#b58b46','#698a7b','#ad6c58'],hovermode='x unified',hoverlabel=dict(bgcolor='#fffef9',font_size=12),legend=dict(orientation='h',y=-.16,x=0,font_size=11),modebar=dict(bgcolor='rgba(0,0,0,0)'))
    fig.update_xaxes(showgrid=False,zeroline=False,showline=False)
    fig.update_yaxes(gridcolor='#e3e7de',zeroline=False,automargin=True)
    st.plotly_chart(fig,width='stretch',config={'displaylogo':False,'scrollZoom':False,'modeBarButtonsToRemove':['select2d','lasso2d']})
def source(label,url,key=None):
    if isinstance(url,str) and urlparse(url).scheme in ('https','http'):st.link_button(label,url,width='stretch')
    else:st.caption('Original source link unavailable.')
def source_record(value):
    if isinstance(value,dict):return str(value.get('title','Original source')),str(value.get('url',''))
    value=str(value);m=re.search(r'https?://[^\s;]+',value)
    if not m:return value or 'Original source',''
    return value[:m.start()].strip(' .:') or 'Original source',m.group(0)
def prose(s):return re.sub(r'\s*\[\d+(?:,\s*\d+)*\]','',str(s))
