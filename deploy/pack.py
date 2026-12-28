from pathlib import Path
import sqlite3,zipfile,hashlib
root=Path('.')
with sqlite3.connect('data/fitlog.sqlite3') as db, sqlite3.connect('data/vps-initial.sqlite3') as copy:
    db.backup(copy)
    assert copy.execute('pragma integrity_check').fetchone()==('ok',)
    print(copy.execute('select count(*) from daily_records').fetchone())
with zipfile.ZipFile('data/fitlog-release.zip','w',zipfile.ZIP_DEFLATED) as z:
    for file in ['tools/storage.py','tools/dishes.py','tools/agent_food.py','dist/index.html']:
        z.write(file)
    for p in Path('dist/assets').iterdir():
        if p.suffix in ('.js','.css'):
            z.write(p)
    backend=Path('backend.py').read_text('utf8').replace("'fitlog'","'fitlog_vps'").replace("'service':'fitlog_vps'","'service':'fitlog'")
    z.writestr('backend.py',backend)
    z.write('deploy/server.py','server.py')
    z.write('deploy/fitlog.service','fitlog.service')
    z.write('data/vps-initial.sqlite3','data/fitlog.sqlite3')
print(hashlib.sha256(Path('data/fitlog-release.zip').read_bytes()).hexdigest())
