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
SECRET=re.compile(r'(?i)(bearer\s+|(?:password|token|api[_-]?key|secret)\w*\s*[:=]\s*["\']?)[^\s"\',;]+')
SKILLREF=re.compile(r'([^\\/\s"\'`(]+)[\\/]+SKILL\.md',re.I)
FILE_READ_RE=re.compile(r"""(?i)([A-Za-z]:[\\/][^"'`\r\n;|]+?\.md)\b""")
# shortcut: fallback context window when a harness log omits its limit; user can override per model.
LIMITS=[('claude',200000),('gemini',512000),('gpt',400000)]
FILES={}
TEXT_CACHE={}

def clean(t,n=60000):
    t=SECRET.sub(r'\1••••',str(t or ''))
    return re.sub(r'\b(?:sk-|ghp_|github_pat_)[A-Za-z0-9_-]{16,}','••••',t)[:n]
def tok(s):
    s=str(s or '');return round((len(s)+len(CYR.findall(s)))/3.6) if s else 0
def read(p):
    try:
        fp=Path(p);mt=fp.stat().st_mtime;k=str(fp)
        hit=TEXT_CACHE.get(k)
        if hit and hit[0]==mt:return hit[1]
        val=fp.read_text(encoding='utf-8-sig',errors='replace')
        TEXT_CACHE[k]=(mt,val);return val
    except OSError:return ''
def jload(p):
    try:return json.loads(read(p) or '{}')
    except ValueError:return {}
def tload(p):
    try:return tomllib.loads(read(p))
    except (tomllib.TOMLDecodeError,ValueError):return {}
def jsonl(p):
    try:f=open(p,encoding='utf-8-sig',errors='replace')
    except OSError:return
    with f:
        for line in f:
            try:yield json.loads(line)
            except ValueError:pass
def text(parts):
    if isinstance(parts,str):return parts
    return '\n'.join(p.get('text','') for p in parts or [] if isinstance(p,dict) and str(p.get('type','')).lower() in ('text','input_text','output_text'))
def reg(p,editable=True):
    try:p=Path(p)
    except (TypeError,ValueError):return ''
    if not p.is_file():return ''
    key=hashlib.sha256(str(p).encode()).hexdigest()[:16]
    FILES[key]=(p,editable);return key
def norm(name):return re.sub(r'[^a-z0-9]','',str(name).lower().split(':')[-1].replace('mcp__',''))

def front(t):
    m=re.match(r'---\s*\r?\n(.*?)\r?\n---',t,re.S)
    if not m:return None
    out,key={},None
    for line in m.group(1).splitlines():
        kv=re.match(r'([\w-]+):\s*(.*)$',line)
        if kv:
            key,v=kv.groups();v=v.strip()
            out[key]='' if v in ('>','|','>-','|-') else v.strip('"\'')
        elif key and line[:1] in (' ','\t'):out[key]=(out[key]+' '+line.strip()).strip()
    return out

def find_logo(d,meta=None,name='',url=''):
    local=find_local_icon(d,meta)
    if local:return local
    hp=(meta or {}).get('homepage') or (meta or {}).get('url') or ''
    return resolve_remote_icon(name or (Path(d).name if d else ''),url=url,homepage=hp)

def item(kind,name,path='',**kw):
    d=dict(kind=kind,name=name,path=str(path) if path else '',desc='',scope='',state='on',tokens=0,size=0,here=0,recent=0,plugin='',key='',config='',logo='')
    d.update(kw)
    d['desc']=describe(kind,name,d.get('desc',''),d.get('scope',''))
    return d

def rule(p,scope,plugin='',logo='',rule_scope='global'):
    t=read(p)
    return item('rule',p.name if p.name!='SKILL.md' else p.parent.name,p,scope=scope,plugin=plugin,ruleScope=rule_scope,tokens=tok(t),size=tok(t),key=reg(p),text=t,logo=logo)

def skill_file(p,scope,plugin='',listed=False,logo=''):
    t=read(p);fm=front(t) or {}
    name=fm.get('name') or p.parent.name;desc=fm.get('description','')
    state='on' if listed else 'broken' if not fm.get('name') or not desc else 'manual' if str(fm.get('disable-model-invocation','')).lower()=='true' else 'on'
    sk_logo=find_local_icon(p.parent,fm) or logo or resolve_remote_icon(name)
    return item('skill',name,p,desc=desc,scope=scope,plugin=plugin,state=state,tokens=tok(f'- {name}: {desc} (file: {p})') if state=='on' else 0,size=tok(t),key=reg(p),dir=p.parent.name,logo=sk_logo)

