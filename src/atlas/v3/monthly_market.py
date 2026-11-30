"""Read-only, selectable three-session windows; no training on page visits."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from atlas.storage import read_json
from . import ui
from .market import clean_bars

COLORS={'bullish':'#55bd91','bearish':'#e58178','neutral':'#cbb15f','unavailable':'#8c999f'}


def window_figure(bars,sessions,month,origin,forecast=None,style='Candles',dark=False):
    """All prices belong to one contract. Missing exchange sessions stay gaps."""
    start=pd.Timestamp(month).to_period('M').start_time;end=start+pd.offsets.MonthEnd(0)
    origin=pd.Timestamp(origin);future=sessions[sessions>origin][:3]
    target=future[-1] if len(future)==3 else None
    right=max(end,target) if target is not None else end
    dates=sessions[(sessions>=start)&(sessions<=right)]
    d=bars.set_index('date').reindex(dates).rename_axis('date').reset_index()
    direction=(forecast or {}).get('direction','unavailable');color=COLORS.get(direction,COLORS['unavailable'])
    fig=go.Figure();green='#94d6b6' if dark else '#20584c'
    if style=='Candles':
        fig.add_trace(go.Candlestick(x=d.date,open=d.open,high=d.high,low=d.low,close=d.close,name='Daily OHLC',increasing_line_color=green,decreasing_line_color='#db8479'))
    fig.add_trace(go.Scatter(x=d.date,y=d.close,mode='lines+markers',line=dict(color=green,width=1.5),marker=dict(size=7),name='Close · click a date',customdata=[[str(x.date())] for x in d.date],hovertemplate='%{x|%d %b}<br>Close $%{y:.2f}<extra></extra>',connectgaps=False))
    if target is not None:
        fig.add_vrect(x0=origin.isoformat(),x1=target.isoformat(),fillcolor=color,opacity=.12,line_width=0,layer='below')
        for date in [origin,target]:fig.add_vline(x=date.isoformat(),line_width=1,line_dash='dot',line_color=color)
        w=d[d.date.between(origin,target)]
        fig.add_trace(go.Scatter(x=w.date,y=w.close,mode='lines',line=dict(color=color,width=4),name='Selected three-session movement',connectgaps=False,hoverinfo='skip'))
        if forecast:
            # Symbolic arrow in paper coordinates: never implies a price magnitude.
            sign={'bullish':1,'bearish':-1,'neutral':0}.get(direction,0)
            top=float(d.high.max());span=max(float(d.high.max()-d.low.min()),1.)
            fig.add_annotation(x=target.isoformat(),ax=origin.isoformat(),xref='x',axref='x',y=top+span*(.16+sign*.06),ay=top+span*(.16-sign*.06),yref='y',ayref='y',text='',showarrow=True,arrowhead=3,arrowwidth=3,arrowcolor=color)
        fig.add_annotation(x=origin.isoformat(),xref='x',y=1.08,yref='paper',text=direction.title()+' · three sessions',showarrow=False,font=dict(color=color))
    high=d.high.max();low=d.low.min()
    if pd.notna(high) and pd.notna(low):fig.update_yaxes(range=[low-(high-low)*.05-0.1,high+max((high-low)*.25,.8)],title='USD / barrel',tickprefix='$')
    fig.update_layout(clickmode='event+select',dragmode='pan',xaxis_rangeslider_visible=False,selectionrevision=str(origin),uirevision=str(month)+str(bars.contract.iloc[0]))
    fig.update_xaxes(range=[start-pd.Timedelta(hours=12),right+pd.Timedelta(days=1)],tickformat='%d %b',rangebreaks=[dict(bounds=['sat','mon'])])
    return fig,target


@st.cache_data(show_spinner=False,max_entries=4)
def read_bars(path,stamp):
    return pd.read_parquet(path)


def chart(root,current):
    rawpath=root/'data/v3/finz/bars.parquet'
    calpath=root/'config/v3/sessions.verified-current.csv'
    if not rawpath.exists() or not calpath.exists():
        st.info('Monthly contract prices are not loaded. Update market data in Developer mode.');return
    calendar=pd.read_csv(calpath);calendar['date']=pd.to_datetime(calendar.date)
    now=pd.Timestamp.now(tz='UTC')
    sessions=pd.DatetimeIndex(calendar.loc[calendar.eligible.eq(True),'date']).sort_values()
    raw=read_bars(str(rawpath),rawpath.stat().st_mtime_ns).copy();raw['date']=pd.to_datetime(raw.date)
    raw,_=clean_bars(raw,sessions,allow_preliminary=True)
    closed=calendar.loc[pd.to_datetime(calendar.close_utc,utc=True)<now,'date']
    raw=raw[raw.date.isin(closed)]
    if raw.empty:st.info('No valid completed-session contract prices available.');return
    months=sorted(raw.date.dt.strftime('%Y-%m').unique())
    a,b=st.columns([1.4,1])
    with a:month=st.selectbox('Month',months,index=len(months)-1,format_func=lambda x:pd.Timestamp(x+'-01').strftime('%B %Y'))
    with b:style=ui.choices('Chart style',['Candles','Close line'],'monthly_style')
    dates=sorted(raw.loc[raw.date.dt.strftime('%Y-%m').eq(month),'date'].dt.strftime('%Y-%m-%d').unique())
    state='month_origin_'+month
    if st.session_state.get(state) not in dates:st.session_state[state]=dates[-1]
    origin=st.session_state[state]
    records=read_json(root/'data/v3/monthly_forecasts.json') if (root/'data/v3/monthly_forecasts.json').exists() else {}
    forecasts={f['reference_date']:f for f in records.get('rows',[])}
    if current:forecasts[current['reference_date']]=current
    f=forecasts.get(origin)
    day=raw[raw.date.eq(pd.Timestamp(origin))]
    # Without a forecast, highest-volume contract is a labelled chart-only choice.
    contract=f['contract'] if f else day.sort_values('volume').iloc[-1].contract
    bars=raw[raw.contract.eq(contract)].sort_values('date')
    st.markdown('**'+ui.text(contract)+' · daily prices · '+pd.Timestamp(month+'-01').strftime('%B %Y')+'**')
    st.caption('Click a closing-price dot to inspect the following three exchange sessions. The arrow indicates direction, not a predicted price.')
    plotkey='monthly_plot_'+month
    def selected():
        points=st.session_state.get(plotkey,{}).get('selection',{}).get('points',[])
        if points:
            value=points[-1].get('customdata')
            if isinstance(value,(list,tuple)) and value and value[0] in dates:
                st.session_state[state]=value[0]
                st.session_state['date_picker_'+month]=value[0]
    fig,target=window_figure(bars,sessions,month+'-01',origin,f,style,ui.dark())
    ui.chart(fig,470,True,key=plotkey,on_select=selected,selection_mode='points')
    st.caption('Selected '+ui.date(origin)+' → '+ui.date(target)+' · '+contract+' throughout the chart, including the highlighted window.')
    # Accessible alternative to mouse selection; callback runs before rendering.
    def selected_date():st.session_state[state]=st.session_state['date_picker_'+month]
    st.selectbox('Or choose a session',dates,index=dates.index(origin),key='date_picker_'+month,on_change=selected_date,format_func=ui.date)
    if f:
        ui.html(ui.badge(f['direction'].title(),{'bullish':'green','bearish':'red','neutral':'amber'}.get(f['direction'],'gray')))
        st.caption(('Reconstructed estimate using current historical data vintages' if f.get('reconstructed') else 'Saved forecast')+' · model refit '+ui.date(f.get('refit_date')))
        if f.get('uses_preliminary'):st.caption('Preliminary inputs were accepted for this estimate; revisions are possible.')
        if pd.Timestamp(f['target_close_at'])<now:st.caption('This forecast period has ended. It is historical, not a current outlook.')
    else:
        reason=next((r['reason'] for r in records.get('unavailable',[]) if r['date']==origin),'No saved estimate or complete eligible inputs for this date. Run Generate forecast to prepare available estimates.')
        st.info('Forecast unavailable: '+reason)
    st.caption('Prices follow the selected forecast contract, not a spliced rollover series. Missing prices remain gaps. Historical reconstruction is not independent evidence of model accuracy.')
