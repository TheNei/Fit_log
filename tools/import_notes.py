"""FitLog local import. Preview by default, --apply to publish."""
import argparse
import nutrition
import storage
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = storage.DB
DAY = re.compile(r'^(\d{1,2})([-/:])(\d{1,2})(?=$|[ ：:])\s*[:：]?\s*(.*)')
from dishes import MEAL, NUMBER, CN, extract

def write(path, content):
    with NamedTemporaryFile('w', dir=path.parent, encoding='utf8', delete=False) as f:
        f.write(content)
    Path(f.name).replace(path)


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n'


def workout(text):
    text = re.sub(r'昨晚[^，。]*|没练|不练|没去练', '', text)
    text = re.sub(r'锻炼了?一小时([肩背胸腿])部', r'练\1一小时', text)
    text = re.sub(r'(\d+分钟)跑步机', r'有氧\1', text)
    if '篮球' not in text:
        text = text.replace('投篮','篮球')
    text = re.sub('跑步(?!机)','有氧',text)
    matches = list(re.finditer(r'练(?:了|完)?(?:\d+分钟的)?(胸|背|腿|肩|二头)|([胸背腿肩])部训练|篮球|有氧|爬坡', text))
    result = []
    for i,m in enumerate(matches):
        label = '练'+(m[1] or m[2]) if any(m.groups()) else ('篮球' if m[0]=='篮球' else '有氧')
        segment = text[m.start():matches[i+1].start() if i+1<len(matches) else None]
        if m[2]:
            segment = text[max(0,m.start()-6):m.start()] + segment
        duration = re.search(r'(一个半|一|半|三十|四十|五十|\d+)(?:个)?(小时|分钟)', segment)
        mins = None
        if duration:
            n = duration[1]
            value = float(n) if n.isdigit() else {'一个半':1.5,'一':1,'半':.5,'三十':30,'四十':40,'五十':50}[n]
            mins = int(value*(60 if duration[2]=='小时' else 1))
        result.append((label,mins))
    return result