def mcp_item(name,conf,plugin,on,cfgkey='',logo=''):
    conf=conf if isinstance(conf,dict) else {}
    url=str(conf.get('serverUrl') or conf.get('url') or '')
    cmd=url or ' '.join([str(conf.get('command',''))]+[str(a) for a in conf.get('args',[])])
    mlogo=logo or resolve_remote_icon(name,url=url)
    return item('mcp',name,desc=clean(cmd.strip(),240),plugin=plugin,scope='Плагин '+plugin if plugin else 'Ваш конфиг',
                state='on' if on and not conf.get('disabled') and conf.get('enabled',True) else 'off',config=cfgkey,tools=[],logo=mlogo)

def project(cwd,names,subs,rules,skills,hooks=None):
    try:base=Path(cwd) if cwd else None
    except (TypeError,ValueError):return
    if not base or not base.is_absolute() or not base.exists():return
    for b in [base,*base.parents]:
        if b==H or b==b.parent:break
        for n in names:
            if (b/n).is_file():rules.append(rule(b/n,'Проект · '+b.name,rule_scope='project'))
        for s in subs:
            for p in sorted((b/s/'rules').glob('*.md')):rules.append(rule(p,'Проект · '+b.name,rule_scope='project'))
            for p in sorted((b/s/'skills').glob('*/SKILL.md')):skills.append(skill_file(p,'Проект · '+b.name))
            if hooks is not None:
                if (b/s/'hooks.json').is_file():hooks.append(item('hook','hooks.json',b/s/'hooks.json',scope='Проект · '+b.name,key=reg(b/s/'hooks.json',True)))
                for p in sorted((b/s/'hooks').glob('*')):
                    if p.is_file() and p.suffix.lower() in ('.json','.py','.js','.ts','.sh','.ps1','.cmd'):
                        hooks.append(item('hook',p.name,p,scope='Проект · '+b.name,key=reg(p,True),size=tok(read(p))))
        if (b/'.git').exists():break

# ---------------- Inventories ----------------

def agy_inventory(cwd,seen=None):
    cfg=jload(G/'config.json').get('plugins',{});ck=reg(G/'config.json',False)
    rules,skills,plugins,mcp,hooks=[],[],[],[],[]
    if (G/'GEMINI.md').is_file():rules.append(rule(G/'GEMINI.md','Глобальное (ваше)'))
    for p in sorted((A/'builtin'/'skills').glob('*/SKILL.md')):skills.append(skill_file(p,'Встроен в Antigravity'))
    for root,scope in [(G/'skills','Глобальный'),(H/'.agents'/'skills','Общий ~/.agents')]:
        for p in sorted(root.glob('*/SKILL.md')):skills.append(skill_file(p,scope))
    dirs=[(d,True) for d in sorted((A/'builtin'/'plugins').glob('*')) if d.is_dir()]+[(d,False) for d in sorted(G.joinpath('plugins').glob('*')) if d.is_dir()]
    tooldirs={d.name:d for d in (A/'mcp').glob('*') if d.is_dir()}
    for d,builtin in dirs:
        meta=jload(d/'plugin.json');name=meta.get('name') or d.name
        logo=find_logo(d,meta,name=name)
        pstate=cfg.get(d.name,{})
        on=not pstate.get('disabled',False) and pstate.get('enabled',True)
        scope='Плагин '+name
        ps=[skill_file(p,scope,name,logo=logo) for p in sorted(d.glob('skills/*/SKILL.md'))]
        pr=[rule(p,scope,name,logo=logo,rule_scope='plugin') for p in sorted(d.glob('rules/*.md'))]
        servers=jload(d/'mcp_config.json').get('mcpServers',{})
        hj=d/'hooks'/'hooks.json'
        ph=[hj] if hj.is_file() else [p for p in d.glob('hooks/*') if p.suffix in ('.py','.ps1','.sh','.cmd','.js')] if not list(d.glob('hooks/*-hooks.json')) else []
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
        plugins.append(item('plugin',meta.get('displayName') or name,d,id=name,dir=d.name,desc=meta.get('description',''),scope='Встроен' if builtin else meta.get('version',''),state='on' if on else 'off',config=ck,
            key=reg(d/'plugin.json',False),parts=dict(skills=len(ps),mcp=len(servers),rules=len(pr),hooks=len(ph)),servers=names,logo=logo))
    gk=reg(G/'mcp_config.json',True)
    for s,conf in jload(G/'mcp_config.json').get('mcpServers',{}).items():
        m=mcp_item(s,conf,'',True,gk);m['key']=gk;td=tooldirs.get(s)
        if td:m['tools']=sorted(f.stem for f in td.glob('*.json'));m['tokens']=tok(s+' '.join(m['tools']))+10
        mcp.append(m)
    project(cwd,['GEMINI.md','AGENTS.md'],['.agents','.agent'],rules,skills,hooks)
    return dict(rules=rules,skills=skills,plugins=plugins,mcp=mcp,hooks=hooks)

