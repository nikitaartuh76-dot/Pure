"""Read-only inspection of Codex, Antigravity, and Claude Code harnesses and sessions."""
import hashlib,json,os,re,tomllib
from collections import Counter
from pathlib import Path
from ru_desc import describe
from icon_resolver import find_local_icon,resolve_remote_icon

H=Path.home()
C=Path(os.environ['CODEX_HOME']) if os.environ.get('CODEX_HOME') else H/'.codex'
G=Path(os.environ['GEMINI_CONFIG_DIR']) if os.environ.get('GEMINI_CONFIG_DIR') else H/'.gemini'/'config'
A=H/'.gemini'/'antigravity'
L=Path(os.environ['CLAUDE_CONFIG_DIR']) if os.environ.get('CLAUDE_CONFIG_DIR') else H/'.claude'
CYR=re.compile('[а-яА-ЯёЁ]')
RESERVED_WIN={'con','prn','aux','nul','com1','com2','com3','com4','com5','com6','com7','com8','com9','lpt1','lpt2','lpt3','lpt4','lpt5','lpt6','lpt7','lpt8','lpt9'}
READONLY_NAMES={'config.json','plugin.json','installed_plugins.json','mcp_config.json','hooks.json'}
EDITABLE_EXTS={'.md','.txt','.json','.toml','.py','.js','.ts','.tsx','.jsx','.cs','.html','.css','.ps1','.sh','.yml','.yaml','.xml','.sql'}
SECRET=re.compile(r'(?i)(bearer\s+|basic\s+|["\']?[A-Za-z0-9_.-]*(?:password|passwd|api[_-]?key|secret|access[_-]?token|auth[_-]?token|refresh[_-]?token|session[_-]?token|csrf[_-]?token|bearer[_-]?token|oauth[_-]?token|github[_-]?token|private[_-]?key)[A-Za-z0-9_.-]*["\']?\s*[:=]\s*["\']?)[^\s"\',;\}]+')
URL_CRED=re.compile(r'(?i)([a-z][a-z0-9+.-]*://[^/\s:@]+:)([^/\s@]+)(@)')
RAW_SECRET=re.compile(r'\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{16,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[baprs]-[0-9A-Za-z-]{10,}|hf_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,})')
PEM_BLOCK=re.compile(r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----')
SKILLREF=re.compile(r'([^\\/\s"\'`(]+)[\\/]+SKILL\.md',re.I)
FILE_READ_RE=re.compile(r"""(?i)([A-Za-z]:[\\/][^"'`\r\n;|*?<>]+?\.md)\b""")
# shortcut: fallback context window when a harness log omits its limit; user can override per model.
LIMITS=[('claude',200000),('gemini',512000),('gpt',400000),('codex',400000),('o1',200000),('o3',200000),('o4',200000)]
FILES={}
TEXT_CACHE={}
CACHE={}

def as_dict(x):return x if isinstance(x,dict) else {}
def as_list(x):return x if isinstance(x,list) else []
def as_int(x):
    if isinstance(x,bool):return 0
    if isinstance(x,(int,float)):return int(x)
    return 0
def first_line(s,default=''):
    ls=str(s or '').strip().splitlines()
    return ls[0] if ls else default
def norm(name):return re.sub(r'[^a-z0-9]','',str(name or '').lower().split(':')[-1].replace('mcp__',''))

def safe_stat(p):
    try:
        fp=Path(p)
        if fp.stem.lower() in RESERVED_WIN:return None
        return fp.stat()
    except (OSError,ValueError):return None

def safe_is_file(p):
    try:
        fp=Path(p)
        if fp.stem.lower() in RESERVED_WIN:return False
        return fp.is_file()
    except (OSError,ValueError):return False

def canon(p):
    try:return os.path.normcase(str(Path(p).resolve()))
    except (OSError,ValueError):return os.path.normcase(str(p))

def clean(t,n=60000):
    s=str(t or '')
    s=PEM_BLOCK.sub('•••• [PRIVATE KEY] ••••',s)
    s=URL_CRED.sub(r'\1••••\3',s)
    s=SECRET.sub(r'\1••••',s)
    s=RAW_SECRET.sub('••••',s)
    return s[:n]

def tok(s):
    s=str(s or '');return round((len(s)+len(CYR.findall(s)))/3.6) if s else 0

def read(p):
    st=safe_stat(p)
    if not st or st.st_size>2_000_000:return ''
    k=str(p);sig=(st.st_mtime_ns,st.st_size)
    hit=TEXT_CACHE.get(k)
    if hit and hit[0]==sig:return hit[1]
    try:val=Path(p).read_text(encoding='utf-8-sig',errors='replace')
    except OSError:return ''
    if len(TEXT_CACHE)>=256:
        for old in list(TEXT_CACHE)[:128]:TEXT_CACHE.pop(old,None)
    TEXT_CACHE[k]=(sig,val);return val

def jload(p):
    try:
        val=json.loads(read(p) or '{}')
        return val if isinstance(val,dict) else {}
    except ValueError:return {}

def tload(p):
    try:
        val=tomllib.loads(read(p))
        return val if isinstance(val,dict) else {}
    except (tomllib.TOMLDecodeError,ValueError):return {}

def jsonl(p):
    try:f=open(p,encoding='utf-8-sig',errors='replace')
    except OSError:return
    with f:
        for line in f:
            try:
                obj=json.loads(line)
                if isinstance(obj,dict):yield obj
            except ValueError:pass

def text(parts):
    if isinstance(parts,str):return parts
    if not isinstance(parts,list):return ''
    out=[]
    for p in parts:
        if isinstance(p,dict) and str(p.get('type') or '').lower() in ('text','input_text','output_text'):
            v=p.get('text')
            if isinstance(v,str):out.append(v)
    return '\n'.join(out)

def reg(p,editable=True):
    try:
        fp=Path(p)
        if fp.is_symlink() or not safe_is_file(fp):return ''
        rp=fp.resolve()
        if str(rp).startswith('\\\\') or rp.stem.lower() in RESERVED_WIN:return ''
        cp=os.path.normcase(str(rp))
    except (OSError,ValueError):return ''
    key=hashlib.sha256(cp.encode('utf-8')).hexdigest()[:16]
    if key in FILES:
        editable=bool(editable) and bool(FILES[key][1])
    elif len(FILES)>=1024:
        for old in list(FILES)[:256]:FILES.pop(old,None)
    FILES[key]=(rp,bool(editable));return key

def _unquote(v):
    if len(v)>=2 and v[0]==v[-1] and v[0] in ('"',"'"):return v[1:-1]
    return v

def front(t):
    m=re.match(r'\s*---\s*\r?\n(.*?)\r?\n---',str(t or ''),re.S)
    if not m:return None
    out,key={},None
    for line in m.group(1).splitlines():
        if line[:1] in (' ','\t'):
            if key and not re.match(r'\s+[\w-]+\s*:',line):
                out[key]=(out[key]+' '+line.strip()).strip()
            continue
        kv=re.match(r'([\w-]+):\s*(.*)$',line)
        if kv:
            key,v=kv.groups();v=v.strip()
            out[key]='' if v in ('>','|','>-','|-') else _unquote(v)
    return out

def find_logo(d,meta=None,name='',url=''):
    local=find_local_icon(d,meta)
    if local:return local
    m=as_dict(meta)
    hp=m.get('homepage') or m.get('url') or ''
    return resolve_remote_icon(name or (Path(d).name if d else ''),url=url,homepage=hp)

def item(kind,name,path='',**kw):
    d=dict(kind=kind,name=str(name or ''),path=str(path) if path else '',desc='',scope='',state='on',tokens=0,size=0,here=0,recent=0,plugin='',key='',config='',logo='')
    d.update(kw)
    d['desc']=describe(kind,d['name'],d.get('desc',''),d.get('scope',''))
    return d

def rule(p,scope,plugin='',logo='',rule_scope='global'):
    t=read(p)
    return item('rule',p.name if p.name!='SKILL.md' else p.parent.name,p,scope=scope,plugin=plugin,ruleScope=rule_scope,tokens=tok(t),size=tok(t),key=reg(p,True),text=t,logo=logo)

def skill_file(p,scope,plugin='',listed=False,logo=''):
    t=read(p);fm=front(t) or {}
    name=fm.get('name') or p.parent.name;desc=fm.get('description','')
    manual=str(fm.get('disable-model-invocation','')).lower()=='true'
    state='manual' if manual else 'on' if listed else 'broken' if not fm.get('name') or not desc else 'on'
    sk_logo=find_local_icon(p.parent,fm) or logo or resolve_remote_icon(name)
    return item('skill',name,p,desc=desc,scope=scope,plugin=plugin,state=state,tokens=tok(f'- {name}: {desc} (file: {p})') if state=='on' else 0,size=tok(t),key=reg(p,True),dir=p.parent.name,logo=sk_logo)

def mcp_item(name,conf,plugin,on,cfgkey='',logo=''):
    conf=as_dict(conf)
    url=str(conf.get('serverUrl') or conf.get('url') or '')
    args=as_list(conf.get('args'))
    cmd=url or ' '.join([str(conf.get('command') or '')]+[str(a) for a in args])
    mlogo=logo or resolve_remote_icon(name,url=url)
    return item('mcp',name,desc=clean(cmd.strip(),240),plugin=plugin,scope='Плагин '+plugin if plugin else 'Ваш конфиг',
                state='on' if on and not conf.get('disabled') and conf.get('enabled',True) else 'off',config=cfgkey,tools=[],logo=mlogo)

def project(cwd,names,subs,rules,skills,hooks=None):
    try:base=Path(cwd) if cwd else None
    except (TypeError,ValueError):return
    if not base or not base.is_absolute() or not safe_stat(base):return
    seen_r={canon(r['path']) for r in rules if r.get('path')}
    seen_s={canon(s['path']) for s in skills if s.get('path')}
    seen_h={canon(h['path']) for h in (hooks or []) if h.get('path')}
    for b in [base,*base.parents]:
        if b==H or b==b.parent:break
        for n in names:
            p=b/n
            if safe_is_file(p) and canon(p) not in seen_r:
                seen_r.add(canon(p));rules.append(rule(p,'Проект · '+b.name,rule_scope='project'))
        for s in subs:
            for p in sorted((b/s/'rules').glob('*.md')) if (b/s/'rules').is_dir() else []:
                if safe_is_file(p) and canon(p) not in seen_r:
                    seen_r.add(canon(p));rules.append(rule(p,'Проект · '+b.name,rule_scope='project'))
            for p in sorted((b/s/'skills').glob('*/SKILL.md')) if (b/s/'skills').is_dir() else []:
                if safe_is_file(p) and canon(p) not in seen_s:
                    seen_s.add(canon(p));skills.append(skill_file(p,'Проект · '+b.name))
            if hooks is not None:
                hj=b/s/'hooks.json'
                if safe_is_file(hj) and canon(hj) not in seen_h:
                    seen_h.add(canon(hj));hooks.append(item('hook','hooks.json',hj,scope='Проект · '+b.name,key=reg(hj,True),size=tok(read(hj))))
                if (b/s/'hooks').is_dir():
                    for p in sorted((b/s/'hooks').glob('*')):
                        if safe_is_file(p) and p.suffix.lower() in ('.json','.py','.js','.ts','.sh','.ps1','.cmd') and canon(p) not in seen_h:
                            seen_h.add(canon(p));hooks.append(item('hook',p.name,p,scope='Проект · '+b.name,key=reg(p,True),size=tok(read(p))))
        if (b/'.git').exists():break

# ---------------- Inventories ----------------

def agy_inventory(cwd,seen=None):
    cfg=as_dict(jload(G/'config.json').get('plugins'));ck=reg(G/'config.json',False)
    rules,skills,plugins,mcp,hooks=[],[],[],[],[]
    if safe_is_file(G/'GEMINI.md'):rules.append(rule(G/'GEMINI.md','Глобальное (ваше)'))
    for p in sorted((A/'builtin'/'skills').glob('*/SKILL.md')) if (A/'builtin'/'skills').is_dir() else []:skills.append(skill_file(p,'Встроен в Antigravity'))
    for root,scope in [(G/'skills','Глобальный'),(H/'.agents'/'skills','Общий ~/.agents')]:
        for p in sorted(root.glob('*/SKILL.md')) if root.is_dir() else []:skills.append(skill_file(p,scope))
    dirs=([(d,True) for d in sorted((A/'builtin'/'plugins').glob('*')) if d.is_dir()] if (A/'builtin'/'plugins').is_dir() else [])+([(d,False) for d in sorted((G/'plugins').glob('*')) if d.is_dir()] if (G/'plugins').is_dir() else [])
    tooldirs={d.name:d for d in (A/'mcp').glob('*') if d.is_dir()} if (A/'mcp').is_dir() else {}
    for d,builtin in dirs:
        meta=jload(d/'plugin.json');name=str(meta.get('name') or d.name)
        logo=find_logo(d,meta,name=name)
        pstate=as_dict(cfg.get(d.name))
        on=not pstate.get('disabled',False) and pstate.get('enabled',True)
        scope='Плагин '+name
        ps=[skill_file(p,scope,name,logo=logo) for p in sorted(d.glob('skills/*/SKILL.md'))]
        pr=[rule(p,scope,name,logo=logo,rule_scope='plugin') for p in sorted(d.glob('rules/*.md'))]
        servers=as_dict(jload(d/'mcp_config.json').get('mcpServers'))
        hj=d/'hooks'/'hooks.json'
        hook_jsons=sorted(d.glob('hooks/*-hooks.json'))
        ph=[hj] if safe_is_file(hj) else hook_jsons if hook_jsons else [p for p in d.glob('hooks/*') if safe_is_file(p) and p.suffix.lower() in ('.py','.ps1','.sh','.cmd','.js')]
        for x in ps+pr:
            if not on:x['state']='off'
        skills+=ps;rules+=pr
        names=[]
        for s,conf in servers.items():
            m=mcp_item(s,conf,name,on,'',logo=logo);m['full']=f'{d.name}_{s}';m['key']=reg(d/'mcp_config.json',False)
            td=tooldirs.get(f'{d.name}_{s}') or tooldirs.get(s)
            if td:m['tools']=sorted(f.stem for f in td.glob('*.json'));m['tokens']=tok(s+' '.join(m['tools']))+10
            mcp.append(m);names.append(s)
        for p in ph:hooks.append(item('hook',p.name,p,scope=scope,plugin=name,key=reg(p,False),state='on' if on else 'off',size=tok(read(p)),logo=logo))
        plugins.append(item('plugin',str(meta.get('displayName') or name),d,id=name,dir=d.name,desc=str(meta.get('description') or ''),scope='Встроен' if builtin else str(meta.get('version') or ''),state='on' if on else 'off',config=ck,
            key=reg(d/'plugin.json',False),parts=dict(skills=len(ps),mcp=len(servers),rules=len(pr),hooks=len(ph)),servers=names,logo=logo))
    gk=reg(G/'mcp_config.json',True)
    for s,conf in as_dict(jload(G/'mcp_config.json').get('mcpServers')).items():
        m=mcp_item(s,conf,'',True,gk);m['key']=gk;td=tooldirs.get(s)
        if td:m['tools']=sorted(f.stem for f in td.glob('*.json'));m['tokens']=tok(s+' '.join(m['tools']))+10
        mcp.append(m)
    project(cwd,['GEMINI.md','AGENTS.md'],['.agents','.agent'],rules,skills,hooks)
    return dict(rules=rules,skills=skills,plugins=plugins,mcp=mcp,hooks=hooks)

def codex_plugin_dir(name,market):
    base=C/'plugins'/'cache'/market/name
    if not base.is_dir():return None
    vers=[]
    for d in base.glob('*'):
        st=safe_stat(d)
        if st and d.is_dir():vers.append((st.st_mtime,d))
    vers.sort(key=lambda x:x[0])
    return vers[-1][1] if vers else None

def codex_inventory(cwd,seen):
    conf=tload(C/'config.toml');ck=reg(C/'config.toml',True)
    rules=[rule(p,'Глобальное (ваше)') for p in (C/'AGENTS.md',C/'AGENTS.override.md') if safe_is_file(p)]
    plug_logos={};plugins_raw=[]
    for key,v in as_dict(conf.get('plugins')).items():
        name,_,market=str(key).partition('@');d=codex_plugin_dir(name,market)
        meta=jload(d/'.codex-plugin'/'plugin.json') if d else {}
        logo=find_logo(d,meta,name=name);plug_logos[name]=logo
        on=v.get('enabled',True) if isinstance(v,dict) else True
        plugins_raw.append((key,name,market,d,meta,logo,on))
    skills=[]
    if seen and seen.get('skills'):
        shared_root=H/'.agents'
        for name,path in seen['skills']:
            p=Path(path)
            m=re.search(r'plugins[\\/]cache[\\/][^\\/]+[\\/]([^\\/]+)',str(p))
            plugin=name.split(':')[0] if ':' in name else m.group(1) if m else ''
            try:in_shared=p.resolve().is_relative_to(shared_root.resolve())
            except (OSError,ValueError):in_shared=False
            scope='Плагин '+plugin if plugin else 'Системный Codex' if '.system' in p.parts else 'Общий ~/.agents' if in_shared else 'Глобальный'
            it=skill_file(p,scope,plugin,True,logo=plug_logos.get(plugin,'')) if safe_is_file(p) else item('skill',name,p,state='broken',desc='Файл SKILL.md не найден на диске.',scope=scope)
            it['name']=name;it['tokens']=tok(f'- {name}: {it["desc"]} (file: {path})') if it['state']=='on' else 0;skills.append(it)
    else:
        for root,scope in [(C/'skills','Глобальный'),(H/'.agents'/'skills','Общий ~/.agents'),(C/'skills'/'.system','Системный Codex')]:
            for p in sorted(root.glob('*/SKILL.md')) if root.is_dir() else []:skills.append(skill_file(p,scope,listed=True))
    plugins=[]
    hook_state=as_dict(as_dict(conf.get('hooks')).get('state'))
    for key,name,market,d,meta,logo,on in plugins_raw:
        if not (seen and seen.get('skills')) and d:
            ps=[skill_file(p,'Плагин '+name,name,listed=on,logo=logo) for p in sorted(d.glob('skills/*/SKILL.md'))]
            for x in ps:
                if not on:x['state']='off'
            skills+=ps
        own=[s for s in skills if s['plugin']==name]
        if not on:
            for x in own:x['state']='off'
        hookn=sum(1 for h in hook_state if str(h).startswith(str(key)+':'))
        iface=as_dict(meta.get('interface'))
        plugins.append(item('plugin',str(iface.get('displayName') or meta.get('name') or name),d or '',id=name,tomlKey=str(key),
            desc=str(meta.get('description') or iface.get('shortDescription') or ''),scope=market,state='on' if on else 'off',config=ck,
            key=reg(d/'.codex-plugin'/'plugin.json',False) if d and safe_is_file(d/'.codex-plugin'/'plugin.json') else ck,
            parts=dict(skills=len(own),mcp=0,rules=0,hooks=hookn),servers=[],logo=logo))
    mcp=[]
    for s,c in as_dict(conf.get('mcp_servers')).items():
        cd=as_dict(c);cmd_s=str(cd.get('command') or '')
        builtin='OpenAI.Codex' in cmd_s or 'cua_node' in cmd_s
        m=mcp_item(s,cd,'',True,'' if builtin else ck)
        if builtin:m['scope']='Встроен в Codex'
        else:m['key']=ck
        mcp.append(m)
    for ns,(desc,chars) in (seen.get('namespaces') or {}).items() if seen else []:
        n=norm(ns)
        hit=next((m for m in mcp if norm(m['name'])==n),None)
        if hit:hit['tokens']=max(hit['tokens'],tok(chars) if isinstance(chars,str) else 0);continue
        mcp.append(item('mcp',ns.replace('mcp__',''),desc=clean(desc,300),scope='Встроен в Codex',tokens=tok(chars) if isinstance(chars,str) else 0,tools=[]))
    hooks=[]
    for h in hook_state:
        plug,_,rest=str(h).partition(':');f,_,ev=rest.partition(':')
        name,_,market=plug.partition('@');d=codex_plugin_dir(name,market)
        p=None
        if d and f:
            try:
                cand=(d/f).resolve()
                if cand.is_relative_to(d.resolve()) and safe_is_file(cand):p=cand
            except (OSError,ValueError):pass
        hooks.append(item('hook',ev.split(':')[0] or rest,p or '',scope='Плагин '+name,plugin=name,key=reg(p,False) if p else '',desc=f,size=tok(read(p)) if p else 0,logo=plug_logos.get(name,'')))
    if safe_is_file(C/'hooks.json'):hooks.append(item('hook','hooks.json',C/'hooks.json',scope='Глобальный',key=reg(C/'hooks.json',True),size=tok(read(C/'hooks.json'))))
    project(cwd,['AGENTS.md','AGENTS.override.md'],['.codex','.agents'],rules,skills,hooks)
    return dict(rules=rules,skills=skills,plugins=plugins,mcp=mcp,hooks=hooks)

def claude_inventory(cwd,seen=None):
    settings=jload(L/'settings.json');sk=reg(L/'settings.json',True)
    rules=[rule(p,'Глобальное (ваше)') for p in (L/'CLAUDE.md',) if safe_is_file(p)]
    skills=[skill_file(p,'Глобальный') for p in sorted((L/'skills').glob('*/SKILL.md'))] if (L/'skills').is_dir() else []
    plugins,mcp,hooks=[],[],[]
    enabled=as_dict(settings.get('enabledPlugins'))
    for key,inst in as_dict(jload(L/'plugins'/'installed_plugins.json').get('plugins')).items():
        name=str(key).split('@')[0]
        entry=as_dict(inst[0] if isinstance(inst,list) and inst else inst)
        raw_path=str(entry.get('installPath') or '').strip()
        d=Path(raw_path) if raw_path else None
        on=bool(enabled.get(key,True));logo=find_logo(d,name=name) if d else ''
        ps=[skill_file(p,'Плагин '+name,name,logo=logo) for p in sorted(d.glob('skills/*/SKILL.md'))] if d and d.is_dir() else []
        for x in ps:x['state']=x['state'] if on else 'off'
        skills+=ps
        servers=as_dict(jload(d/'.mcp.json').get('mcpServers')) if d and d.is_dir() else {}
        for s,c in servers.items():mcp.append(mcp_item(s,c,name,on,sk,logo=logo))
        plugins.append(item('plugin',name,d or '',id=name,state='on' if on else 'off',config=sk,parts=dict(skills=len(ps),mcp=len(servers),rules=0,hooks=0),servers=list(servers),logo=logo))
    cj=H/'.claude.json';data=jload(cj);ck=reg(cj,True)
    seen_mcp={norm(m['name']) for m in mcp}
    def add_mcp(src,cfgk):
        for s,c in as_dict(src).items():
            if norm(s) not in seen_mcp:seen_mcp.add(norm(s));mcp.append(mcp_item(s,c,'',True,cfgk))
    add_mcp(data.get('mcpServers'),ck)
    if cwd:
        ncwd=os.path.normcase(os.path.normpath(str(cwd)))
        for pk,pv in as_dict(data.get('projects')).items():
            if os.path.normcase(os.path.normpath(str(pk)))==ncwd:add_mcp(as_dict(pv).get('mcpServers'),ck)
        if safe_is_file(Path(cwd)/'.mcp.json'):add_mcp(jload(Path(cwd)/'.mcp.json').get('mcpServers'),reg(Path(cwd)/'.mcp.json',True))
    for ev in as_dict(settings.get('hooks')):hooks.append(item('hook',ev,L/'settings.json',scope='Глобальный',key=sk))
    project(cwd,['CLAUDE.md','CLAUDE.local.md'],['.claude'],rules,skills,hooks)
    return dict(rules=rules,skills=skills,plugins=plugins,mcp=mcp,hooks=hooks)

# ---------------- Session Parsers ----------------

def blank():
    return dict(messages=[],model='',cwd='',used=None,cached=None,limit=None,first=None,quotas={},
                blocks={},skills=[],namespaces={},usedSkills=Counter(),usedMcp=Counter(),compactions=0)

def ensure_msg(s,ts=''):
    if not s['messages']:s['messages'].append(dict(text='',time=ts,ctxAfter=None,calls=[]))
    return s['messages'][-1]

def resolve_call_file(s,path):
    if not path:return '',''
    try:
        p=Path(str(path))
        if not p.is_absolute() and s.get('cwd'):p=Path(s['cwd'])/p
        if not safe_is_file(p):return '',str(path)
        editable=p.suffix.lower() in EDITABLE_EXTS and p.name.lower() not in READONLY_NAMES
        return reg(p,editable),str(p)
    except (OSError,ValueError):return '',str(path)

def add_call(s,kind,name,sub='',tokens=0,detail='',ok=True,time='',path=''):
    m=ensure_msg(s,time)
    fk,fp=resolve_call_file(s,path)
    c=dict(kind=kind,name=clean(name,140),sub=clean(sub,160),tokens=max(0,as_int(tokens)),detail=clean(detail,16000),ok=bool(ok),time=str(time or ''),fileKey=fk,filePath=fp,logo='')
    m['calls'].append(c);return c

CODEX_SKIP=('<command_sessions>','<turn_aborted','<system_notification','<subagent_notification')
CODEX_LABELS=[
    ('You are Codex','Системные инструкции Codex'),('## Memory','Память Codex (memories)'),
    ('<app-context>','Контекст приложения Codex'),('<skills_instructions>','Каталог скиллов'),
    ('<permissions','Разрешения и песочница'),('<tools>','Каталог отложенных инструментов'),
    ('<multi_agent_role>','Роль в команде агентов'),('<multi_agent_mode>','Режим субагентов'),
    ('<collaboration_mode>','Режим работы'),('<personality','Личность'),
    ('# AGENTS.md instructions','AGENTS.md (ваши инструкции)'),
    ('<environment_context>','Окружение (папка, оболочка, дата)'),('<user_instructions>','Инструкции пользователя')
]
def codex_label(t,role):
    st=t.lstrip()
    for pre,label in CODEX_LABELS:
        if st.startswith(pre):
            if pre=='# AGENTS.md instructions':
                m=re.match(r'# AGENTS\.md instructions for (.+)',st)
                if m:return 'AGENTS.md · '+Path(m.group(1).strip()).name
            return label
    if '### Older Memory' in st[:800]:return 'Память: старые темы'
    if role=='developer':
        head=next((l.strip('# ').strip() for l in st.splitlines() if l.strip()),'Инструкции')
        return 'Инструкции: '+head[:40]
    return None

def codex_session(path):
    s=blank();roots={};seen_skills=set();call_map={};mcp_seen_ids=set()
    for a in jsonl(path):
        t=a.get('type');p=as_dict(a.get('payload'));k=p.get('type');ts=str(a.get('timestamp') or '')
        if t in ('session_meta','turn_context'):
            if isinstance(p.get('cwd'),str) and p['cwd']:s['cwd']=p['cwd']
            if isinstance(p.get('model'),str) and p['model']:s['model']=p['model']
        if t=='compacted' or k=='context_compacted':
            s['compactions']+=1
            msg_c=str(p.get('message') or 'Codex сжал ранние сообщения.')
            add_call(s,'compact','Сжатие контекста','История заменена сводкой',tok(msg_c),msg_c,True,ts)
        if t=='event_msg':
            if k=='task_started' and as_int(p.get('model_context_window')):s['limit']=as_int(p.get('model_context_window'))
            elif k=='token_count':
                info=as_dict(p.get('info'));last=as_dict(info.get('last_token_usage'))
                if as_int(info.get('model_context_window')):s['limit']=as_int(info.get('model_context_window'))
                inp=as_int(last.get('input_tokens'))
                if inp:
                    s['used']=inp;s['cached']=as_int(last.get('cached_input_tokens')) if last.get('cached_input_tokens') is not None else None
                    s['first']=s['first'] or inp
                    if s['messages']:s['messages'][-1]['ctxAfter']=inp
                rates=as_dict(p.get('rate_limits'))
                if rates.get('limit_id') in (None,'codex'):
                    for qk in ('primary','secondary'):
                        r=as_dict(rates.get(qk))
                        if isinstance(r.get('used_percent'),(int,float)):s['quotas'][qk]={x:r.get(x) for x in ('used_percent','window_minutes','resets_at')}
            elif k in ('hook_started','hook_completed'):
                add_call(s,'hook',str(p.get('name') or 'Хук'),'Событие хука · '+str(p.get('status') or k),0,json.dumps(p,ensure_ascii=False,indent=2),True,ts)
            elif k=='item_completed':
                i=as_dict(p.get('item'));typ=i.get('type');status=str(i.get('status') or '')
                bad=status in ('failed','declined','error') or i.get('exit_code') not in (0,None)
                if typ=='McpToolCall':
                    iid=i.get('id') if isinstance(i.get('id'),str) else ''
                    srv=str(i.get('server') or '');tool=str(i.get('tool') or '')
                    if iid and iid in call_map:
                        c=call_map[iid];c['kind']='mcp';c['name']=clean(f'{srv} · {tool}',140);c['sub']='Вызов MCP-сервера';c['ok']=c['ok'] and (not bad)
                        if iid not in mcp_seen_ids:mcp_seen_ids.add(iid);s['usedMcp'][norm(srv)]+=1
                    else:
                        if not iid or iid not in mcp_seen_ids:
                            if iid:mcp_seen_ids.add(iid)
                            s['usedMcp'][norm(srv)]+=1
                            if srv=='codex_apps' and tool:s['usedMcp'][norm(f'{srv}__{tool.split(".")[0]}')] += 1
                            add_call(s,'mcp',f'{srv} · {tool}','Вызов MCP-сервера',tok(i.get('arguments',''))+tok(i.get('result','')),json.dumps(i,ensure_ascii=False,indent=2),not bad,ts)
        if t!='response_item':continue
        if k=='additional_tools':
            for ns in as_list(p.get('tools')):
                if not isinstance(ns,dict):continue
                body=json.dumps(ns,ensure_ascii=False);name=str(ns.get('name') or '')
                s['blocks']['Инструменты: '+name]=dict(text=body,kind='tools')
                if name.startswith('mcp__'):s['namespaces'][name]=(str(ns.get('description') or ''),body)
        elif k=='hook_prompt':
            tx=text(p.get('content')) or json.dumps(p,ensure_ascii=False)
            add_call(s,'hook','Инъекция хука','Контекст добавлен хуком',tok(tx),tx,True,ts)
        elif k=='message' and p.get('role') in ('developer','user','system'):
            raw_parts=p.get('content')
            parts=[c['text'] for c in raw_parts if isinstance(c,dict) and str(c.get('type') or '').lower() in ('text','input_text','output_text') and isinstance(c.get('text'),str)] if isinstance(raw_parts,list) else ([raw_parts] if isinstance(raw_parts,str) else [])
            chunks=[]
            for tx in parts:
                if '<environment_context>' in tx and not tx.lstrip().startswith('<environment_context>'):
                    head,_,tail=tx.partition('<environment_context>')
                    chunks+=[head,'<environment_context>'+tail]
                else:chunks.append(tx)
            user_texts=[]
            for tx in chunks:
                st=tx.lstrip()
                if not st or st.startswith(CODEX_SKIP):continue
                label=codex_label(st,p['role'])
                if label:
                    kind='rules' if 'AGENTS' in label or 'пользователя' in label else 'skills' if 'скилл' in label else 'memory' if 'Память' in label else 'tools' if 'инструмент' in label.lower() else 'system'
                    if label=='Каталог скиллов' and label in s['blocks'] and 'Host skills update' in st:
                        s['blocks'][label]['text']+='\n\n'+tx
                    else:s['blocks'][label]=dict(text=tx,kind=kind)
                    if label=='Каталог скиллов':
                        roots.update(re.findall(r'`(r\d+)`\s*=\s*`([^`]+)`',tx))
                        for n,f in re.findall(r'(?m)^- ([^:\n]+(?::[^:\n(]+)?): .*?\(file: ([^)]+)\)',tx):
                            full=re.sub(r'^(r\d+)',lambda m:roots.get(m.group(1),m.group(1)),f.strip())
                            if (n,full) not in seen_skills:seen_skills.add((n,full));s['skills'].append((n,full))
                    if label=='Каталог отложенных инструментов':
                        for n,d in re.findall(r'(?m)^- (mcp__[\w-]+): (.*)$',tx):s['namespaces'].setdefault(n,(d,d))
                elif p['role']=='user':
                    user_texts.append(tx)
            if user_texts:
                msg_txt=clean('\n'.join(user_texts).split('# My request:')[-1].strip(),4000)
                if msg_txt:s['messages'].append(dict(text=msg_txt,time=ts,ctxAfter=None,calls=[]))
        elif k in ('function_call','custom_tool_call'):
            name=str(p.get('name') or '');val=p.get('arguments') if p.get('arguments') is not None else p.get('input')
            cid=p.get('call_id') if isinstance(p.get('call_id'),str) else ''
            val_s=val if isinstance(val,str) else json.dumps(val or '',ensure_ascii=False)
            try:args=json.loads(val_s) if isinstance(val,str) else (val if isinstance(val,dict) else {})
            except ValueError:args={}
            args=as_dict(args)
            cmd_line=str(args.get('cmd') or args.get('command') or '')
            md_hits=[m for m in FILE_READ_RE.findall(val_s) if safe_is_file(m)]
            skill_hits=[] if name=='apply_patch' else list(dict.fromkeys(SKILLREF.findall(val_s)))
            if skill_hits:
                sn=skill_hits[0];s['usedSkills'][norm(sn)]+=1
                fp=next((m for m in md_hits if m.lower().endswith('skill.md')),'')
                c=add_call(s,'skill',sn,'Чтение инструкции скилла (SKILL.md)',tok(val_s),val_s,True,ts,fp)
            elif name.startswith('mcp__'):
                parts_m=name.split('__');srv=parts_m[1] if len(parts_m)>1 else name;tl=' · '.join(parts_m[2:]) or name
                if cid:mcp_seen_ids.add(cid)
                s['usedMcp'][norm(srv)]+=1
                c=add_call(s,'mcp',f'{srv} · {tl}','Вызов MCP-инструмента',tok(val_s),val_s,True,ts)
            elif name in ('spawn_agent','spawnAgent'):
                c=add_call(s,'agent',str(args.get('task_name') or 'Субагент'),'Запуск субагента',tok(val_s),str(args.get('message') or val_s),True,ts)
            elif name=='apply_patch':
                m_f=re.search(r'\*\*\* (?:Update|Add) File:\s*(.+)',val_s)
                fp=m_f.group(1).strip() if m_f else ''
                c=add_call(s,'file_edit',Path(fp).name if fp else 'Правка файла','Изменение файла (apply_patch)',tok(val_s),val_s,True,ts,fp)
            else:
                title=first_line(cmd_line,name or 'Инструмент')[:90]
                sub='Команда терминала' if cmd_line else f'Инструмент · {name or "exec"}'
                c=add_call(s,'cmd' if cmd_line else 'tool',title,sub,tok(val_s),cmd_line or val_s,True,ts,md_hits[0] if md_hits else '')
            if cid:call_map[cid]=c
        elif k in ('function_call_output','custom_tool_call_output'):
            cid=p.get('call_id') if isinstance(p.get('call_id'),str) else ''
            out=p.get('output') or ''
            out_s=out if isinstance(out,str) else json.dumps(out,ensure_ascii=False)
            if cid and cid in call_map:
                c=call_map[cid];c['tokens']+=tok(out_s)
                if re.search(r'(?:Process exited with code |Exit code: )(-?[1-9]\d*)',out_s[:300]):c['ok']=False
                c['detail']=clean(c['detail']+'\n\n── Результат ──\n'+out_s,16000)
        elif k=='web_search_call':
            q=str(as_dict(p.get('action')).get('query') or '')
            add_call(s,'search',q or 'Поиск в сети','Веб-поиск',tok(q),q,True,ts)
    return s

def agy_args(c):
    out={}
    for k,v in as_dict(c.get('args')).items():
        try:out[k]=json.loads(v) if isinstance(v,str) else v
        except ValueError:out[k]=v
    return out

def agy_session(path):
    s=blank();prev_ctx=None;pending=[]
    def settle(cur_ctx):
        nonlocal prev_ctx,pending
        real=[(c,w) for c,w in pending if c is not None]
        if prev_ctx is not None and cur_ctx is not None and real:
            delta=max(0,cur_ctx-prev_ctx)
            if delta>0:
                if len(real)==1:real[0][0]['tokens']=delta
                else:
                    tot=sum(max(1,w) for _,w in real)
                    for c,w in real:c['tokens']=round(delta*max(1,w)/tot)
        pending=[]
        if cur_ctx is not None:prev_ctx=cur_ctx

    gen_idx=0
    for a in jsonl(path):
        typ=a.get('type');ts=str(a.get('created_at') or '')
        if typ=='USER_INPUT':
            gen_idx=0;pending=[]
            c=str(a.get('content') or '');m=re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>',c,re.S)
            txt=clean((m.group(1) if m else c).strip(),4000)
            if txt:s['messages'].append(dict(text=txt,time=ts,ctxAfter=None,calls=[]))
        elif typ=='PLANNER_RESPONSE':
            if isinstance(a.get('model'),str) and a['model']:s['model']=a['model']
            u=as_int(a.get('input_tokens'))+as_int(a.get('cache_read_tokens'))
            settle(u if u else None)
            if u:
                s['used']=u;s['cached']=as_int(a.get('cache_read_tokens')) if a.get('cache_read_tokens') is not None else None
                s['first']=s['first'] or u
                if s['messages']:s['messages'][-1]['ctxAfter']=u
            gen_idx=0
            for tc in as_list(a.get('tool_calls')):
                if not isinstance(tc,dict):continue
                n=str(tc.get('name') or '');g=agy_args(tc)
                if n in ('update_focus','update_steps'):
                    pending.append([None,0]);continue
                raw_arg=json.dumps(g,ensure_ascii=False,indent=2);w=tok(raw_arg)
                fp=str(g.get('Path') or '')
                if n=='call_mcp_tool':
                    srv=str(g.get('ServerName') or '');tl=str(g.get('ToolName') or '')
                    s['usedMcp'][norm(srv)]+=1
                    c=add_call(s,'mcp',f'{srv} · {tl}','Вызов MCP-инструмента',w,raw_arg,True,ts)
                elif n in ('invoke_subagent','define_subagent'):
                    c=add_call(s,'agent',str(g.get('Role') or g.get('Name') or 'Субагент'),'Запуск субагента',w,str(g.get('Prompt') or raw_arg),True,ts)
                elif n=='read_file' and fp.lower().endswith('skill.md'):
                    sn=Path(fp).parent.name;s['usedSkills'][norm(sn)]+=1
                    c=add_call(s,'skill',sn,'Чтение инструкции скилла (SKILL.md)',w,fp,True,ts,fp)
                elif n=='read_file' and Path(fp).name.lower() in ('agents.md','gemini.md','claude.md'):
                    c=add_call(s,'rule',Path(fp).name,'Чтение файла инструкций',w,fp,True,ts,fp)
                elif n=='read_file':
                    p_obj=Path(fp) if fp else None
                    par=p_obj.parent.name if p_obj and p_obj.parent.name else ''
                    c=add_call(s,'file_read',p_obj.name if p_obj else 'Чтение файла','Чтение файла'+(f' · {par}' if par else ''),w,fp,True,ts,fp)
                elif n in ('edit_file','write_file'):
                    p_obj=Path(fp) if fp else None
                    c=add_call(s,'file_edit',p_obj.name if p_obj else n,'Изменение файла' if n=='edit_file' else 'Запись файла',w,raw_arg,True,ts,fp)
                elif n=='run_command':
                    cmd=str(g.get('CommandLine') or '')
                    hits=SKILLREF.findall(cmd)
                    if hits:s['usedSkills'][norm(hits[0])]+=1
                    c=add_call(s,'cmd',str(g.get('toolSummary') or first_line(cmd,'Команда')[:85]),'Команда терминала',w,cmd,True,ts)
                elif n=='search_web':
                    c=add_call(s,'search',str(g.get('query') or 'Поиск в интернете')[:90],'Поиск в интернете',w,raw_arg,True,ts)
                else:
                    c=add_call(s,'tool',(n or 'tool')+(' · '+Path(fp).name if fp else ''),'Инструмент харнесса',w,raw_arg,True,ts,fp)
                pending.append([c,w])
        elif typ=='GENERIC':
            body=str(a.get('content') or '')
            if gen_idx<len(pending):
                c,w=pending[gen_idx];gen_idx+=1
                if c is not None:
                    add_w=tok(body);pending[gen_idx-1][1]=w+add_w;c['tokens']+=add_w
                    if a.get('exit_code') not in (None,0) or a.get('status')=='ERROR':c['ok']=False
                    if body:c['detail']=clean(c['detail']+'\n\n── Результат ──\n'+body,16000)
        elif typ=='CHECKPOINT':
            s['compactions']+=1;body=str(a.get('content') or '')
            add_call(s,'compact','Сжатие контекста','История заменена краткой сводкой',tok(body),body,True,ts)
        elif typ=='ERROR_MESSAGE':
            body=str(a.get('error') or a.get('content') or '')
            add_call(s,'error','Ошибка выполнения','Системная ошибка шага',tok(body),body,False,ts)
    return s

def _claude_result_text(content):
    if isinstance(content,str):return content
    if isinstance(content,list):
        bits=[]
        for b in content:
            if not isinstance(b,dict):continue
            bt=str(b.get('type') or '')
            if bt=='text':bits.append(str(b.get('text') or ''))
            elif bt in ('image','document'):bits.append(f'[{bt}]')
            else:bits.append(json.dumps(b,ensure_ascii=False)[:600])
        return '\n'.join(bits)
    return str(content or '')[:4000]

def claude_session(path):
    s=blank();call_map={}
    for a in jsonl(path):
        if a.get('isSidechain'):continue
        if isinstance(a.get('cwd'),str) and a['cwd']:s['cwd']=a['cwd']
        msg=as_dict(a.get('message'));parts=msg.get('content');ts=str(a.get('timestamp') or '')
        if a.get('type')=='summary' or a.get('subtype')=='compact_boundary':
            s['compactions']+=1
            body=str(a.get('summary') or a.get('content') or 'История сжата')
            add_call(s,'compact','Сжатие контекста','История заменена сводкой',tok(body),body,True,ts)
            continue
        if a.get('type')=='user':
            has_tr=False
            if isinstance(parts,list):
                for x in parts:
                    if isinstance(x,dict) and x.get('type')=='tool_result':
                        has_tr=True;tid=x.get('tool_use_id')
                        if isinstance(tid,str) and tid in call_map:
                            c=call_map[tid];res_t=_claude_result_text(x.get('content'))
                            c['tokens']+=tok(res_t)
                            if x.get('is_error'):c['ok']=False
                            c['detail']=clean(c['detail']+'\n\n── Результат ──\n'+res_t,16000)
            if not a.get('isMeta') and not has_tr:
                tx=text(parts).strip()
                if tx and not tx.startswith(('<system-reminder>','<local-command-','<command-name>')):
                    s['messages'].append(dict(text=clean(tx,4000),time=ts,ctxAfter=None,calls=[]))
            continue
        if a.get('type')!='assistant':continue
        if isinstance(msg.get('model'),str) and msg['model']:s['model']=msg['model']
        u=as_dict(msg.get('usage'))
        total=sum(as_int(u.get(k)) for k in ('input_tokens','cache_read_input_tokens','cache_creation_input_tokens'))
        if total:
            s['used']=total;s['cached']=as_int(u.get('cache_read_input_tokens')) if u.get('cache_read_input_tokens') is not None else None
            s['first']=s['first'] or total
            if s['messages']:s['messages'][-1]['ctxAfter']=total
        for x in as_list(parts):
            if not isinstance(x,dict) or x.get('type')!='tool_use':continue
            n=str(x.get('name') or '');g=as_dict(x.get('input'));raw=json.dumps(g,ensure_ascii=False,indent=2);w=tok(raw)
            fp=str(g.get('file_path') or g.get('path') or '')
            if n=='Skill':
                sn=str(g.get('skill') or 'Скилл');s['usedSkills'][norm(sn)]+=1
                c=add_call(s,'skill',sn,'Вызов скилла',w,raw,True,ts)
            elif n.startswith('mcp__'):
                parts_m=n.split('__');srv=parts_m[1] if len(parts_m)>1 else n;s['usedMcp'][norm(srv)]+=1
                c=add_call(s,'mcp',n[5:].replace('__',' · '),'Вызов MCP-инструмента',w,raw,True,ts)
            elif n in ('Task','Agent'):c=add_call(s,'agent',str(g.get('description') or 'Субагент'),'Запуск субагента',w,str(g.get('prompt') or raw),True,ts)
            elif n=='Read' and fp.lower().endswith('skill.md'):
                sn=Path(fp).parent.name;s['usedSkills'][norm(sn)]+=1
                c=add_call(s,'skill',sn,'Чтение инструкции скилла (SKILL.md)',w,fp,True,ts,fp)
            elif n=='Read':c=add_call(s,'file_read',Path(fp).name if fp else 'Read','Чтение файла',w,fp or raw,True,ts,fp)
            elif n in ('Edit','Write','MultiEdit'):c=add_call(s,'file_edit',Path(fp).name if fp else n,'Изменение файла',w,raw,True,ts,fp)
            elif n=='Bash':c=add_call(s,'cmd',first_line(g.get('command'),'Команда')[:90],'Команда терминала',w,str(g.get('command') or raw),True,ts)
            elif n in ('WebSearch','WebFetch'):c=add_call(s,'search',str(g.get('query') or g.get('url') or n)[:90],'Веб-поиск',w,raw,True,ts)
            else:c=add_call(s,'tool',n or 'tool','Инструмент',w,raw,True,ts,fp)
            if isinstance(x.get('id'),str):call_map[x['id']]=c
    return s

PARSE={'Codex':codex_session,'Antigravity':agy_session,'Claude Code':claude_session}
INVENTORY={'Codex':codex_inventory,'Antigravity':agy_inventory,'Claude Code':claude_inventory}

def parsed(app,path):
    st=safe_stat(path)
    if not st:return blank()
    k=(app,str(path));sig=(st.st_mtime_ns,st.st_size)
    hit=CACHE.get(k)
    if hit and hit[0]==sig:return hit[1]
    s=PARSE[app](path)
    if len(CACHE)>=32:
        for old in list(CACHE)[:16]:CACHE.pop(old,None)
    CACHE[k]=(sig,s);return s

# ---------------- Report Assembly ----------------

def limit_for(model,s,overrides):
    m=str(model or '')
    if m in overrides:return overrides[m],False
    if s['limit']:return s['limit'],False
    ml=m.lower()
    return next((v for k,v in LIMITS if k in ml),200000),True

def session_instructions(app,s,inv):
    out=[]
    rules_on=[r for r in inv['rules'] if r['state']=='on']
    hooks_on=[h for h in inv['hooks'] if h['state']=='on']
    if app=='Codex' and s['blocks']:
        for name,b in s['blocks'].items():
            fk='';fp='';rs='system'
            if 'AGENTS.md' in name:
                matched=next((r for r in rules_on if r.get('scope','').endswith(name.split('·')[-1].strip())),None) if '·' in name else None
                if not matched and rules_on:matched=rules_on[0]
                if matched:fk=matched['key'];fp=matched['path'];rs=matched.get('ruleScope','global')
            out.append(dict(kind='rule' if b['kind']=='rules' else 'skill' if b['kind']=='skills' else 'memory' if b['kind']=='memory' else 'mcp' if b['kind']=='tools' else 'system',
                name=name,sub='Передано в контекст сессии',ruleScope=rs,tokens=tok(b['text']),exact=True,fileKey=fk,filePath=fp,text=clean(b['text'],50000)))
    else:
        for r in rules_on:
            out.append(dict(kind='rule',name=r['name'],sub=r['scope'],ruleScope=r.get('ruleScope','global'),tokens=r['tokens'],exact=False,fileKey=r['key'],filePath=r['path'],text=clean(r.get('text',''),50000),logo=r.get('logo','')))
        skills_on=[x for x in inv['skills'] if x['state']=='on']
        if skills_on:
            out.append(dict(kind='skill',name=f'Каталог скиллов ({len(skills_on)})',sub='Краткие описания всех доступных SKILL.md',
                tokens=sum(x['tokens'] for x in skills_on),exact=False,fileKey='',filePath='',
                text='\n'.join(f'- {x["name"]}: {x["desc"]}\n  {x["path"]}' for x in skills_on)))
        mcp_on=[m for m in inv['mcp'] if m['state']=='on']
        if mcp_on:
            out.append(dict(kind='mcp',name=f'MCP-инструменты ({len(mcp_on)})',sub='Схемы подключённых MCP-серверов',
                tokens=sum(m['tokens'] for m in mcp_on),exact=False,fileKey='',filePath='',
                text='\n\n'.join(f'# {m["name"]} ({m["scope"]})\n{m["desc"]}\n'+(', '.join(m.get('tools') or []) or 'инструменты загружаются при запуске') for m in mcp_on)))
        if s['first']:
            known=sum(x['tokens'] for x in out)+tok(s['messages'][0]['text'] if s['messages'] else '')
            out.insert(0,dict(kind='system',name=f'Системный промпт и инструменты {app}',sub='Встроенная часть харнесса',
                tokens=max(0,s['first']-known),exact=False,fileKey='',filePath='',
                text=f'{app} не сохраняет встроенный системный промпт на диск.\nОценка: первый запрос ({s["first"]:,} ток.) минус ваши правила, каталог скиллов и MCP.'.replace(',',' ')))
    for h in hooks_on:
        out.append(dict(kind='hook',name=f'Хук · {h["name"]}',sub=h['scope'],tokens=0,exact=False,fileKey=h['key'],filePath=h['path'],text='',logo=h.get('logo','')))
    return out

def annotate(inv,s,usage):
    mcp_logos={}
    for x in inv['skills']:
        keys={norm(x['name']),norm(x.get('dir',''))}-{''}
        x['here']=sum(s['usedSkills'][k] for k in keys);x['recent']=sum(u['usedSkills'][k] for u in usage for k in keys)
    for m in inv['mcp']:
        keys={norm(m['name']),norm(m.get('full',''))}-{''}
        m['here']=sum(s['usedMcp'][k] for k in keys);m['recent']=sum(u['usedMcp'][k] for u in usage for k in keys)
        if m.get('logo'):
            for k in keys:mcp_logos[k]=m['logo']
    for p in inv['plugins']:
        own=[x for x in inv['skills'] if x['plugin']==p['id']]+[m for m in inv['mcp'] if m['plugin']==p['id']]
        p['here']=sum(x['here'] for x in own);p['recent']=sum(x['recent'] for x in own)
        p['tokens']=sum(x['tokens'] for x in own if x['state']=='on')
    skill_map={}
    for x in inv['skills']:
        for k in (norm(x['name']),norm(x.get('dir',''))):
            if k:skill_map[k]=x
    msgs=[]
    for m in s['messages']:
        calls=[]
        for orig in m['calls']:
            c=dict(orig)
            if c['kind']=='mcp':
                srv=c['name'].split('·')[0].strip()
                c['logo']=mcp_logos.get(norm(srv),'') or c.get('logo','')
            elif c['kind']=='skill':
                sk=skill_map.get(norm(c['name']))
                if sk:
                    c['fileKey']=c['fileKey'] or sk['key']
                    c['filePath']=c['filePath'] or sk['path']
                    c['logo']=sk.get('logo','') or c.get('logo','')
            calls.append(c)
        msgs.append(dict(text=m['text'],time=m['time'],ctxAfter=m['ctxAfter'],calls=calls,toolsTokens=sum(c['tokens'] for c in calls)))
    return msgs

def report(app,sid,path,cwd,history,overrides):
    s=parsed(app,path) if path else blank()
    cwd=s['cwd'] or cwd
    usage=[parsed(app,p) for p in history]
    inv=INVENTORY[app](cwd,s)
    msgs=annotate(inv,s,usage)
    limit,guess=limit_for(s['model'],s,overrides)
    if s['used'] and s['used']>limit and guess:limit=s['used']
    pct=round(100*s['used']/limit) if s['used'] and limit else None
    inst=session_instructions(app,s,inv)
    base_tok=sum(x['tokens'] for x in inst)
    ctx=dict(used=s['used'],limit=limit,guess=guess,cached=s['cached'],first=s['first'],base=base_tok,pct=pct,model=s['model'],quotas=s['quotas'])
    fp_parts=[]
    for group in inv.values():
        for x in group:
            x.pop('text',None)
            st=safe_stat(x['path']) if x.get('path') else None
            if st:fp_parts.append(f'{x["path"]}:{st.st_mtime_ns}:{st.st_size}')
    return dict(app=app,id=sid,cwd=cwd,ctx=ctx,instructions=inst,messages=msgs,inv=inv,scanned=len(usage),compactions=s['compactions'],_fp=hashlib.sha1('|'.join(fp_parts).encode('utf-8')).hexdigest()[:12])
