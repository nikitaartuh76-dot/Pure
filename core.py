import json,sys,os,re,sqlite3,subprocess,hashlib,tempfile,datetime,tomllib
from pathlib import Path
from urllib.parse import unquote,urlparse
sys.path.insert(0,str(Path(__file__).resolve().parent))
import harness
from harness import H,C,A,L,FILES,jsonl,text

APPDATA=Path(os.environ.get('LOCALAPPDATA') or H)/'PrismInspector'
SETTINGS_FILE=APPDATA/'settings.json'
ICONS_DIR=Path(__file__).resolve().parent/'icons'
ACTIVE=os.getenv('CODEX_THREAD_ID')
UUID_RE=re.compile(r'^[a-fA-F0-9-]{36}$')
sessions={}
ICONS_CACHE=None
PROMPT_CACHE={}
LAST_TASKS=(0.0,{'Codex':False,'Antigravity':False,'Claude Code':False})

def running_apps():
    global LAST_TASKS
    import time
    now=time.monotonic()
    if now-LAST_TASKS[0]<8.0:return LAST_TASKS[1]
    tasks=subprocess.check_output(['tasklist.exe','/fo','csv','/nh'],creationflags=0x08000000).decode(errors='ignore').lower()
    res={name:any('"'+exe+'.exe"' in tasks for exe in exes) for name,exes in [('Codex',['codex']),('Antigravity',['antigravity','agy','antigravity ide']),('Claude Code',['claude'])]}
    LAST_TASKS=(now,res);return res

def load_icons():
    global ICONS_CACHE
    if ICONS_CACHE is not None:return ICONS_CACHE
    out={}
    if ICONS_DIR.is_dir():
        for f in ICONS_DIR.glob('*.svg'):
            s=re.sub(r'<!--.*?-->','',f.read_text(encoding='utf-8',errors='replace'),flags=re.S).strip()
            if f.stem.startswith('brand-') and 'fill=' not in s:s=s.replace('<svg ','<svg fill="currentColor" ',1)
            out[f.stem]=s
    ICONS_CACHE=out;return out

def load_settings():
    try:return json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}