def codex_plugin_dir(name,market):
    base=C/'plugins'/'cache'/market/name
    vers=sorted((d for d in base.glob('*') if d.is_dir()),key=lambda d:d.stat().st_mtime) if base.is_dir() else []
    return vers[-1] if vers else None

def codex_inventory(cwd,seen):
    conf=tload(C/'config.toml');ck=reg(C/'config.toml',True)
    rules=[rule(p,'Глобальное (ваше)') for p in (C/'AGENTS.md',C/'AGENTS.override.md') if p.is_file()]
    plug_logos={}
    plugins_raw=[]
    for key,v in (conf.get('plugins') or {}).items():
        name,_,market=key.partition('@');d=codex_plugin_dir(name,market)
        meta=jload(d/'.codex-plugin'/'plugin.json') if d else {}
        logo=find_logo(d,meta,name=name);plug_logos[name]=logo
        plugins_raw.append((key,name,market,d,meta,logo,v.get('enabled',True) if isinstance(v,dict) else True))
    skills=[]
    if seen.get('skills'):
        for name,path in seen['skills']:
            p=Path(path)
            m=re.search(r'plugins[\\/]cache[\\/][^\\/]+[\\/]([^\\/]+)',str(p))
            plugin=name.split(':')[0] if ':' in name else m.group(1) if m else ''
            scope='Плагин '+plugin if plugin else 'Системный Codex' if '.system' in p.parts else 'Общий ~/.agents' if '.agents' in p.parts else 'Глобальный'
            it=skill_file(p,scope,plugin,True,logo=plug_logos.get(plugin,'')) if p.is_file() else item('skill',name,p,state='broken',desc='Файл SKILL.md не найден на диске.',scope=scope)
            it['name']=name;it['tokens']=tok(f'- {name}: (file: {path})');skills.append(it)
    else:
        for root,scope in [(C/'skills','Глобальный'),(H/'.agents'/'skills','Общий ~/.agents'),(C/'skills'/'.system','Системный Codex')]:
            for p in sorted(root.glob('*/SKILL.md')):skills.append(skill_file(p,scope,listed=True))
    plugins=[]
    for key,name,market,d,meta,logo,on in plugins_raw:
        if not seen.get('skills') and d:
            ps=[skill_file(p,'Плагин '+name,name,listed=on,logo=logo) for p in sorted(d.glob('skills/*/SKILL.md'))]
            for x in ps:
                if not on:x['state']='off'
            skills+=ps
        own=[s for s in skills if s['plugin']==name]
        if not on:
            for x in own:x['state']='off'
        hookn=sum(1 for h in (conf.get('hooks') or {}).get('state',{}) if h.startswith(key+':'))
        plugins.append(item('plugin',meta.get('interface',{}).get('displayName') or meta.get('name') or name,d or '',id=name,tomlKey=key,
            desc=meta.get('description','') or meta.get('interface',{}).get('shortDescription',''),scope=market,state='on' if on else 'off',config=ck,
            key=reg(d/'.codex-plugin'/'plugin.json',False) if d and (d/'.codex-plugin'/'plugin.json').is_file() else ck,
            parts=dict(skills=len(own),mcp=0,rules=0,hooks=hookn),servers=[],logo=logo))
    mcp=[]
    for s,c in (conf.get('mcp_servers') or {}).items():
        cmd_s=str((c or {}).get('command',''))
        builtin='OpenAI.Codex' in cmd_s or 'cua_node' in cmd_s
        m=mcp_item(s,c,'',True,'' if builtin else ck)
        if builtin:m['scope']='Встроен в Codex'
        else:m['key']=ck
        mcp.append(m)
    for ns,(desc,chars) in seen.get('namespaces',{}).items():
        n=norm(ns)
        hit=next((m for m in mcp if norm(m['name'])==n),None)
        if hit:hit['tokens']=max(hit['tokens'],tok(chars) if isinstance(chars,str) else 0);continue
        mcp.append(item('mcp',ns.replace('mcp__',''),desc=clean(desc,300),scope='Встроен в Codex',tokens=tok(chars) if isinstance(chars,str) else 0,tools=[]))
    hooks=[]
    for h in (conf.get('hooks') or {}).get('state',{}):
        plug,_,rest=h.partition(':');f,_,ev=rest.partition(':')
        name,_,market=plug.partition('@');d=codex_plugin_dir(name,market);p=d/f if d else None
        hooks.append(item('hook',ev.split(':')[0] or rest,p if p and p.is_file() else '',scope='Плагин '+name,plugin=name,key=reg(p,False) if p else '',desc=f,logo=plug_logos.get(name,'')))
    if (C/'hooks.json').is_file():hooks.append(item('hook','hooks.json',C/'hooks.json',scope='Глобальный',key=reg(C/'hooks.json',True)))
    project(cwd,['AGENTS.md','AGENTS.override.md'],['.codex','.agents'],rules,skills,hooks)
    return dict(rules=rules,skills=skills,plugins=plugins,mcp=mcp,hooks=hooks)

