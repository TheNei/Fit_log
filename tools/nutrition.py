"""Offline food composition, grams per 100 g edible portion."""
import re
import json
import sqlite3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FIELDS=('protein','fat','carbs')
AUTO='本地食材小计'


def load():
    result={}
    with sqlite3.connect((ROOT/'foods.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        for line in (ROOT/'food-aliases.txt').read_text('utf-8-sig').splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            code,*names=line.split()
            values=db.execute('SELECT protein,fat,carbs FROM food WHERE fdc=?',(code,)).fetchone()
            if not values or None in values:
                raise ValueError(line)
            for name in names:
                if name in result:
                    raise ValueError(name)
                result[name]=(int(code),values)
    custom=ROOT/'data/labels.json'
    if custom.exists():
        for name,values in json.loads(custom.read_text('utf-8-sig')).items():
            nums=[float(values[k]) for k in FIELDS]
            if not all(0<=n<=100 for n in nums) or sum(nums)>101:
                raise ValueError(name)
            result[name]=(None,nums)
    return result


def package(name,line):
    # Require all three values and a clear per-100g basis on the same food.
    match=re.search(re.escape(name)+r'(?:\s*[0-9.]+g)?\s*[（(]([^（）()]+)[）)]',line,re.I)
    if not match or not re.search(r'/\s*100\s*g',match[1],re.I):
        return None
    parts=re.findall(r'(蛋白质|脂肪|碳水|[pfc])\s*[:：]?\s*([0-9]+(?:\.[0-9]+)?)',match[1].lower())
    values={dict(蛋白质='p',脂肪='f',碳水='c').get(k,k):float(v) for k,v in parts}
    if len(values)==3 and sum(values.values())<=101:
        return [values[k] for k in 'pfc']


def calculate(row,lookup):
    details=[]
    missing=[]
    totals=[0.,0.,0.]
    for event,line in zip(row['events'],row['notes'],strict=True):
        items=event['items']+[i for d in event['dishes'] for i in d['ingredients']]
        for item in items:
            name=item['name']
            grams=item['consumed']
            label=package(name,line)
            if (not label and name not in lookup) or item['unit']!='g':
                missing.append(name)
                continue
            code,values=(None,label) if label else lookup[name]
            if code in (168928,168927,170189,169247) or name=='煎鸡胸肉':
                missing.append(name+'（近似匹配）')
            amounts=[v*grams/100 for v in values]
            totals=[a+b for a,b in zip(totals,amounts)]
            details.append(dict(name=name,g=grams,fdc=code,ref=event['ref'],
                                **dict(zip(FIELDS,[round(v,2) for v in amounts]))))
        if len(items)<len(re.findall(r'\d\s*(?:kg|g|ml|克|升|l)\b(?!/)',line,re.I|re.ASCII)):
            missing.append(event['ref'])
    result=dict(items=details,unmatched=list(dict.fromkeys(missing)))
    if details:
        result.update(zip(FIELDS,[round(v,1) for v in totals]))
        result['kcal']=round(sum(v*k for v,k in zip(totals,(4,9,4))))
    return result
