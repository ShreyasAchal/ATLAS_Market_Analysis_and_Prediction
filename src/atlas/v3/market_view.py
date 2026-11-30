"""Interactive display charts and dated market context; not model inputs."""
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from . import ui,display_data as data

def chart(root,key='market'):
    choices=[]
    local,_=data.local_roll(root)
    continuous,_=data.read(root,'cl_daily')
    hourly,_=data.read(root,'cl_hourly')
    if not local.empty:choices.append('ATLAS volume roll')
    if not continuous.empty:choices.append('FinzData continuous')
    if not choices and hourly.empty:return False
    a,b=st.columns([2,1])
    with a:
        basis=ui.choices('Price series',choices or ['Single-contract intraday'],key+'_series',disabled=st.session_state.get(key+'_interval')=='Hourly')
    with b:
        options=(['Daily','Weekly'] if choices else [])+(['Hourly'] if not hourly.empty else [])
        interval=ui.choices('Bar interval',options,key+'_interval')
    d,meta=data.series(root,'Hourly' if interval=='Hourly' else basis)
    if d.empty:st.info('No bars available for this selection.');return True
    if interval=='Hourly':st.caption('Hourly view uses a single contract, independently of the daily-series selector.')
    include=st.checkbox('Include preliminary / unverified bars',value=interval=='Hourly',key=key+'_'+interval+'_preliminary',help='Display only. These observations never enter the forecasting model.')
    if not include:d=d[d.status.eq('final')]
    if d.empty:st.info('No final bars are available. Enable the display-only option to inspect unverified bars.');return True
    now=pd.Timestamp.now(tz='America/New_York').tz_localize(None)
    a,b,c=st.columns([2.2,1.3,1])
    with a:window=ui.choices('Date window',['This year','Current month','All available','Custom dates'],key+'_window')
    with b:style=ui.choices('Chart style',['Candles','Close line'],key+'_style')
    with c:rolls=st.checkbox('Mark rollovers',value=True,key=key+'_rolls',disabled=interval=='Hourly')
    if window=='This year':start=pd.Timestamp(now.year,1,1);end=now
    elif window=='Current month':start=now.to_period('M').start_time;end=now
    elif window=='Custom dates':
        dates=st.date_input('Visible date range',value=(d.date.min().date(),d.date.max().date()),key=key+'_dates')
        if len(dates)!=2:st.info('Select a start and end date.');return True
        start,end=map(pd.Timestamp,dates)
    else:start,end=d.date.min(),d.date.max()
    d=d[(d.date>=start.normalize())&(d.date<end.normalize()+pd.Timedelta(days=1))].copy()
    if d.empty:st.info('No observations fall within that window. Choose All available or Custom dates.');return True
    switches=d[d.contract.ne(d.contract.shift())].iloc[1:] if 'contract' in d else pd.DataFrame()
    if interval=='Weekly':d=data.weekly(d)
    st.markdown('**'+meta.get('label',basis)+' · '+interval.lower()+'**')
    green='#94d6b6' if ui.dark() else '#20584c';red='#ed9d92' if ui.dark() else '#a45a49'
    fig=go.Figure()
    label=d.get('contract',pd.Series('CL',index=d.index)).astype(str)+' · '+d.status.astype(str)
    if style=='Candles':fig.add_trace(go.Candlestick(x=d.date,open=d.open,high=d.high,low=d.low,close=d.close,text=label,increasing_line_color=green,decreasing_line_color=red,name='OHLC'))
    else:fig.add_trace(go.Scatter(x=d.date,y=d.close,line=dict(color=green,width=2),customdata=label,hovertemplate='%{x}<br>$%{y:.2f}<br>%{customdata}<extra></extra>',name='Close',connectgaps=False))
    if rolls and not switches.empty:
        fig.add_trace(go.Scatter(x=switches.date,y=switches.close,mode='markers',marker=dict(symbol='diamond',size=9,color='#c7a975'),text=switches.contract,hovertemplate='Roll selection: %{text}<br>%{x}<extra></extra>',name='Contract switch'))
    fig.update_layout(dragmode='pan',uirevision=key+basis+interval+window,xaxis_rangeslider=dict(visible=True,thickness=.12),xaxis_rangeselector=dict(buttons=[dict(count=1,label='1m',step='month',stepmode='backward'),dict(count=3,label='3m',step='month',stepmode='backward'),dict(count=1,label='YTD',step='year',stepmode='todate'),dict(label='All',step='all')]))
    fig.update_yaxes(title='USD / barrel',tickprefix='$',fixedrange=False)
    ui.chart(fig,470,interactive=True)
    st.caption(f"{ui.date(d.date.min())} – {ui.date(d.date.max())} · {len(d):,} displayed bars · {meta.get('timezone','Exchange session date')}. Drag to pan; use the navigator, zoom controls or mouse wheel. Missing bars remain absent.")
    st.caption(meta.get('basis',''))
    if not d.status.eq('final').all():st.caption('Includes preliminary or unverified observations. Not certified real-time prices; not used for training.')
    if interval=='Weekly' and d.get('partial',pd.Series(False,index=d.index)).any():st.caption('The last weekly candle is partial, based only on available observations.')
    if interval!='Hourly' and hourly.empty:st.caption('Hourly viewing becomes available after the private display-data refresh. Daily data is never interpolated into hourly bars.')
    return True