def claude_inventory(cwd,seen=None):
    settings=jload(L/'settings.json');sk=reg(L/'settings.json',True)
    rules=[rule(p,'Глобальное (ваше)') for p in (L/'CLAUDE.md',) if p.is_file()]
    skills=[skill_file(p,'Глобальный') for p in sorted((L/'skills').glob('*/SKILL.md'))]
    plugins,mcp,hooks=[],[],[]
    enabled=settings.get('enabledPlugins') or {}
    for key,inst in (jload(L/'plugins'/'installed_plugins.json').get('plugins') or {}).items():
        name=key.split('@')[0];d=Path((inst[0] if isinstance(inst,list) and inst else inst or {}).get('installPath',''))
        on=enabled.get(key,True);logo=find_logo(d,name=name)
        ps=[skill_file(p,'Плагин '+name,name,logo=logo) for p in sorted(d.glob('skills/*/SKILL.md'))] if d.is_dir() else []
        for x in ps:x['state']=x['state'] if on else 'off'
        skills+=ps
        servers=jload(d/'.mcp.json').get('mcpServers',{}) if d.is_dir() else {}
        for s,c in servers.items():mcp.append(mcp_item(s,c,name,on,sk,logo=logo))
        plugins.append(item('plugin',name,d,id=name,state='on' if on else 'off',config=sk,parts=dict(skills=len(ps),mcp=len(servers),rules=0,hooks=0),servers=list(servers),logo=logo))
    cj=H/'.claude.json';data=jload(cj);ck=reg(cj,True)
    for s,c in (data.get('mcpServers') or {}).items():mcp.append(mcp_item(s,c,'',True,ck))
    if cwd:
        for s,c in ((data.get('projects') or {}).get(cwd,{}).get('mcpServers') or {}).items():mcp.append(mcp_item(s,c,'',True,ck))
        for s,c in jload(Path(cwd)/'.mcp.json').get('mcpServers',{}).items():mcp.append(mcp_item(s,c,'',True,reg(Path(cwd)/'.mcp.json',True)))
    for ev in (settings.get('hooks') or {}):hooks.append(item('hook',ev,L/'settings.json',scope='Глобальный',key=sk))
    project(cwd,['CLAUDE.md','CLAUDE.local.md'],['.claude'],rules,skills,hooks)
    return dict(rules=rules,skills=skills,plugins=plugins,mcp=mcp,hooks=hooks)

# ---------------- Session Parsers (Real User Messages -> Invoked Tools & Per-Tool Tokens) ----------------

def blank():
    return dict(messages=[],model='',cwd='',used=None,cached=None,limit=None,first=None,quotas={},
                blocks={},skills=[],namespaces={},usedSkills=Counter(),usedMcp=Counter(),compactions=0)

def ensure_msg(s,ts=''):
    if not s['messages']:s['messages'].append(dict(text='',time=ts,ctxAfter=None,calls=[]))
    return s['messages'][-1]

def add_call(s,kind,name,sub='',tokens=0,detail='',ok=True,time='',path=''):
    m=ensure_msg(s,time)
    fp=str(path) if path else ''
    fk=reg(fp,True) if fp and Path(fp).is_file() else ''
    c=dict(kind=kind,name=clean(name,140),sub=clean(sub,160),tokens=max(0,int(tokens)),detail=clean(detail,16000),ok=ok,time=time,fileKey=fk,filePath=fp,logo='')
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
        if st.startswith(pre):return label
    if '### Older Memory' in st[:800]:return 'Память: старые темы'
    if role=='developer':
        head=next((l.strip('# ').strip() for l in st.splitlines() if l.strip()),'Инструкции')
        return 'Инструкции: '+head[:40]
    return None

