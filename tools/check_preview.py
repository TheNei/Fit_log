from import_notes import DATA
import json
parsed=json.loads((DATA/'parsed.json').read_text('utf8'))
days=parsed['days']
rows=json.loads((DATA/'preview.json').read_text('utf8'))
assert len(rows)==len(days)
assert days['2024-02-29']['weightKg']==100
assert days['2024-07-13']['weightKg']==94.8
assert days['2026-10-09']['weightKg'] is None
assert days['2026-12-18']['training']=='练胸 · 60 分钟'
assert days['2026-12-22']['training']=='练背 · 40 分钟'
assert days['2026-12-21']['training']=='下班未训练'
for day,expected in [('21',[72,84,120,52]),('22',[120,72,100,8])]:
    dish=days['2026-12-'+day]['events'][1]['dishes'][0]
    assert dish['possibleSameBatch']
    assert [i['consumed'] for i in dish['ingredients']]==expected
daily={r['date']:r for r in rows}
for day,kcal in zip(['19','20','21'],[4785,2683,1726]):
    r=daily['2026-12-'+day]
    assert 4*(r['protein']+r['carbs'])+9*r['fat']==kcal
print('OK')
import nutrition
from import_notes import extract
db=nutrition.load()
assert db['生米'][1][2]>2*db['熟米饭'][1][2]
assert db['猪瘦肉'][0]!=db['猪里脊'][0]
assert nutrition.package('面包','50g面包（1217kj/100g,p 9.9 g/100g,f 5.5g/100g , c 49.7g /100g)')==[9.9,5.5,49.7]
assert nutrition.package('牛肉丸','牛肉丸（P16 F3 /100g）') is None
assert extract('酸菜鸡胸肉的一半（酸菜150g+500g鸡胸肉+30g花生油炒）')[1][0]['ingredients'][1]['consumed']==250
assert nutrition.calculate({'events':[],'notes':[]},db).get('kcal') is None
print(len(db),'aliases')
