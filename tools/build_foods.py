"""Build offline SQLite from USDA FoodData Central SR Legacy CSV (April 2018)."""
import csv
import io
import sqlite3
import zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
with zipfile.ZipFile(root/'data/usda.zip') as z:
    def rows(file):
        path=next(x for x in z.namelist() if x.split('/')[-1]==file+'.csv')
        with z.open(path) as raw:
            yield from csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig'))
    foods={r['fdc_id']:[r['description'],None,None,None,None] for r in rows('food')}
    fields={'1003':1,'1004':2,'1005':3,'1008':4}
    for r in rows('food_nutrient'):
        if r['nutrient_id'] in fields and r['amount']:
            foods[r['fdc_id']][fields[r['nutrient_id']]]=float(r['amount'])
assert len(foods)>7000
with sqlite3.connect(root/'foods.sqlite') as db:
    db.execute('BEGIN')
    db.execute('DROP TABLE IF EXISTS food')
    db.execute('CREATE TABLE food(fdc INTEGER PRIMARY KEY, description TEXT, protein REAL, fat REAL, carbs REAL, kcal REAL)')
    db.executemany('INSERT INTO food VALUES(?,?,?,?,?,?)',([k]+v for k,v in foods.items()))
    print(db.execute('SELECT count(*),count(protein),count(fat),count(carbs) FROM food').fetchone())