def codex_session(path):
    s=blank();roots={};seen_skills=set();call_map={}
    for a in jsonl(path):
        t=a.get('type');p=a.get('payload') or {};k=p.get('type');ts=a.get('timestamp','')
        if t in ('session_meta','turn_context'):s['cwd']=p.get('cwd') or s['cwd'];s['model']=p.get('model') or s['model']
        if t=='compacted' or k=='context_compacted':
            s['compactions']+=1
            add_call(s,'compact','Сжатие контекста','История заменена сводкой',tok(p.get('message','')),p.get('message') or 'Codex сжал ранние сообщения.',True,ts)
        if t=='event_msg':
            if k=='task_started':s['limit']=p.get('model_context_window') or s['limit']
            elif k=='token_count' and p.get('info'):
                info=p['info'];last=info.get('last_token_usage') or {}
                s['limit']=info.get('model_context_window') or s['limit']
                if last.get('input_tokens'):
                    s['used']=last['input_tokens'];s['cached']=last.get('cached_input_tokens')
                    s['first']=s['first'] or s['used']
                    if s['messages']:s['messages'][-1]['ctxAfter']=s['used']
                rates=p.get('rate_limits') or {}
                if rates.get('limit_id') in (None,'codex'):
                    for qk in ('primary','secondary'):
                        r=rates.get(qk) or {}
                        if r.get('used_percent') is not None:s['quotas'][qk]={x:r.get(x) for x in ('used_percent','window_minutes','resets_at')}
            elif k in ('hook_started','hook_completed'):
                add_call(s,'hook',p.get('name') or 'Хук','Событие хука · '+(p.get('status') or k),0,json.dumps(p,ensure_ascii=False,indent=2),True,ts)
            elif k=='item_completed':
                i=p.get('item') or {};typ=i.get('type');status=i.get('status')
                bad=status in ('failed','declined','error') or i.get('exit_code') not in (0,None)
                if typ=='McpToolCall':
                    srv=str(i.get('server'));tool=str(i.get('tool'))
                    s['usedMcp'][norm(srv)]+=1
                    add_call(s,'mcp',f'{srv} · {tool}','Вызов MCP-сервера',tok(i.get('arguments',''))+tok(i.get('result','')),json.dumps(i,ensure_ascii=False,indent=2),not bad,ts)
        if t!='response_item':continue
        if k=='additional_tools':
            for ns in p.get('tools',[]):
                body=json.dumps(ns,ensure_ascii=False);name=ns.get('name','')
                s['blocks']['Инструменты: '+name]=dict(text=body,kind='tools')
                if name.startswith('mcp__'):s['namespaces'][name]=(ns.get('description',''),body)
        elif k=='hook_prompt':
            tx=text(p.get('content')) or json.dumps(p,ensure_ascii=False)
            add_call(s,'hook','Инъекция хука','Контекст добавлен хуком',tok(tx),tx,True,ts)
        elif k=='message' and p.get('role') in ('developer','user','system'):
            raw_parts=p.get('content')
            parts=[c.get('text','') for c in raw_parts if isinstance(c,dict) and str(c.get('type','')).lower() in ('text','input_text','output_text')] if isinstance(raw_parts,list) else [str(raw_parts or '')]
            chunks=[]
            for tx in parts:
                if '<environment_context>' in tx and not tx.lstrip().startswith('<environment_context>'):
                    head,_,tail=tx.partition('<environment_context>')
                    chunks+=[head,'<environment_context>'+tail]
                else:chunks.append(tx)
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
                elif p['role']=='user' and not st.startswith('<'):
                    msg_txt=clean(tx.split('# My request:')[-1].strip(),4000)
                    if msg_txt:s['messages'].append(dict(text=msg_txt,time=ts,ctxAfter=None,calls=[]))
        elif k in ('function_call','custom_tool_call'):
            name=p.get('name','');val=p.get('arguments') or p.get('input') or '';cid=p.get('call_id')
            val_s=val if isinstance(val,str) else json.dumps(val,ensure_ascii=False)
            try:args=json.loads(val_s) if isinstance(val,str) else (val if isinstance(val,dict) else {})
            except ValueError:args={}
            if not isinstance(args,dict):args={}
            cmd_line=str(args.get('cmd') or args.get('command') or '')
            skill_hits=list(dict.fromkeys(SKILLREF.findall(val_s)))
            md_hits=[m for m in FILE_READ_RE.findall(val_s) if Path(m).is_file()]
            if skill_hits:
                sn=skill_hits[0];s['usedSkills'][norm(sn)]+=1
                fp=next((m for m in md_hits if m.lower().endswith('skill.md')),'')
                c=add_call(s,'skill',sn,'Чтение инструкции скилла (SKILL.md)',tok(val_s),val_s,True,ts,fp)
            elif name.startswith('mcp__'):
                parts_m=name.split('__');srv=parts_m[1] if len(parts_m)>1 else name;tl=' · '.join(parts_m[2:]) or name
                s['usedMcp'][norm(srv)]+=1
                c=add_call(s,'mcp',f'{srv} · {tl}','Вызов MCP-инструмента',tok(val_s),val_s,True,ts)
            elif name in ('spawn_agent','spawnAgent'):
                c=add_call(s,'agent',str(args.get('task_name') or 'Субагент'),'Запуск субагента',tok(val_s),str(args.get('message') or val_s),True,ts)
            elif name in ('apply_patch',):
                m_f=re.search(r'\*\*\* (?:Update|Add) File:\s*(.+)',val_s)
                fp=m_f.group(1).strip() if m_f else ''
                c=add_call(s,'file_edit',Path(fp).name if fp else 'Правка файла','Изменение файла (apply_patch)',tok(val_s),val_s,True,ts,fp)
            else:
                mcp_in_js=re.findall(r'tools\.(mcp__[A-Za-z0-9_]+?)__([A-Za-z0-9_]+)',val_s)
                if mcp_in_js:
                    srv,tl=mcp_in_js[0][0][5:],mcp_in_js[0][1];s['usedMcp'][norm(srv)]+=1
                    c=add_call(s,'mcp',f'{srv} · {tl}','Вызов MCP через скрипт',tok(val_s),val_s,True,ts)
                else:
                    title=(cmd_line.strip().splitlines()[0][:90] if cmd_line.strip() else name or 'Инструмент')
                    sub='Команда терминала' if cmd_line else f'Инструмент · {name}'
                    c=add_call(s,'cmd' if cmd_line else 'tool',title,sub,tok(val_s),cmd_line or val_s,True,ts,md_hits[0] if md_hits else '')
            if cid:call_map[cid]=c
        elif k in ('function_call_output','custom_tool_call_output'):
            cid=p.get('call_id');out=p.get('output') or ''
            out_s=out if isinstance(out,str) else json.dumps(out,ensure_ascii=False)
            if cid in call_map:
                c=call_map[cid];c['tokens']+=tok(out_s)
                if re.search(r'(?:Process exited with code |Exit code: )(-?[1-9]\d*)',out_s[:300]):c['ok']=False
                c['detail']=clean(c['detail']+'\n\n── Результат ──\n'+out_s,16000)
        elif k=='web_search_call':
            q=str((p.get('action') or {}).get('query',''))
            add_call(s,'search',q or 'Поиск в сети','Веб-поиск',tok(q),q,True,ts)
    return s

