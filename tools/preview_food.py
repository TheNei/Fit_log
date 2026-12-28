from html import escape
from storage import records,DB
from collections import Counter
rows=[r for r in records() if r.get('notes') and r['date']>='2026-10-11']
cols=['kcal','protein','fat','carbs']
for r in rows:
 if r.get('kcal') is None and all(r.get(k)!=None for k in cols[1:]):
  r['kcal']=round(4*r['protein']+9*r['fat']+4*r['carbs'])
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FitLog 饮食复盘</title>
<style>body{max-width:1040px;margin:auto;padding:3% 2%;font:15px/1.65 system-ui;color:#183937;background:#f3f6f5}h1{font-size:26px}h2{font-size:16px;color:#207963}summary,header{display:grid;grid-template-columns:1.1fr repeat(4,1fr);gap:2%;align-items:center;padding:12px 2%}summary{cursor:pointer}header{position:sticky;top:0;background:#173c36;color:white;border-radius:10px;font-size:13px}details{margin:5px 0;background:white;border-radius:10px}summary:hover,details[open] summary{background:#e4f1ed}i{height:6px;display:block;border-radius:3px;background:#317969;margin-top:4px}b:nth-child(3) i{background:#269d8c}b:nth-child(4) i{background:#d97d31}b:nth-child(5) i{background:#7283d3}article{padding:1% 3%}small{display:block;color:#54736e}p{margin:8px 0}@media(max-width:620px){body,header{font-size:12px}}</style>
<h2>FITLOG　 /　 2026.10 — 12</h2><h1>每日饮食复盘</h1>
<p>点击日期行展开原文与已计入食材。每列的色条按该列最大值缩放。小计可能漏餐，不能用来判断全天热量缺口。空白用 — 标记。</p>
<p>熟面和挂面分别参考熟、干小麦意面，麻酱参考芝麻酱，油麦菜参考罗马生菜，煎鸡胸肉按生重估算。</p>
<header><span>日期</span><span>热量 kcal</span><span>蛋白质 g</span><span>脂肪 g</span><span>碳水 g</span></header>"""
for r in reversed(rows):
 source=r.get('nutritionSource','未计算').replace('本地食材小计','食材小计')
 page+=f'<details><summary><span>{r["date"][5:]}<small>{escape(source)}</small></span>'
 for k in cols:
  n=r.get(k)
  width=100*(n or 0)/max(x.get(k) or 0 for x in rows)
  page+=f'<b>{n if n is not None else "—"}<i style="width:{width:.2f}%"></i></b>'
 page+='</summary><article>'+''.join('<p>'+escape(n)+'</p>' for n in r['notes'])
 calc=r.get('calculation',{})
 page+='<small>自动匹配（与手工估算分开） · '+escape('、'.join(f"{i['name']} {i['g']:g}g" for i in calc.get('items',[])) or '暂无')+'</small></article></details>'
(DB.parent/'饮食复盘.html').write_text(page+'</html>','utf8')
print(len(rows),Counter(r.get('nutritionSource') for r in rows))
print(Counter(n for r in rows for n in r['calculation']['unmatched'] if 'md:' not in n and '近似' not in n).most_common(4))
print([r['date'] for r in rows if not r.get('nutritionSource')])