def price_change(current,previous):
    if previous is None:return 'gray','—','No prior close'
    change=float(current)-float(previous)
    tone,arrow=('green','↑') if change>0 else (('red','↓') if change<0 else ('gray','↔'))
    pct=f' ({100*change/abs(previous):+.2f}%)' if previous!=0 else ''
    return tone,arrow,f'{change:+.3f}'+pct


def pulse(root):
    now=pd.Timestamp.now(tz='America/New_York').tz_localize(None);monday=now.normalize()-pd.Timedelta(days=now.weekday())
    ui.html('<div class="eyebrow">MARKET SNAPSHOT · NEW YORK</div><div class="market-clock"><div><strong>This week</strong><span>'+ui.date(monday)+' — '+ui.date(monday+pd.Timedelta(days=6))+'</span></div><div><strong>'+now.strftime('%B %Y')+'</strong><span>'+ui.date(now.to_period('M').start_time)+' — '+ui.date(now.to_period('M').end_time)+'</span></div></div>')
    details=[]
    for symbol in ['CL','DXY','BZ','NG','GC']:
        name,unit=data.MARKETS[symbol];d,meta=data.read(root,'quote_'+symbol)
        if d.empty and symbol=='CL':
            d,meta=data.local_roll(root);meta.update({'basis':'ATLAS selected contract · final daily close'})
        if d.empty:
            ui.html('<div class="compact-quote"><strong>'+ui.text(name)+'</strong><span class="quote-meta">Quote not loaded</span></div>');continue
        row=d.iloc[-1];previous=float(d.iloc[-2].close) if len(d)>1 else None
        tone,arrow,change=price_change(float(row.close),previous)
        prior_date=ui.date(d.iloc[-2].date) if len(d)>1 else 'not available'
        ui.html('<div class="compact-quote"><div class="quote-top"><strong>'+ui.text(name)+'</strong><b>'+ui.number(row.close,3 if symbol=='NG' else 2)+'</b></div><div class="quote-bottom"><span class="quote-meta">'+ui.date(row.date)+'</span><span class="quote-change '+tone+'" title="Compared with supplied close on '+ui.text(prior_date)+'">'+arrow+' '+ui.text(change)+'</span></div><span class="quote-meta">'+ui.text(unit)+' · '+ui.text(row.get('contract',symbol))+' · '+ui.text(row.status)+'</span></div>')
        details.append(name+': '+meta.get('basis','Provider close')+'. Source: '+meta.get('source','FinzData')+'. Previous supplied observation: '+prior_date+'.')
    st.caption('Stored closes, not live ticks. Arrows compare the previous available close, which may precede yesterday.')
    with st.popover('Quote details',width='stretch'):
        for note in details:st.write(note)
        st.caption('Related-market prices are context only and do not enter the prediction model.')