def parse(folder):
    days, review, targets = {}, [], {}
    def read(name):
        return (folder/(name+'.md')).read_text('utf-8-sig').splitlines()
    for line in read('减脂方案与饮食计划'):
        if m := re.match(r'\|\s*(蛋白质|脂肪|碳水)\s*\|\s*(\d+)\s*[-–~]\s*(\d+)g', line):
            targets[m[1]] = [int(m[2]),int(m[3])]
    for source in ['体重记录','饮食记录']:
        body = source=='体重记录'
        year = day = unit = None
        for num,raw in enumerate(read(source),1):
            line = raw.strip()
            ref = f'{source}.md:{num}'
            if not line or line=='---':
                continue
            if line.startswith('#'):
                day = None
                if m := re.search(r'(\d{2,4})年',line):
                    year = int(m[1])%100+2000
                    unit = None
                continue
            if m := DAY.match(line):
                try:
                    day = date(year,int(m[1]),int(m[3])).isoformat()
                except (ValueError,TypeError):
                    review.append(f'{ref} 日期不明 {line}')
                    day = None
                    continue
                if m[2]==':':
                    review.append(f'{ref} 暂按 {day} 解析 {line}')
                line = m[4]
            elif re.match(r'^(国庆|8-10月|从四月|\d+月)',line):
                day = None
            if not day:
                review.append(f'{ref} 未分配日期或背景 {line}')
                continue
            row = days.setdefault(day,dict(date=day,notes=[],sources=[],events=[],sessions={},measurements={}))
            row['sources'].append(dict(ref=ref,raw=raw,hash=hashlib.sha256(raw.encode()).hexdigest()))
            line = re.sub(r'^[-*]\s*','',line).strip()
            if not line:
                continue
            if body:
                if '上面用斤' in line:
                    for prior in days.values():
                        if prior['date'][:4]==str(year) and prior.get('rawWeight') and not prior.get('weightUnit'):
                            prior.update(weightUnit='斤',weightKg=prior['rawWeight']/2)
                    unit='斤'
                if '下面用kg' in line:
                    unit='kg'
                clean = re.sub('（.*?）','',line)
                for key,val in re.findall(r'(肚围|腰围|胸围|臀围|头围|臂围|肩宽|臂长|脚长|上半身长)\s*[:：]?\s*('+NUMBER+')',clean):
                    row['measurements'][key]=float(val)
                line = re.sub(r'^腰围[:：]?\d+\s+','',line)
            w = re.match(r'^(?:体测|体检)?('+NUMBER+r')\s*(kg|斤)?(?=$|[，, (（腰])',line,re.I)
            if w and 35<=float(w[1])<=350:
                val = float(w[1])
                u = (w[2] or (unit if body else None))
                kg = val/(2 if u=='斤' else 1) if u else None
                if 'rawWeight' in row and val!=row['rawWeight'] and (kg is None or kg!=row.get('weightKg')):
                    review.append(f'{ref} 体重冲突 {line}')
                elif not row.get('weightKg'):
                    row.update(rawWeight=val,weightUnit=u,weightKg=kg)
            for label,minutes in workout(line):
                row['sessions'][label]=minutes or row['sessions'].get(label)
            if body:
                continue
            if line not in row['notes']:
                row['notes'].append(line)
            else:
                continue
            meal = MEAL.search(line)
            items,dishes = extract(line)
            row['events'].append(dict(ref=ref,meal=meal[0] if meal else None,items=items,dishes=dishes))
            if re.search(r'成|[0-9]\s*(g|ml|克)',line,re.I) and (not items and not dishes or line.count('成')>len(dishes) or any(not d['ingredients'] for d in dishes)):
                review.append(f'{ref} 分量需核对 {line}')
    if not days or not any(r['notes'] for r in days.values()):
        raise ValueError('没有识别到饮食记录')
    for day,row in days.items():
        if row.get('rawWeight') and not row.get('weightUnit'):
            review.append(f"{day} 体重单位待确认 {row['rawWeight']} {row['sources'][0]['ref']}")
        labels = [k+(f' · {v} 分钟' if v else '') for k,v in row.pop('sessions').items()]
        if labels:
            row['training']='、'.join(labels)
        elif any('下班没练' in s for s in row['notes']):
            row['training']='下班未训练'
    # Link only adjacent, identical recipes whose portions sum to one.
    recipes = {}
    for key,row in sorted(days.items()):
        for event in row['events']:
            for dish in event['dishes']:
                signature = re.sub(r'\s+', '', dish['recipe'])
                prior = recipes.get(signature)
                if prior and (date.fromisoformat(key)-date.fromisoformat(prior[0])).days<=1 and abs(prior[1]['share']+dish['share']-1)<1e-8:
                    dish['possibleSameBatch'] = prior[2]
                    del recipes[signature]
                else:
                    recipes[signature] = key,dish,event['ref']
    return days,targets,review
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--folder',type=Path,default=Path(r'F:\Notes\Projects\减脂'))
    cli.add_argument('--apply',action='store_true')
    args=cli.parse_args()
    days,targets,review=parse(args.folder)
    DATA.mkdir(exist_ok=True)
    old=dump(storage.records()) if OUT.exists() else '[]'
    previous={r['date']:r for r in json.loads(old)}
    lookup=nutrition.load()
    locked=storage.protected() if OUT.exists() else set()
    exported=[previous[k] for k in locked if k in previous]
    for key in sorted(locked & days.keys()):
        review.append(key+' 已由网页修改或删除，跳过 Markdown 覆盖')
    macros=['protein','fat','carbs']
    for key,row in sorted(days.items()):
        if key in locked:
            continue
        prior=previous.get(key,{})
        entry={k:v for k,v in row.items() if k not in ('sources','events')}
        result=nutrition.calculate(row,lookup)
        row['calculation']=result
        entry['calculation']=result
        if prior.get('nutritionSource')==nutrition.AUTO:
            prior={}
        for field in macros+['remark']:
            if field in prior:
                entry[field]=prior[field]
        for field in macros:
            entry.setdefault(field,None)
        if all(entry.get(k) is not None for k in macros):
            entry['nutritionSource']='已有估算'
            if prior.get('notes')!=entry['notes']:
                review.append(key+' 原文变化，请复核已有营养估算')
        elif result['items'] and not any(entry.get(k) is not None for k in macros):
            entry.update({k:result[k] for k in macros})
            entry['nutritionSource']=nutrition.AUTO
            entry['kcal']=result['kcal']
        exported.append(entry)
    exported.sort(key=lambda r:r['date'])
    missing=previous.keys()-days.keys()-locked
    if missing:
        review.append('旧数据日期缺失，禁止覆盖 '+str(sorted(missing)))
    payload=dump(exported)
    write(DATA/'preview.json',payload)
    write(DATA/'parsed.json',dump(dict(targets=targets,days=days)))
    summary=dict(days=len(days),diet=sum(bool(r['notes']) for r in exported),
                 training=sum(bool(r.get('training')) and '未训练' not in r['training'] for r in exported),
                 weights=sum(bool(r.get('weightKg')) for r in exported),
                 manual=sum(r.get('nutritionSource')=='已有估算' for r in exported),auto=sum(r.get('nutritionSource')==nutrition.AUTO for r in exported),review=len(review))
    print(summary,targets)
    write(DATA/'review.md','# FitLog 导入复核\n\n'+str(summary)+'\n\n规则识别仅供核对，未列出的问题也可能存在。\n\n'+'\n'.join('- '+s for s in review)+'\n')
    if args.apply:
        if missing:
            raise ValueError('请检查 data/review.md')
        if old!=payload:
            write(DATA/('backup-'+hashlib.sha256(old.encode()).hexdigest()[:12]+'.json'),old)
            storage.save(exported)
            print('Updated',OUT)
        else:
            print('Unchanged')


if __name__=='__main__':
    main()