def agy_args(c):
    out={}
    for k,v in (c.get('args') or {}).items():
        try:out[k]=json.loads(v) if isinstance(v,str) else v
        except ValueError:out[k]=v
    return out

def agy_session(path):
    s=blank();prev_ctx=None;pending=[]
    def settle(cur_ctx):
        nonlocal prev_ctx,pending
        if prev_ctx is not None and cur_ctx is not None and pending:
            delta=max(0,cur_ctx-prev_ctx)
            if delta>0:
                if len(pending)==1:pending[0][0]['tokens']=delta
                else:
                    tot=sum(max(1,w) for _,w in pending)
                    for c,w in pending:c['tokens']=round(delta*max(1,w)/tot)
        pending=[]
        if cur_ctx is not None:prev_ctx=cur_ctx

    gen_idx=0
    for a in jsonl(path):
        typ=a.get('type');ts=a.get('created_at','')
        if typ=='USER_INPUT':
            gen_idx=0;pending=[]
            c=str(a.get('content') or '');m=re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>',c,re.S)
            txt=clean((m.group(1) if m else c).strip(),4000)
            if txt:s['messages'].append(dict(text=txt,time=ts,ctxAfter=None,calls=[]))
        elif typ=='PLANNER_RESPONSE':
            s['model']=a.get('model') or s['model']
            u=(a.get('input_tokens') or 0)+(a.get('cache_read_tokens') or 0)
            if u:
                settle(u)
                s['used']=u;s['cached']=a.get('cache_read_tokens');s['first']=s['first'] or u
                if s['messages']:s['messages'][-1]['ctxAfter']=u
            gen_idx=0
            for tc in a.get('tool_calls') or []:
                n=tc.get('name','');g=agy_args(tc)
                if n in ('update_focus','update_steps'):continue
                raw_arg=json.dumps(g,ensure_ascii=False,indent=2)
                w=tok(raw_arg)
                fp=str(g.get('Path') or '')
                if n=='call_mcp_tool':
                    srv=str(g.get('ServerName',''));tl=str(g.get('ToolName',''))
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
                    c=add_call(s,'file_read',p_obj.name if p_obj else 'Чтение файла','Чтение файла'+(f' · {p_obj.parent.name}' if p_obj else ''),w,fp,True,ts,fp)
                elif n in ('edit_file','write_file'):
                    p_obj=Path(fp) if fp else None
                    c=add_call(s,'file_edit',p_obj.name if p_obj else n,'Изменение файла' if n=='edit_file' else 'Запись файла',w,raw_arg,True,ts,fp)
                elif n=='run_command':
                    cmd=str(g.get('CommandLine',''))
                    hits=SKILLREF.findall(cmd)
                    if hits:s['usedSkills'][norm(hits[0])]+=1
                    c=add_call(s,'cmd',str(g.get('toolSummary') or cmd.splitlines()[0][:85] or 'Команда'),'Команда терминала',w,cmd,True,ts)
                elif n=='search_web':
                    c=add_call(s,'search',str(g.get('query','Поиск в интернете'))[:90],'Поиск в интернете',w,raw_arg,True,ts)
                else:
                    c=add_call(s,'tool',n+(' · '+Path(fp).name if fp else ''),'Инструмент харнесса',w,raw_arg,True,ts,fp)
                pending.append([c,w])
        elif typ=='GENERIC':
            body=str(a.get('content') or '')
            if gen_idx<len(pending):
                c,w=pending[gen_idx];add_w=tok(body)
                pending[gen_idx][1]=w+add_w;c['tokens']+=add_w
                if a.get('exit_code') not in (None,0) or a.get('status')=='ERROR':c['ok']=False
                if body:c['detail']=clean(c['detail']+'\n\n── Результат ──\n'+body,16000)
                gen_idx+=1
        elif typ=='CHECKPOINT':
            s['compactions']+=1
            body=str(a.get('content') or '')
            add_call(s,'compact','Сжатие контекста','История заменена краткой сводкой',tok(body),body,True,ts)
        elif typ=='ERROR_MESSAGE':
            body=str(a.get('error') or a.get('content') or '')
            add_call(s,'error','Ошибка выполнения','Системная ошибка шага',tok(body),body,False,ts)
    return s

