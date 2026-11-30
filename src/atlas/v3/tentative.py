"""Descriptive weekly price-pressure mechanisms, never a forecast probability.

No seasonal significance test is relaxed. Groups are not counted or averaged.
Products supplied is a consumption proxy; flow comparisons are not a balance
reconciliation. Missing inputs yield an unclear reading for the affected group.
"""
import math


def groups(evidence):
    def change(key):
        value=evidence.get(key,{}).get('weekly_change')
        return float(value) if isinstance(value,(int,float)) and math.isfinite(value) else None
    def signs(values):
        if any(v is None for v in values):return 'Unclear'
        positive=any(v>0 for v in values);negative=any(v<0 for v in values)
        return 'Mixed' if positive and negative else 'Bullish' if positive else 'Bearish' if negative else 'Little change'
    def inverse(key):
        v=change(key);return -v if v is not None else None
    def item(name,keys,label,why):
        observations=[];season=[]
        for key in keys:
            e=evidence.get(key,{});v=change(key)
            unit='percentage points' if key=='utilisation' else e.get('unit','')
            observations.append(f"{e.get('name',key)}: {v:+.3f} {unit}" if v is not None else f"{e.get('name',key)}: weekly change unavailable")
            season.append(e.get('name',key)+': '+e.get('level_position','unavailable'))
        return dict(group=name,indication=label,observed='; '.join(observations),explanation=why,
                    seasonal='; '.join(season),sources=[evidence[k]['url'] for k in keys if evidence.get(k,{}).get('url')])
    rows=[]
    rows.append(item('Crude storage & Cushing',['crude','cushing'],signs([inverse('crude'),inverse('cushing')]),
        'Draws may support WTI; builds may weigh on it. Opposite national and Cushing changes suggest mixed conditions. Cushing is part of national stocks, not a separate vote.'))
    supply=[change(k) for k in ['production','imports','exports']]
    net=None if any(v is None for v in supply) else supply[0]+supply[1]-supply[2]
    rows.append(item('Domestic supply & trade',['production','imports','exports'],signs([None if net is None else -net]),
        ('Production + imports − exports changed by '+f'{net:+.3f} million barrels/day. ' if net is not None else '')+
        'More crude available domestically may weigh on WTI; less may support it. This is a partial flow measure, not a verified balance; shipment timing, transfers and adjustments matter.'))
    rows.append(item('Refinery demand for crude',['runs','utilisation'],signs([change('runs'),change('utilisation')]),
        'Higher crude inputs suggest stronger refinery demand and may support WTI; lower inputs suggest the reverse. Utilisation provides corroboration, not an extra vote. Rising product stocks can weaken this support.'))
    for name,stock,demand in [('Gasoline demand & stocks','gas_stock','gas_demand'),('Distillate demand & stocks','dist_stock','dist_demand')]:
        rows.append(item(name,[stock,demand],signs([inverse(stock),change(demand)]),
            'Rising products supplied with falling stocks suggests tightening and may support crude demand. Falling supplied with rising stocks suggests easing and may weigh on it. Opposing changes are mixed; refinery output and trade can explain stocks. Products supplied is a noisy consumption proxy.'))
    rows.append(item('Broader consumption & strategic reserve',['total_demand','spr'],'Context only',
        'Rising total products supplied may support prices, all else equal; falling supplied may weaken support. It overlaps the product groups. SPR declines may reflect releases or transfers, but the stock change alone does not establish the destination or price impact.'))
    return rows