def save_settings(obj):
    APPDATA.mkdir(parents=True,exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def local_ok(p):
    return p.is_absolute() and not str(p).startswith('\\\\') and bool(p.drive) and p.exists()

def first_prompt(app,path):
    try:mt=os.stat(path).st_mtime
    except OSError:return ''
    k=(app,str(path))
    hit=PROMPT_CACHE.get(k)
    if hit and hit[0]==mt:return hit[1]
    val=''
    for i,a in enumerate(jsonl(path)):
        if i>35:break
        if app=='Antigravity' and a.get('type')=='USER_INPUT':
            c=str(a.get('content') or '');m=re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>',c,re.S)
            t=(m.group(1) if m else c).strip().splitlines()
            if t:val=t[0][:80];break
        elif app=='Codex' and a.get('type')=='response_item':
            p=a.get('payload') or {}
            if p.get('role')=='user':
                tx=text(p.get('content')).strip()
                if tx and not tx.startswith(('# AGENTS.md','<')):
                    ls=tx.split('# My request:')[-1].strip().splitlines()
                    if ls:val=ls[0][:80];break
        elif app=='Claude Code' and a.get('type')=='user':
            tx=text((a.get('message') or {}).get('content')).strip()
            if tx:val=tx.splitlines()[0][:80];break
    PROMPT_CACHE[k]=(mt,val);return val

def list_sessions(include_icons=True):
    sessions.clear()
    titles={r['id']:r.get('thread_name') for r in jsonl(C/'session_index.jsonl') if 'id' in r}
    for provider,folder in [('Codex',C/'sessions'),('Claude Code',L/'projects')]:
        if not folder.is_dir():continue
        for f in folder.rglob('*.jsonl'):
            if 'subagents' in f.parts:continue
            key=f.stem[-36:]
            if not UUID_RE.fullmatch(key):continue
            st=f.stat()
            title=titles.get(key) or ('Текущая сессия' if key==ACTIVE else '') or first_prompt(provider,f) or ('Чат · '+key[:8])
            sessions[key]=dict(id=key,app=provider,title=title,time=st.st_mtime,path=str(f),cwd='')
    err=''
    db=A/'conversation_summaries.db'
    if db.exists():
        try:
            with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=1) as d:
                for key,title,date,uris,n in d.execute('select conversation_id,title,last_modified_time,workspace_uris,step_count from conversation_summaries'):
                    if not UUID_RE.fullmatch(key):continue
                    paths=json.loads(uris or '[]') or []
                    cwd=unquote(urlparse(paths[0]).path).lstrip('/') if paths and str(paths[0]).startswith('file:///') else ''
                    tr=A/'brain'/key/'.system_generated'/'logs'/'transcript.jsonl'
                    ts=datetime.datetime.fromisoformat(date).timestamp() if date else 0
                    if tr.is_file():ts=max(ts,tr.stat().st_mtime)
                    t=title or (first_prompt('Antigravity',tr) if tr.is_file() else '') or ('Чат · '+key[:8])
                    sessions[key]=dict(id=key,app='Antigravity',title=t,time=ts,cwd=cwd,steps=n,path=str(tr) if tr.is_file() else '')
        except Exception:err='Индекс Antigravity временно занят'
    if (A/'brain').is_dir():
        for tr in (A/'brain').glob('*/.system_generated/logs/transcript.jsonl'):
            key=tr.parts[-4]
            if not UUID_RE.fullmatch(key):continue
            if key not in sessions:
                sessions[key]=dict(id=key,app='Antigravity',title=first_prompt('Antigravity',tr) or ('Чат · '+key[:8]),time=tr.stat().st_mtime,cwd='',path=str(tr))
            elif not sessions[key].get('path'):
                sessions[key]['path']=str(tr);sessions[key]['time']=max(sessions[key]['time'],tr.stat().st_mtime)
    running=running_apps()
    ordered=sorted(sessions.values(),key=lambda x:(x['id']==ACTIVE,x['time']),reverse=True)
    out=dict(sessions=ordered,running=running,error=err)
    if include_icons:out['icons']=load_icons()
    return out

def inspect_target(q):
    if not sessions:list_sessions()
    sid=q.get('id','')
    s=sessions.get(sid)
    app=s['app'] if s else (q.get('app') or 'Codex')
    app_sessions=sorted((x for x in sessions.values() if x['app']==app and x.get('path')),key=lambda x:x['time'],reverse=True)
    if not s and app_sessions and not q.get('empty'):s=app_sessions[0]
    history=[x['path'] for x in app_sessions[:15]]
    overrides=load_settings().get('limits') or {}
    rep=harness.report(app,s['id'] if s else '',s.get('path','') if s else '',s.get('cwd','') if s else '',history,overrides)
    rep['session']=s or dict(id='',app=app,title='Без активного чата (только конфиг на диске)',time=0,cwd='')
    rep['hash']=hashlib.sha1(json.dumps(rep,ensure_ascii=False,sort_keys=True).encode('utf-8')).hexdigest()[:16]
    return rep

def safe_write(p,raw,text_val,tag):
    if p.suffix=='.json':json.loads(text_val)
    if p.suffix=='.toml':tomllib.loads(text_val)
    if b'\r\n' in raw:text_val=text_val.replace('\r\n','\n').replace('\n','\r\n')
    data=text_val.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
    version=hashlib.sha256(raw).hexdigest()
    backup=APPDATA/'Backups'/tag
    backup.mkdir(parents=True,exist_ok=True)
    (backup/version[:16]).write_bytes(raw)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as tmp:tmp.write(data)
    try:
        if p.read_bytes()!=raw:raise ValueError('Файл изменился на диске во время сохранения. Откройте заново.')
        os.replace(tmp.name,p)
    finally:Path(tmp.name).unlink(missing_ok=True)
    return hashlib.sha256(data).hexdigest()

