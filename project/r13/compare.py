"""Select matched panels by complete period, event, fee scope, currency and method."""
from collections import defaultdict
from math import isfinite


def common_panel(records,objects,*,scope,event,category,period_type='calendar_year',year=None,cumulative=False):
    objects=sorted(set(objects))
    def empty(reason):
        return dict(eligible=False,reason=reason,rows=[],years=[],counterparts=[])
    if not objects:return empty('未选择对象')
    cells=defaultdict(lambda:defaultdict(list))
    for r in records:
        if r['object'] not in objects or not r['complete'] or r['value'] is None or not isfinite(r['value']):continue
        if (r['scope'],r['event'],r['category'],r['period_type'])!=(scope,event,category,period_type):continue
        if year is not None and r['year']!=year:continue
        # A statutory zero stays zero across currencies. Keep each displayed currency.
        unit='statutory_zero' if r['method']=='statutory_zero' and r['value']==0 else r['unit']
        key=r['counterpart'],unit,r['method']
        cells[r['year'],r['object']][key].append(r)
    eligible={}
    for y in sorted({y for y,_ in cells},reverse=True):
        matched=set.intersection(*({key for key,values in cells[y,obj].items() if len(values)==1} for obj in objects))
        if matched:eligible[y]=matched
    for years in ([sorted(eligible)] if cumulative else ([y] for y in eligible)):
        if not years:continue
        common=set.intersection(*(eligible[y] for y in years))
        if not common or len({s[1:] for s in common})!=1:continue
        return dict(eligible=True,years=years,counterparts=sorted({s[0] for s in common}),
                    rows=[cells[y,o][s][0] for y in years for o in objects for s in sorted(common)])
    return empty('未找到共同完整期间、对手方、单位及金额口径')