def claude_session(path):
    s=blank();call_map={}
    for a in jsonl(path):
        s['cwd']=a.get('cwd') or s['cwd'];msg=a.get('message') or {};parts=msg.get('content');ts=a.get('timestamp','')
        if a.get('type')=='user':
            if isinstance(parts,list):
                for x in parts:
                    if isinstance(x,dict) and x.get('type')=='tool_result' and x.get('tool_use_id') in call_map:
                        c=call_map[x['tool_use_id']];res_t=text(x.get('content')) or str(x.get('content') or '')
                        c['tokens']+=tok(res_t)
                        if x.get('is_error'):c['ok']=False
                        c['detail']=clean(c['detail']+'\n\n── Результат ──\n'+res_t,16000)
            tx=text(parts).strip()
            if tx:s['messages'].append(dict(text=clean(tx,4000),time=ts,ctxAfter=None,calls=[]))
            continue
        if a.get('type')!='assistant':continue
        s['model']=msg.get('model') or s['model'];u=msg.get('usage') or {}
        total=sum(u.get(k) or 0 for k in ('input_tokens','cache_read_input_tokens','cache_creation_input_tokens'))
        if total:
            s['used']=total;s['cached']=u.get('cache_read_input_tokens');s['first']=s['first'] or total
            if s['messages']:s['messages'][-1]['ctxAfter']=total
        for x in parts if isinstance(parts,list) else []:
            if x.get('type')!='tool_use':continue
            n=x.get('name','');g=x.get('input') or {};raw=json.dumps(g,ensure_ascii=False,indent=2);w=tok(raw)
            fp=str(g.get('file_path') or g.get('path') or '')
            if n=='Skill':
                sn=str(g.get('skill','Скилл'));s['usedSkills'][norm(sn)]+=1
                c=add_call(s,'skill',sn,'Вызов скилла',w,raw,True,ts)
            elif n.startswith('mcp__'):
                srv=n.split('__')[1];s['usedMcp'][norm(srv)]+=1
                c=add_call(s,'mcp',n[5:].replace('__',' · '),'Вызов MCP-инструмента',w,raw,True,ts)
            elif n in ('Task','Agent'):c=add_call(s,'agent',str(g.get('description','Субагент')),'Запуск субагента',w,str(g.get('prompt',raw)),True,ts)
            elif n=='Read' and fp.lower().endswith('skill.md'):
                sn=Path(fp).parent.name;s['usedSkills'][norm(sn)]+=1
                c=add_call(s,'skill',sn,'Чтение инструкции скилла (SKILL.md)',w,fp,True,ts,fp)
            elif n=='Read':c=add_call(s,'file_read',Path(fp).name if fp else 'Read','Чтение файла',w,fp or raw,True,ts,fp)
            elif n in ('Edit','Write','MultiEdit'):c=add_call(s,'file_edit',Path(fp).name if fp else n,'Изменение файла',w,raw,True,ts,fp)
            elif n=='Bash':c=add_call(s,'cmd',str(g.get('command','Команда')).splitlines()[0][:90],'Команда терминала',w,str(g.get('command',raw)),True,ts)
            elif n in ('WebSearch','WebFetch'):c=add_call(s,'search',str(g.get('query') or g.get('url') or n)[:90],'Веб-поиск',w,raw,True,ts)
            else:c=add_call(s,'tool',n,'Инструмент',w,raw,True,ts,fp)
            if x.get('id'):call_map[x['id']]=c
    return s