def fileop(q):
    if q['key'] not in FILES:raise ValueError('Файл устарел, обновите экран')
    p,edit=FILES[q['key']]
    if p.is_symlink() or p.resolve()!=p.absolute() or p.stat().st_size>2000000 or p.stat().st_nlink!=1:
        raise ValueError('Файл недоступен для безопасного просмотра')
    raw=p.read_bytes()
    version=hashlib.sha256(raw).hexdigest()
    if q['op']=='save':
        if not edit or q.get('version')!=version:raise ValueError('Файл изменился или доступен только для чтения.')
        return dict(version=safe_write(p,raw,q['text'],q['key']))
    return dict(text=raw.decode('utf-8-sig',errors='replace'),version=version,editable=edit,path=str(p))

def toggle_codex(q):
    p=C/'config.toml'
    if not p.is_file() or p.is_symlink() or p.resolve()!=p.absolute():raise ValueError('config.toml не найден')
    raw=p.read_bytes();src=raw.decode('utf-8-sig')
    kind=q.get('kind');target=q.get('target','');want=bool(q.get('enabled'))
    val='true' if want else 'false'
    headers=[f'[plugins."{target}"]'] if kind=='plugin' else [f'[mcp_servers.{target}]',f'[mcp_servers."{target}"]']
    pos=-1;hdr=''
    for h in headers:
        pos=src.find(h)
        if pos>=0:hdr=h;break
    if pos<0:raise ValueError(f'Секция {headers[0]} не найдена в config.toml')
    line_end=src.find('\n',pos)
    ins=line_end+1 if line_end>=0 else len(src)
    next_sec=re.search(r'(?m)^\[',src[ins:])
    sec_end=(ins+next_sec.start()) if next_sec else len(src)
    body=src[ins:sec_end]
    if re.search(r'(?m)^\s*enabled\s*=\s*(?:true|false)\b',body):
        new_body=re.sub(r'(?m)^(\s*enabled\s*=\s*)(?:true|false)\b',rf'\g<1>{val}',body,count=1)
    else:
        nl='\r\n' if '\r\n' in src else '\n'
        new_body=(nl if line_end<0 else '')+f'enabled = {val}{nl}'+body
    updated=src[:ins]+new_body+src[sec_end:]
    parsed_toml=tomllib.loads(updated)
    actual=(parsed_toml.get('plugins',{}).get(target,{}) if kind=='plugin' else parsed_toml.get('mcp_servers',{}).get(target,{})).get('enabled')
    if actual is not want:raise ValueError('Проверка TOML не прошла, файл не изменён')
    safe_write(p,raw,updated,'codex-config')
    return inspect_target(dict(id=q.get('id',''),app='Codex'))

def set_limit(q):
    model=str(q.get('model') or '').strip()
    limit=int(q.get('limit') or 0)
    if not model:raise ValueError('Модель не определена')
    st=load_settings();lims=st.setdefault('limits',{})
    if limit<=0:lims.pop(model,None)
    else:lims[model]=max(4000,min(10_000_000,limit))
    save_settings(st)
    return inspect_target(q)

def reveal(q):
    p=Path(str(q.get('path') or ''))
    if not local_ok(p):raise ValueError('Путь не найден на диске')
    args=['explorer.exe','/select,'+str(p)] if p.is_file() else ['explorer.exe',str(p)]
    subprocess.Popen(args)
    return dict(ok=True)

def poll(q):
    saved=FILES.copy()
    res=list_sessions(include_icons=False)
    if q.get('overview'):
        snap=inspect_target(q)
        saved.update(FILES);FILES.clear();FILES.update(saved)
        if q.get('hash') and snap.get('hash')==q.get('hash'):
            res['unchanged']=True
        else:
            res['snapshot']=snap
    return res

OPS={'list':lambda q:list_sessions(),'poll':poll,'inspect':inspect_target,'read':fileop,'save':fileop,'toggle':toggle_codex,'set_limit':set_limit,'reveal':reveal}

if __name__=='__main__':
    for line in sys.stdin:
        if not line.strip():continue
        q={}
        try:
            q=json.loads(line)
            fn=OPS.get(q.get('op'))
            if not fn:raise ValueError('Неизвестная команда')
            print(json.dumps(dict(seq=q.get('seq'),result=fn(q)),ensure_ascii=False),flush=True)
        except Exception as e:
            print(json.dumps(dict(seq=q.get('seq'),error=str(e)[:300]),ensure_ascii=False),flush=True)
