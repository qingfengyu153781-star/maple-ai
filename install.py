"""Install native files without running a package manager or restarting DSH."""
from pathlib import Path
from datetime import datetime
import sys,shutil,json,hashlib,os
import PIL,win32com.client
ROOT=Path(__file__).resolve().parent
home=Path.home()/'.dsh';profile=home/'profiles'/'desktop';patch=profile/'cordis.patch.yml';manifest=profile/'package.json'
plugin=profile/'node_modules'/'@local'/'maple-ai';skill=home/'skills'/'maple-ai'
if not (patch.is_file() and manifest.is_file()):raise SystemExit('No desktop profile')
exe=Path(sys.executable).resolve().as_posix();mark='# maple-ai:begin';end='# maple-ai:end'
entry=mark+"\n- insert:\n    - id: maple-ai\n      name: '@local/maple-ai'\n      config:\n        python: '"+exe.replace("'","''")+"'\n"+end+'\n'
files=['package.json','index.js','skill.py','SKILL.md','PROMPT.md','engine/render.py','engine/render.jsx','engine/usage.md','engine/test_render.py']
if not all((ROOT/f).is_file() for f in files):raise SystemExit('Incomplete package')
config=patch.read_bytes();deps=manifest.read_bytes();old=config.decode('utf-8-sig');pkg=json.loads(deps.decode('utf-8-sig'))
if plugin.exists() or skill.exists() or 'maple-ai' in old or '@local/maple-ai' in pkg['dependencies']:raise SystemExit('Already installed or name conflict. No overwrite.')
backup=profile/('maple-backup-'+datetime.now().strftime('%Y%m%d%H%M%S'));backup.mkdir();print('Backup:',backup)
for path in [patch,manifest]:shutil.copy2(path,backup/path.name)
# Keep a persistent local package source outside node_modules for future reinstalls.
for dest in [skill,plugin]:
    dest.mkdir(parents=True,exist_ok=False)
    for f in files:
        dst=dest/f;dst.parent.mkdir(exist_ok=True);shutil.copy2(ROOT/f,dst)
        if dst.read_bytes()!=(ROOT/f).read_bytes():raise RuntimeError('copy '+f)
if patch.read_bytes()!=config or manifest.read_bytes()!=deps:raise RuntimeError('Profile changed; config untouched')
pkg['dependencies']['@local/maple-ai']='file:'+skill.as_posix()
for path,data in [(manifest,(json.dumps(pkg,ensure_ascii=False,indent=2)+'\n').encode()),(patch,config+b'\n'+entry.encode())]:
    tmp=path.with_name(path.name+'.maple-new')
    with tmp.open('xb') as f:f.write(data)
    os.replace(tmp,path)
print('INSTALLED',skill,plugin);print('Restart DSH to load Cordis config.')