PARSE={'Codex':codex_session,'Antigravity':agy_session,'Claude Code':claude_session}
INVENTORY={'Codex':codex_inventory,'Antigravity':agy_inventory,'Claude Code':claude_inventory}
CACHE={}
def parsed(app,path):
    try:m=os.stat(path).st_mtime
    except OSError:return blank()
    hit=CACHE.get(path)
    if hit and hit[0]==m:return hit[1]
    s=PARSE[app](path);CACHE[path]=(m,s);return s

# ---------------- Report Assembly ----------------

def limit_for(model,s,overrides):
    if model in overrides:return overrides[model],False
    if s['limit']:return s['limit'],False
    return next((v for k,v in LIMITS if k in model.lower()),200000),True

def session_instructions(app,s,inv):
    out=[]
    rules_on=[r for r in inv['rules'] if r['state']=='on']
    hooks_on=[h for h in inv['hooks'] if h['state']=='on']
    if app=='Codex' and s['blocks']:
        for name,b in s['blocks'].items():
            fk='';fp='';rs='system'
            if 'AGENTS.md' in name and rules_on:
                fk=rules_on[0]['key'];fp=rules_on[0]['path'];rs=rules_on[0].get('ruleScope','global')
            out.append(dict(kind='rule' if b['kind']=='rules' else 'skill' if b['kind']=='skills' else 'memory' if b['kind']=='memory' else 'mcp' if b['kind']=='tools' else 'system',
                name=name,sub='Передано в контекст сессии',ruleScope=rs,tokens=tok(b['text']),exact=True,fileKey=fk,filePath=fp,text=clean(b['text'],50000)))
    else:
        for r in rules_on:
            out.append(dict(kind='rule',name=r['name'],sub=r['scope'],ruleScope=r.get('ruleScope','global'),tokens=r['tokens'],exact=False,fileKey=r['key'],filePath=r['path'],text=r.get('text',''),logo=r.get('logo','')))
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
        own=[x for x in inv['skills'] if x['plugin']==p['id']]+[m for m in inv['mcp'] if m['plugin']==p['id'] or m['name'] in p.get('servers',[])]
        p['here']=sum(x['here'] for x in own);p['recent']=sum(x['recent'] for x in own)
        p['tokens']=sum(x['tokens'] for x in own if x['state']=='on')
    skill_map={norm(x['name']):x for x in inv['skills']}
    for m in s['messages']:
        for c in m['calls']:
            if c['kind']=='mcp':
                srv=c['name'].split('·')[0].strip()
                c['logo']=mcp_logos.get(norm(srv),'')
            elif c['kind']=='skill':
                sk=skill_map.get(norm(c['name']))
                if sk:
                    if not c['fileKey']:c['fileKey']=sk['key'];c['filePath']=sk['path']
                    if not c['logo']:c['logo']=sk.get('logo','')
        m['toolsTokens']=sum(c['tokens'] for c in m['calls'])

def report(app,sid,path,cwd,history,overrides):
    s=parsed(app,path) if path else blank()
    cwd=s['cwd'] or cwd
    usage=[parsed(app,p) for p in history]
    inv=INVENTORY[app](cwd,s)
    annotate(inv,s,usage)
    limit,guess=limit_for(s['model'],s,overrides)
    if s['used'] and s['used']>limit and guess:limit=s['used']
    pct=round(100*s['used']/limit) if s['used'] and limit else None
    inst=session_instructions(app,s,inv)
    base_tok=sum(x['tokens'] for x in inst)
    ctx=dict(used=s['used'],limit=limit,guess=guess,cached=s['cached'],first=s['first'],base=base_tok,pct=pct,model=s['model'],quotas=s['quotas'])
    for group in inv.values():
        for x in group:x.pop('text',None)
    return dict(app=app,id=sid,cwd=cwd,ctx=ctx,instructions=inst,messages=s['messages'],inv=inv,scanned=len(usage),compactions=s['compactions'])
