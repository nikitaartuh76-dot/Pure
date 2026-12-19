"""Read-only inspection of Codex, Antigravity, and Claude Code harnesses and sessions."""
import hashlib
import json
import os
import re
from pathlib import Path
from ru_desc import describe
from icon_resolver import find_local_icon, resolve_remote_icon

from parsers.common import (
    FILES, RESERVED_WIN, as_dict, as_int, as_list, blank, canon, clean, jload, jsonl, norm, read, reg, safe_is_file, safe_stat, text, tload, tok
)

from parsers.codex import codex_session
from parsers.antigravity import agy_session
from parsers.claude import claude_session

H = Path.home()
C = Path(os.environ['CODEX_HOME']) if os.environ.get('CODEX_HOME') else H/'.codex'
G = Path(os.environ['GEMINI_CONFIG_DIR']) if os.environ.get('GEMINI_CONFIG_DIR') else H/'.gemini'/'config'
A = H/'.gemini'/'antigravity'
L = Path(os.environ['CLAUDE_CONFIG_DIR']) if os.environ.get('CLAUDE_CONFIG_DIR') else H/'.claude'
# shortcut: fallback context window when a harness log omits its limit; user can override per model.
LIMITS = [('claude', 200000), ('gemini', 512000), ('gpt', 400000),
          ('codex', 400000), ('o1', 200000), ('o3', 200000), ('o4', 200000)]
CACHE = {}


def _unquote(v):
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
        return v[1:-1]
    return v


def front(t):
    m = re.match(r'\s*---\s*\r?\n(.*?)\r?\n---', str(t or ''), re.S)
    if not m:
        return None
    out, key = {}, None
    for line in m.group(1).splitlines():
        if line[:1] in (' ', '\t'):
            if key and not re.match(r'\s+[\w-]+\s*:', line):
                out[key] = (out[key]+' '+line.strip()).strip()
            continue
        kv = re.match(r'([\w-]+):\s*(.*)$', line)
        if kv:
            key, v = kv.groups()
            v = v.strip()
            out[key] = '' if v in ('>', '|', '>-', '|-') else _unquote(v)
    return out


def find_logo(d, meta=None, name='', url=''):
    local = find_local_icon(d, meta)
    if local:
        return local
    m = as_dict(meta)
    hp = m.get('homepage') or m.get('url') or ''
    return resolve_remote_icon(name or (Path(d).name if d else ''), url=url, homepage=hp)


def origin_label(origin, kind=''):
    if origin == 'project':
        return 'Из проекта'
    if origin == 'builtin':
        return 'Встроенная' if kind == 'rule' else 'Встроенный'
    if origin == 'global':
        return 'Глобальная' if kind == 'rule' else 'Глобальный'
    return ''


def infer_origin_from_path(path, cwd=''):
    if not path:
        return ''
    try:
        p = Path(path).resolve()
    except (OSError, ValueError):
        return ''
    low_parts = [x.lower() for x in p.parts]
    if 'builtin' in low_parts or '.system' in low_parts:
        return 'builtin'
    if cwd:
        try:
            cp = Path(cwd).resolve()
            if p.is_relative_to(cp):
                return 'project'
        except (OSError, ValueError):
            pass
    for root in (G, A, C, L, H/'.agents', H/'.agent'):
        try:
            if p.is_relative_to(root.resolve()):
                return 'global'
        except (OSError, ValueError):
            pass
    return ''


def _en_desc(kind, name, raw, scope, origin):
    raw = str(raw or '').strip()
    if raw and not re.search(r'[а-яА-ЯёЁ]', raw):
        return clean(raw, 260)
    if kind == 'rule':
        if origin == 'project' or 'Проект' in scope:
            return 'Project instructions on disk. Actual inclusion depends on folder and agent settings.'
        if 'Плагин' in scope:
            return 'Behavior rules bundled with a plugin.'
        return 'Global rules file on disk. Check the session timeline to verify inclusion.'
    if kind == 'hook':
        return f'Automatic event hook ({name}) triggered by the harness.'
    if kind == 'mcp':
        prefix = 'Built-in MCP server' if (origin == 'builtin' or 'Встроен' in scope) else 'External MCP tool server'
        return f'{prefix} ({raw[:110]}).' if raw else f'{prefix}.'
    if kind == 'plugin':
        return 'Installed extension package for the agent harness.'
    return 'Local SKILL.md instruction set loaded on demand for specialized tasks.'


def item(kind, name, path='', **kw):
    d = dict(kind=kind, name=str(name or ''), path=str(path) if path else '', desc='', descEn='', scope='',
             origin='', originLabel='', state='on', tokens=0, size=0, here=0, recent=0, plugin='', key='', config='', logo='')
    d.update(kw)
    if d['origin'] and not d['originLabel']:
        d['originLabel'] = origin_label(d['origin'], kind)
    raw_desc = d.get('desc', '')
    d['descEn'] = clean(d.get('descEn') or _en_desc(kind, d['name'], raw_desc, d.get('scope', ''), d.get('origin', '')), 300)
    d['desc'] = clean(describe(kind, d['name'], raw_desc, d.get('scope', '')), 300)
    return d


def rule(p, scope, plugin='', logo='', rule_scope='global', origin=''):
    t = read(p)
    org = origin or ('project' if rule_scope == 'project' else 'global')
    return item('rule', p.name if p.name != 'SKILL.md' else p.parent.name, p, scope=scope, plugin=plugin, ruleScope=rule_scope, origin=org, tokens=tok(t), size=tok(t), key=reg(p, True), text=t, logo=logo)


def skill_file(p, scope, plugin='', listed=False, logo='', origin='global'):
    t = read(p)
    fm = front(t) or {}
    name = fm.get('name') or p.parent.name
    desc = fm.get('description', '')
    manual = str(fm.get('disable-model-invocation', '')).lower() == 'true'
    state = 'manual' if manual else 'on' if listed else 'broken' if not fm.get('name') or not desc else 'on'
    agent = p.parent/'agents'/'openai.yaml'
    if safe_is_file(agent) and not agent.is_symlink() and not agent.parent.is_symlink():
        for key, rel in re.findall(r'(?m)^\s*(icon_small|icon_large):[ \t]*([^\r\n]+)', read(agent)):
            fm[key] = _unquote(rel.strip())
    sk_logo = find_local_icon(p.parent, fm) or logo or resolve_remote_icon(name)
    return item('skill', name, p, desc=desc, scope=scope, plugin=plugin, origin=origin, state=state, tokens=tok(f'- {name}: {desc} (file: {p})') if state == 'on' else 0, size=tok(t), key=reg(p, True), dir=p.parent.name, logo=sk_logo)


def mcp_item(name, conf, plugin, on, cfgkey='', logo='', folder=None, origin='global'):
    conf = as_dict(conf)
    url = str(conf.get('serverUrl') or conf.get('url') or '')
    args = as_list(conf.get('args'))
    cmd = url or ' '.join([str(conf.get('command') or '')]+[str(a) for a in args])
    own = find_local_icon(folder, conf, declared_only=True)
    mlogo = own or logo or resolve_remote_icon(name, url=url)
    return item('mcp', name, desc=clean(cmd.strip(), 240), plugin=plugin, scope='Плагин '+plugin if plugin else ('Проект' if origin == 'project' else 'Ваш конфиг'),
                origin=origin, state='on' if on and not conf.get('disabled') and conf.get('enabled', True) else 'off', config=cfgkey, tools=[], logo=mlogo, inheritedLogo=bool(logo and not own))


def project(cwd, names, subs, rules, skills, hooks=None, plugins=None):
    try:
        base = Path(cwd) if cwd else None
    except (TypeError, ValueError):
        return
    if not base or not base.is_absolute() or not safe_stat(base):
        return
    seen_r = {canon(r['path']) for r in rules if r.get('path')}
    seen_s = {canon(s['path']) for s in skills if s.get('path')}
    seen_h = {canon(h['path']) for h in (hooks or []) if h.get('path')}
    seen_p = {canon(p['path']) for p in (plugins or []) if p.get('path')}
    bases = [base, *base.parents]
    if 'AGENTS.override.md' in names:
        root = next((b for b in bases if (b/'.git').exists()), base)
        bases = list(reversed(bases[:bases.index(root)+1]))
    for b in bases:
        if b == H or b == b.parent:
            break
        if 'AGENTS.override.md' in names:
            add_codex_rule(rules, b, 'Проект · '+b.name, 'project')
            continue
        for n in names:
            p = b/n
            if safe_is_file(p) and canon(p) not in seen_r:
                seen_r.add(canon(p))
                rules.append(rule(p, 'Проект · '+b.name, rule_scope='project', origin='project'))
        for s in subs:
            for p in sorted((b/s/'rules').glob('*.md')) if (b/s/'rules').is_dir() else []:
                if safe_is_file(p) and canon(p) not in seen_r:
                    seen_r.add(canon(p))
                    rules.append(rule(p, 'Проект · '+b.name, rule_scope='project', origin='project'))
            for p in sorted((b/s/'skills').glob('*/SKILL.md')) if (b/s/'skills').is_dir() else []:
                if safe_is_file(p) and canon(p) not in seen_s:
                    seen_s.add(canon(p))
                    skills.append(skill_file(p, 'Проект · '+b.name, origin='project'))
            if plugins is not None and (b/s/'plugins').is_dir():
                for d in sorted((b/s/'plugins').glob('*')):
                    if d.is_dir() and canon(d) not in seen_p:
                        seen_p.add(canon(d))
                        meta = jload(d/'plugin.json')
                        pname = str(meta.get('name') or d.name)
                        plogo = find_logo(d, meta, name=pname)
                        ps = [skill_file(sp, 'Плагин '+pname, pname, logo=plogo, origin='project') for sp in sorted(d.glob('skills/*/SKILL.md')) if canon(sp) not in seen_s]
                        pr = [rule(rp, 'Плагин '+pname, pname, logo=plogo, rule_scope='project', origin='project') for rp in sorted(d.glob('rules/*.md')) if canon(rp) not in seen_r]
                        for sp in ps:
                            seen_s.add(canon(sp['path']))
                        for rp in pr:
                            seen_r.add(canon(rp['path']))
                        skills += ps
                        rules += pr
                        plugins.append(item('plugin', str(meta.get('displayName') or pname), d, id=pname, dir=d.name,
                                            desc=str(meta.get('description') or ''), scope='Проект · '+b.name, origin='project',
                                            key=reg(d/'plugin.json', False) if safe_is_file(d/'plugin.json') else '',
                                            parts=dict(skills=len(ps), mcp=0, rules=len(pr), hooks=0), servers=[], logo=plogo))
            if hooks is not None:
                hj = b/s/'hooks.json'
                if safe_is_file(hj) and canon(hj) not in seen_h:
                    seen_h.add(canon(hj))
                    hooks.append(item('hook', 'hooks.json', hj, scope='Проект · ' +
                                 b.name, origin='project', key=reg(hj, True), size=tok(read(hj))))
                if (b/s/'hooks').is_dir():
                    for p in sorted((b/s/'hooks').glob('*')):
                        if safe_is_file(p) and p.suffix.lower() in ('.json', '.py', '.js', '.ts', '.sh', '.ps1', '.cmd') and canon(p) not in seen_h:
                            seen_h.add(canon(p))
                            hooks.append(item('hook', p.name, p, scope='Проект · ' +
                                         b.name, origin='project', key=reg(p, True), size=tok(read(p))))
        if (b/'.git').exists():
            break

# ---------------- Inventories ----------------


def agy_inventory(cwd, seen=None):
    cfg = as_dict(jload(G/'config.json').get('plugins'))
    ck = reg(G/'config.json', False)
    rules, skills, plugins, mcp, hooks = [], [], [], [], []
    if safe_is_file(G/'GEMINI.md'):
        rules.append(rule(G/'GEMINI.md', 'Глобальное (ваше)', origin='global'))
    for p in sorted((A/'builtin'/'skills').glob('*/SKILL.md')) if (A/'builtin'/'skills').is_dir() else []:
        skills.append(skill_file(p, 'Встроен в Antigravity', origin='builtin'))
    for root, scope in [(G/'skills', 'Глобальный'), (H/'.agents'/'skills', 'Общий ~/.agents')]:
        for p in sorted(root.glob('*/SKILL.md')) if root.is_dir() else []:
            skills.append(skill_file(p, scope, origin='global'))
    dirs = ([(d, True) for d in sorted((A/'builtin'/'plugins').glob('*')) if d.is_dir()] if (A/'builtin'/'plugins').is_dir()
            else [])+([(d, False) for d in sorted((G/'plugins').glob('*')) if d.is_dir()] if (G/'plugins').is_dir() else [])
    tooldirs = {d.name: d for d in (A/'mcp').glob('*') if d.is_dir()} if (A/'mcp').is_dir() else {}
    for d, builtin in dirs:
        meta = jload(d/'plugin.json')
        name = str(meta.get('name') or d.name)
        logo = find_logo(d, meta, name=name)
        pstate = as_dict(cfg.get(d.name))
        on = not pstate.get('disabled', False) and pstate.get('enabled', True)
        p_origin = 'builtin' if builtin else 'global'
        scope = 'Плагин '+name
        ps = [skill_file(p, scope, name, logo=logo, origin=p_origin) for p in sorted(d.glob('skills/*/SKILL.md'))]
        pr = [rule(p, scope, name, logo=logo, rule_scope='plugin', origin=p_origin) for p in sorted(d.glob('rules/*.md'))]
        servers = as_dict(jload(d/'mcp_config.json').get('mcpServers'))
        hj = d/'hooks'/'hooks.json'
        hook_jsons = sorted(d.glob('hooks/*-hooks.json'))
        ph = [hj] if safe_is_file(hj) else hook_jsons if hook_jsons else [p for p in d.glob(
            'hooks/*') if safe_is_file(p) and p.suffix.lower() in ('.py', '.ps1', '.sh', '.cmd', '.js')]
        for x in ps+pr:
            if not on:
                x['state'] = 'off'
        skills += ps
        rules += pr
        names = []
        for s, conf in servers.items():
            m = mcp_item(s, conf, name, on, '', logo=logo, folder=d, origin=p_origin)
            m['full'] = f'{d.name}_{s}'
            m['key'] = reg(d/'mcp_config.json', False)
            td = tooldirs.get(f'{d.name}_{s}') or tooldirs.get(s)
            if td:
                m['tools'] = sorted(f.stem for f in td.glob('*.json'))
                m['_toolDir'] = str(td)
                m['tokens'] = tok(s+' '.join(m['tools']))+10
            mcp.append(m)
            names.append(s)
        for p in ph:
            hooks.append(item('hook', p.name, p, scope=scope, plugin=name, origin=p_origin, key=reg(
                p, False), state='on' if on else 'off', size=tok(read(p)), logo=logo))
        ver = str(meta.get('version') or '')
        plugins.append(item('plugin', str(meta.get('displayName') or name), d, id=name, dir=d.name, desc=str(meta.get('description') or ''), scope=('Встроен в Antigravity' if builtin else (f'v{ver}' if ver else '')), origin=p_origin, state='on' if on else 'off', config=ck,
                            key=reg(d/'plugin.json', False), parts=dict(skills=len(ps), mcp=len(servers), rules=len(pr), hooks=len(ph)), servers=names, logo=logo))
    gk = reg(G/'mcp_config.json', True)
    for s, conf in as_dict(jload(G/'mcp_config.json').get('mcpServers')).items():
        m = mcp_item(s, conf, '', True, gk, folder=G, origin='global')
        m['key'] = gk
        td = tooldirs.get(s)
        if td:
            m['tools'] = sorted(f.stem for f in td.glob('*.json'))
            m['_toolDir'] = str(td)
            m['tokens'] = tok(s+' '.join(m['tools']))+10
        mcp.append(m)
    project(cwd, ['GEMINI.md', 'AGENTS.md'], ['.agents', '.agent'], rules, skills, hooks, plugins)
    return dict(rules=rules, skills=skills, plugins=plugins, mcp=mcp, hooks=hooks)


def codex_plugin_dir(name, market):
    base = C/'plugins'/'cache'/market/name
    if not base.is_dir():
        return None
    vers = []
    for d in base.glob('*'):
        st = safe_stat(d)
        if st and d.is_dir():
            vers.append((st.st_mtime, d))
    vers.sort(key=lambda x: x[0])
    return vers[-1][1] if vers else None


def add_codex_rule(rules, folder, scope, level):
    conf = tload(C/'config.toml')
    fallbacks = as_list(conf.get('project_doc_fallback_filenames')) if level == 'project' else []
    for name in ['AGENTS.override.md', 'AGENTS.md', *fallbacks]:
        if not isinstance(name, str) or not name or Path(name).name != name:
            continue
        p = folder/name
        if safe_is_file(p) and read(p).strip():
            rules.append(rule(p, scope, rule_scope=level))
            return


def codex_inventory(cwd, seen):
    conf = tload(C/'config.toml')
    ck = reg(C/'config.toml', True)
    rules = []
    add_codex_rule(rules, C, 'Глобальное (ваше)', 'global')
    plug_logos = {}
    plug_origins = {}
    plugins_raw = []
    for key, v in as_dict(conf.get('plugins')).items():
        name, _, market = str(key).partition('@')
        d = codex_plugin_dir(name, market)
        meta = jload(d/'.codex-plugin'/'plugin.json') if d else {}
        logo = find_logo(d, meta, name=name)
        p_origin = 'builtin' if ('bundled' in market.lower() or market.lower() in ('system', 'builtin')) else 'global'
        plug_logos[name] = logo
        plug_origins[name] = p_origin
        on = v.get('enabled', True) if isinstance(v, dict) else True
        plugins_raw.append((key, name, market, d, meta, logo, on, p_origin))
    skills = []
    if seen and seen.get('skills'):
        shared_root = H/'.agents'
        cwd_path = Path(cwd).resolve() if cwd and Path(cwd).is_absolute() else None
        for name, path in seen['skills']:
            p = Path(path)
            m = re.search(r'plugins[\\/]cache[\\/][^\\/]+[\\/]([^\\/]+)', str(p))
            plugin = name.split(':')[0] if ':' in name else m.group(1) if m else ''
            try:
                rp = p.resolve()
                in_shared = rp.is_relative_to(shared_root.resolve())
                in_proj = bool(cwd_path and rp.is_relative_to(cwd_path))
            except (OSError, ValueError):
                in_shared, in_proj = False, False
            if plugin:
                scope = 'Плагин '+plugin
                s_origin = plug_origins.get(plugin, 'global')
            elif '.system' in p.parts:
                scope = 'Системный Codex'
                s_origin = 'builtin'
            elif in_proj:
                scope = 'Проект · '+cwd_path.name
                s_origin = 'project'
            elif in_shared:
                scope = 'Общий ~/.agents'
                s_origin = 'global'
            else:
                scope = 'Глобальный'
                s_origin = 'global'
            it = skill_file(p, scope, plugin, True, logo=plug_logos.get(plugin, ''), origin=s_origin) if safe_is_file(p) else item(
                'skill', name, p, state='broken', desc='Файл SKILL.md не найден на диске.', scope=scope, origin=s_origin)
            it['listed'] = True
            it['name'] = name
            it['tokens'] = tok(f'- {name}: {it["desc"]} (file: {path})') if it['state'] == 'on' else 0
            skills.append(it)
    known_paths = {os.path.normcase(x['path']) for x in skills}
    for root, scope, org in [(C/'skills', 'Глобальный', 'global'), (H/'.agents'/'skills', 'Общий ~/.agents', 'global'), (C/'skills'/'.system', 'Системный Codex', 'builtin')]:
        for p in sorted(root.glob('*/SKILL.md')) if root.is_dir() else []:
            if os.path.normcase(str(p)) not in known_paths:
                skills.append(skill_file(p, scope, origin=org))
    plugins = []
    hook_state = as_dict(as_dict(conf.get('hooks')).get('state'))
    for key, name, market, d, meta, logo, on, p_origin in plugins_raw:
        if d:
            ps = [skill_file(p, 'Плагин '+name, name, listed=on, logo=logo, origin=p_origin)
                  for p in sorted(d.glob('skills/*/SKILL.md')) if os.path.normcase(str(p)) not in known_paths]
            for x in ps:
                if not on:
                    x['state'] = 'off'
            skills += ps
        own = [s for s in skills if s['plugin'] == name]
        if not on:
            for x in own:
                x['state'] = 'off'
        hookn = sum(1 for h in hook_state if str(h).startswith(str(key)+':'))
        iface = as_dict(meta.get('interface'))
        plugins.append(item('plugin', str(iface.get('displayName') or meta.get('name') or name), d or '', id=name, tomlKey=str(key),
                            desc=str(meta.get('description') or iface.get('shortDescription') or ''), scope=market, origin=p_origin, state='on' if on else 'off', config=ck,
                            key=reg(d/'.codex-plugin'/'plugin.json', False) if d and safe_is_file(d /
                                                                                                  '.codex-plugin'/'plugin.json') else ck,
                            parts=dict(skills=len(own), mcp=0, rules=0, hooks=hookn), servers=[], logo=logo))
    mcp = []
    for s, c in as_dict(conf.get('mcp_servers')).items():
        cd = as_dict(c)
        cmd_s = str(cd.get('command') or '')
        builtin = 'OpenAI.Codex' in cmd_s or 'cua_node' in cmd_s
        m = mcp_item(s, cd, '', True, '' if builtin else ck, folder=C, origin='builtin' if builtin else 'global')
        if builtin:
            m['scope'] = 'Встроен в Codex'
        else:
            m['key'] = ck
        mcp.append(m)
    for ns, (desc, chars) in (seen.get('namespaces') or {}).items() if seen else []:
        n = norm(ns)
        hit = next((m for m in mcp if norm(m['name']) == n), None)
        if hit:
            hit['tokens'] = max(hit['tokens'], tok(chars) if isinstance(chars, str) else 0)
            continue
        mcp.append(item('mcp', ns.replace('mcp__', ''), desc=clean(desc, 300),
                   scope='Встроен в Codex', origin='builtin', tokens=tok(chars) if isinstance(chars, str) else 0, tools=[]))
    hooks = []
    for h in hook_state:
        plug, _, rest = str(h).partition(':')
        f, _, ev = rest.partition(':')
        name, _, market = plug.partition('@')
        d = codex_plugin_dir(name, market)
        p = None
        if d and f:
            try:
                cand = (d/f).resolve()
                if cand.is_relative_to(d.resolve()) and safe_is_file(cand):
                    p = cand
            except (OSError, ValueError):
                pass
        hooks.append(item('hook', ev.split(':')[0] or rest, p or '', scope='Плагин '+name, plugin=name, origin=plug_origins.get(name, 'global'), key=reg(
            p, False) if p else '', desc=f, size=tok(read(p)) if p else 0, logo=plug_logos.get(name, '')))
    if safe_is_file(C/'hooks.json'):
        hooks.append(item('hook', 'hooks.json', C/'hooks.json', scope='Глобальный', origin='global',
                     key=reg(C/'hooks.json', True), size=tok(read(C/'hooks.json'))))
    project(cwd, ['AGENTS.override.md', 'AGENTS.md'], [], rules, skills, hooks)
    budget = as_int(conf.get('project_doc_max_bytes', 32768))
    for r in rules:
        if r['ruleScope'] != 'project':
            continue
        size = len(r['text'].encode('utf-8'))
        if size > budget:
            r['state'] = 'partial' if budget > 0 else 'limit'
        budget = max(0, budget-size)
    if cwd and Path(cwd).is_absolute():
        for folder in (Path(cwd), *Path(cwd).parents):
            if folder == H or folder.parent == folder:
                break
            for p in (folder/'.agents'/'skills').glob('*/SKILL.md'):
                if not any(canon(x['path']) == canon(p) for x in skills):
                    skills.append(skill_file(p, 'Проект · '+folder.name, origin='project'))
            if (folder/'.git').exists():
                break
    return dict(rules=rules, skills=skills, plugins=plugins, mcp=mcp, hooks=hooks)


def claude_inventory(cwd, seen=None):
    settings = jload(L/'settings.json')
    sk = reg(L/'settings.json', True)
    rules = [rule(p, 'Глобальное (ваше)', origin='global') for p in (L/'CLAUDE.md',) if safe_is_file(p)]
    skills = [skill_file(p, 'Глобальный', origin='global')
              for p in sorted((L/'skills').glob('*/SKILL.md'))] if (L/'skills').is_dir() else []
    plugins, mcp, hooks = [], [], []
    enabled = as_dict(settings.get('enabledPlugins'))
    for key, inst in as_dict(jload(L/'plugins'/'installed_plugins.json').get('plugins')).items():
        name = str(key).split('@')[0]
        entry = as_dict(inst[0] if isinstance(inst, list) and inst else inst)
        raw_path = str(entry.get('installPath') or '').strip()
        d = Path(raw_path) if raw_path else None
        on = bool(enabled.get(key, True))
        p_origin = 'project' if str(entry.get('scope') or '').lower() in ('project', 'local') else 'global'
        logo = find_logo(d, name=name) if d else ''
        ps = [skill_file(p, 'Плагин '+name, name, logo=logo, origin=p_origin)
              for p in sorted(d.glob('skills/*/SKILL.md'))] if d and d.is_dir() else []
        for x in ps:
            x['state'] = x['state'] if on else 'off'
        skills += ps
        servers = as_dict(jload(d/'.mcp.json').get('mcpServers')) if d and d.is_dir() else {}
        for s, c in servers.items():
            mcp.append(mcp_item(s, c, name, on, sk, logo=logo, folder=d, origin=p_origin))
        plugins.append(item('plugin', name, d or '', id=name, scope=str(entry.get('version') or ''), origin=p_origin, state='on' if on else 'off', config=sk, parts=dict(
            skills=len(ps), mcp=len(servers), rules=0, hooks=0), servers=list(servers), logo=logo))
    cj = H/'.claude.json'
    data = jload(cj)
    ck = reg(cj, True)
    seen_mcp = {norm(m['name']) for m in mcp}

    def add_mcp(src, cfgk, org='global'):
        for s, c in as_dict(src).items():
            if norm(s) not in seen_mcp:
                seen_mcp.add(norm(s))
                mcp.append(mcp_item(s, c, '', True, cfgk, origin=org))
    add_mcp(data.get('mcpServers'), ck, 'global')
    if cwd:
        ncwd = os.path.normcase(os.path.normpath(str(cwd)))
        for pk, pv in as_dict(data.get('projects')).items():
            if os.path.normcase(os.path.normpath(str(pk))) == ncwd:
                add_mcp(as_dict(pv).get('mcpServers'), ck, 'project')
        if safe_is_file(Path(cwd)/'.mcp.json'):
            add_mcp(jload(Path(cwd)/'.mcp.json').get('mcpServers'), reg(Path(cwd)/'.mcp.json', True), 'project')
    for ev in as_dict(settings.get('hooks')):
        hooks.append(item('hook', ev, L/'settings.json', scope='Глобальный', origin='global', key=sk))
    project(cwd, ['CLAUDE.md', 'CLAUDE.local.md'], ['.claude'], rules, skills, hooks, plugins)
    return dict(rules=rules, skills=skills, plugins=plugins, mcp=mcp, hooks=hooks)


PARSE = {'Codex': codex_session, 'Antigravity': agy_session, 'Claude Code': claude_session}
INVENTORY = {'Codex': codex_inventory, 'Antigravity': agy_inventory, 'Claude Code': claude_inventory}


def parsed(app, path):
    st = safe_stat(path)
    if not st:
        return blank()
    key = (app, str(path))
    sig = (st.st_mtime_ns, st.st_size, st.st_ino)
    cached = CACHE.get(key)
    if cached and cached[0] == sig:
        return cached[1]
    # Keep unfinished calls across appends. Verify the old prefix before reusing it.
    try:
        stream = open(path, 'rb')
    except OSError:
        return blank()
    with stream as f:
        offset = 0
        s = blank()
        digest = hashlib.sha256()
        if cached and cached[0][2] == sig[2] and cached[0][1] < sig[1] and cached[2]:
            left = cached[0][1]
            while left:
                chunk = f.read(min(left, 262144))
                if not chunk:
                    break
                digest.update(chunk)
                left -= len(chunk)
            if not left and digest.digest() == cached[2]:
                offset = cached[0][1]
                s = cached[1]
            else:
                f.seek(0)
                digest = hashlib.sha256()
        data = f.read(sig[1]-offset)
        digest.update(data)

    def records():
        for line in data.decode('utf-8-sig', errors='replace').split('\n'):
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict):
                yield obj
    CACHE.pop(key, None)
    PARSE[app](path, s, records())
    if len(CACHE) >= 32:
        CACHE.pop(next(iter(CACHE)))
    # An unterminated record may still be changing. Replay on the next append.
    CACHE[key] = (sig, s, digest.digest() if data.endswith(b'\n') else None)
    return s

# ---------------- Report Assembly ----------------


def limit_for(model, s, overrides):
    m = str(model or '')
    if 4000 <= as_int(overrides.get(m)) <= 10000000:
        return as_int(overrides[m]), False
    if s['limit']:
        return s['limit'], False
    ml = m.lower()
    return next((v for k, v in LIMITS if k in ml), 200000), True


def session_instructions(app, s, inv):
    out = []
    if s['blocks']:
        for name, b in s['blocks'].items():
            kind = {'rules': 'rule', 'skills': 'catalog', 'tools': 'schema'}.get(b['kind'], b['kind'])
            archived = b.get('historical', False)
            role = b.get('role', '')
            sub = 'До сжатия · архив' if archived else 'В журнале модели'
            if role:
                sub += ' · '+role
            # A combined prompt can contain several files. Never pick an editor by basename.
            norm_b = b['text'].replace('\r\n', '\n')
            matches = [r for r in inv['rules'] if r.get('text', '').strip() and
                       r['text'].replace('\r\n', '\n').strip() in norm_b] if kind == 'rule' else []
            r = matches[0] if len(matches) == 1 else {}
            org = r.get('origin', '') if kind == 'rule' else ''
            if kind == 'rule' and len(matches) > 1:
                scopes = list(dict.fromkeys(x.get('originLabel', '') for x in matches if x.get('originLabel')))
                if scopes:
                    sub += ' · ' + ' + '.join(scopes)
            out.append(dict(kind=kind, name=name, sub=sub, ruleScope=r.get('ruleScope', 'unknown'),
                            origin=org, originLabel=origin_label(org, kind) if org else '',
                            tokens=tok(b['text']), exact=False, fileKey=r.get('key', ''), filePath=r.get('path', ''),
                            text=clean(b['text'], 50000), historical=archived))
        return out
    # For harnesses whose logs omit initial system blocks (Antigravity / Claude Code),
    # assemble active disk instructions and estimate built-in baseline from first turn.
    disk_tok = 0
    for r in inv.get('rules', []):
        if r.get('state') != 'on':
            continue
        t = r.get('tokens', 0)
        disk_tok += t
        out.append(dict(kind='rule', name=r['name'], sub=(r.get('scope') or 'Правила')+' · на диске',
                        ruleScope=r.get('ruleScope', 'global'), origin=r.get('origin', ''),
                        originLabel=r.get('originLabel', ''), logo=r.get('logo', ''),
                        tokens=t, exact=False, fileKey=r.get('key', ''), filePath=r.get('path', ''),
                        text=clean(r.get('text') or read(Path(r['path'])) if r.get('path') else '', 50000), historical=False))
    on_skills = [x for x in inv.get('skills', []) if x.get('state') == 'on']
    if on_skills:
        sk_tok = sum(x.get('tokens', 0) for x in on_skills)
        disk_tok += sk_tok
        preview = '\n'.join(f"- {x['name']} ({x.get('originLabel') or x.get('scope') or ''}): {x.get('desc','')}" for x in on_skills)
        out.append(dict(kind='catalog', name=f'Каталог навыков ({len(on_skills)})',
                        sub='Краткие описания SKILL.md на диске', ruleScope='unknown', origin='', originLabel='',
                        tokens=sk_tok, exact=False, fileKey='', filePath='', text=clean(preview, 50000), historical=False))
    on_mcp = [m for m in inv.get('mcp', []) if m.get('state') == 'on']
    if on_mcp:
        mcp_tok = sum(m.get('tokens', 0) for m in on_mcp)
        disk_tok += mcp_tok
        preview = '\n'.join(f"- {m['name']} ({m.get('originLabel') or m.get('scope') or ''}): {', '.join(m.get('tools') or []) or m.get('desc','')}" for m in on_mcp)
        out.append(dict(kind='schema', name=f'Схемы MCP-серверов ({len(on_mcp)})',
                        sub='Подключённые серверы и их инструменты', ruleScope='unknown', origin='', originLabel='',
                        tokens=mcp_tok, exact=False, fileKey='', filePath='', text=clean(preview, 50000), historical=False))
    for h in inv.get('hooks', []):
        if h.get('state') != 'on':
            continue
        out.append(dict(kind='hook', name=h['name'], sub=(h.get('scope') or 'Хук')+' · на диске',
                        ruleScope='unknown', origin=h.get('origin', ''), originLabel=h.get('originLabel', ''),
                        logo=h.get('logo', ''), tokens=0, exact=False, fileKey=h.get('key', ''), filePath=h.get('path', ''),
                        text=clean(read(Path(h['path'])) if h.get('path') else h.get('desc', ''), 50000), historical=False))
    if s.get('first') and s.get('used') and s['first'] <= s['used']:
        first_msg_tok = tok(s['messages'][0]['text']) if s.get('messages') and s['messages'][0].get('text') else 0
        est_sys = s['first'] - disk_tok - first_msg_tok
        if est_sys > 200:
            out.append(dict(kind='system', name=f'Системный промпт и инструменты {app}',
                            sub='Оценка по первому запросу в журнале', ruleScope='unknown', origin='', originLabel='',
                            tokens=est_sys, exact=False, fileKey='', filePath='',
                            text=f'Журнал {app} не сохраняет встроенный системный промпт в открытом виде.\nОценка получена из объёма первого запроса ({s["first"]} ток.) за вычетом инструкций с диска ({disk_tok} ток.) и первого сообщения ({first_msg_tok} ток.).',
                            historical=False))
    return out


def describe_call(c):
    if c.get('event'):
        return c['sub']
    if c['kind'] == 'error':
        return 'Ошибка шага'
    action = c['sub']
    if c['kind'] == 'skill' and 'SKILL.md' in action:
        action = 'Чтение SKILL.md'
    if c['kind'] == 'rule':
        action = 'Чтение правил'
    if not c['ok']:
        status = 'ошибка'
    elif c.get('returnedSkills'):
        status = 'текст в результате · '+', '.join(c['returnedSkills'])
    elif c.get('received'):
        status = 'есть вывод по порядку' if c.get('ordered') else 'есть результат'
    elif 'received' in c:
        status = 'пустой результат'
    else:
        status = 'вызов в журнале'
    return action+' · '+status


def annotate(inv, s, usage, cwd=''):
    mcp_logos = {}
    for x in inv['skills']:
        keys = {norm(x['name']), norm(x.get('dir', ''))}-{''}
        x['here'] = sum(s['usedSkills'][k] for k in keys)
        x['recent'] = sum(u['usedSkills'][k] for u in usage for k in keys)
    for m in inv['mcp']:
        keys = {norm(m['name']), norm(m.get('full', ''))}-{''}
        m['here'] = sum(s['usedMcp'][k] for k in keys)
        m['recent'] = sum(u['usedMcp'][k] for u in usage for k in keys)
        if m.get('logo'):
            for k in keys:
                mcp_logos[k] = m['logo']
    for p in inv['plugins']:
        own = [x for x in inv['skills'] if x['plugin'] == p['id']] + \
            [m for m in inv['mcp'] if m['plugin'] == p['id']]
        p['here'] = sum(x['here'] for x in own)
        p['recent'] = sum(x['recent'] for x in own)
        p['tokens'] = sum(x['tokens'] for x in own if x['state'] == 'on')
    skill_map = {}
    for x in inv['skills']:
        for k in (norm(x['name']), norm(x.get('dir', ''))):
            if k:
                skill_map[k] = None if k in skill_map and skill_map[k] is not x else x

    def attach_origin(call, org, extra_scope=''):
        if not org:
            return
        lbl = origin_label(org, call['kind'])
        call['origin'] = org
        call['originLabel'] = lbl
        if extra_scope and extra_scope.lower() != lbl.lower():
            call['facts']['Область'] = f'{lbl} · {extra_scope}'
        else:
            call['facts']['Область'] = lbl

    msgs = []
    for m in s['messages']:
        calls = []
        for orig in m['calls']:
            c = dict(orig)
            c['facts'] = dict(orig.get('facts', {}))
            c['sub'] = describe_call(c)
            c['hint'] = ('Оценка по изменению входа между запросами. Может включать другие данные.' if c.get('estimate') == 'delta'
                         else 'Оценка по длине записанного текста. Это не счёт за токены.')
            if c.get('tool'):
                c['hint'] = c['tool']+' · '+c['hint']
            if c.get('ordered'):
                c['hint'] += ' Результат сопоставлен по порядку, без идентификатора.'
            if c['kind'] == 'skill' and not c.get('event'):
                c['hint'] += ' Вывод инструмента не доказывает, что модель получила всю инструкцию или следовала ей.'
            if c['kind'] == 'mcp':
                srv = c['name'].split('·')[0].strip()
                c['logo'] = mcp_logos.get(norm(srv), '') or c.get('logo', '')
            elif c['kind'] == 'skill':
                sk = skill_map.get(norm(c['name'])) if len(c.get('skills', [])) <= 1 else None
                if sk and c.get('filePath') and canon(sk['path']) != canon(c['filePath']):
                    sk = None
                if sk:
                    c['description'] = sk['desc']
                    c['descriptionEn'] = sk.get('descEn', '')
                    c['hint'] = sk['desc']+' '+c['hint']
                    c['fileKey'] = c['fileKey'] or sk['key']
                    c['filePath'] = c['filePath'] or sk['path']
                    c['logo'] = sk.get('logo', '') or c.get('logo', '')
                    attach_origin(c, sk.get('origin', ''), sk.get('scope', ''))
                elif c.get('filePath'):
                    attach_origin(c, infer_origin_from_path(c['filePath'], cwd))
            if c['kind'] == 'skill':
                labels = {norm(n) for n in c.get('skills', [c['name']])}
                for x in inv['skills']:
                    if labels & {norm(x['name']), norm(x.get('dir', ''))}:
                        if c.get('filePath') and canon(c['filePath']) != canon(x['path']):
                            continue
                        x.setdefault('jump', f'{len(msgs)}:{len(calls)}')
                        if not c.get('origin') and x.get('origin'):
                            attach_origin(c, x['origin'], x.get('scope', ''))
                        if c.get('event'):
                            x['inPrompt'] = True
                        if {norm(n) for n in c.get('returnedSkills', [])} & {norm(x['name']), norm(x.get('dir', ''))}:
                            x['returned'] = True
            if c['kind'] == 'mcp':
                for x in inv['mcp']:
                    if norm(srv) in (norm(x['name']), norm(x.get('full', ''))):
                        x.setdefault('jump', f'{len(msgs)}:{len(calls)}')
                        c['inheritedLogo'] = x.get('inheritedLogo',False)
                        attach_origin(c, x.get('origin', ''), x.get('scope', ''))
                        method = c['name'].partition(' · ')[2]
                        if x.get('_toolDir') and method in x.get('tools', []):
                            root = Path(x['_toolDir'])
                            spec = root/(method+'.json')
                            if not spec.is_symlink():
                                meta = jload(spec)
                                own = find_local_icon(root,meta,declared_only=True)
                                if own:
                                    c.update(logo=own,inheritedLogo=False)
                                if meta.get('description'):
                                    c['description']=clean(meta['description'],280)
                                    c['descriptionEn']=c['description']
                        c.setdefault('description',x['desc'])
                        c.setdefault('descriptionEn',x.get('descEn',''))
                        c['hint'] = x['desc']+' '+c['hint']
            if c['kind'] == 'rule':
                matches = [x for x in inv.get('rules', []) if c.get('filePath') and canon(x['path']) == canon(c['filePath'])]
                if len(matches) == 1:
                    attach_origin(c, matches[0].get('origin', ''), matches[0].get('scope', ''))
                elif c.get('filePath'):
                    attach_origin(c, infer_origin_from_path(c['filePath'], cwd))
            if c['kind'] == 'hook':
                hk_matches = [x for x in inv.get('hooks', []) if (c.get('filePath') and x.get('path') and canon(x['path']) == canon(c['filePath'])) or norm(x['name']) == norm(c['name'])]
                if len(hk_matches) == 1:
                    attach_origin(c, hk_matches[0].get('origin', ''), hk_matches[0].get('scope', ''))
                elif c.get('filePath'):
                    attach_origin(c, infer_origin_from_path(c['filePath'], cwd))
            calls.append(c)
        msgs.append(dict(text=m['text'], time=m['time'], ctxAfter=m['ctxAfter'],
                    calls=calls, toolsTokens=sum(c['tokens'] for c in calls if not c.get('event'))))
    for m in inv['mcp']:
        m.pop('_toolDir',None)
    return msgs


def report(app, sid, path, cwd, history, overrides):
    s = parsed(app, path) if path else blank()
    cwd = s['cwd'] or cwd
    usage = [CACHE[(app, p)][1] for p in history if (app, p) in CACHE]
    inv = INVENTORY[app](cwd, s)
    msgs = annotate(inv, s, usage, cwd)
    limit, guess = limit_for(s['model'], s, overrides)
    pct = round(100*s['used']/limit) if s['used'] and limit else None
    inst = session_instructions(app, s, inv)
    base_tok = sum(x['tokens'] for x in inst if not x['historical'])
    if not s['used'] or not base_tok or base_tok > s['used'] or (s['blocks'] and s['compactions']):
        base_tok = None
    ctx = dict(limitSource='Вручную' if s['model'] in overrides else 'Приблизительный лимит' if guess else 'Лимит из журнала', used=s['used'],
               limit=limit, guess=guess, cached=s['cached'], first=s['first'], base=base_tok, pct=pct, model=s['model'], quotas=s['quotas'])
    fp_parts = []
    for group in inv.values():
        for x in group:
            x.pop('text', None)
            st = safe_stat(x['path']) if x.get('path') else None
            if st:
                fp_parts.append(f'{x["path"]}:{st.st_mtime_ns}:{st.st_size}')
    return dict(app=app, id=sid, cwd=cwd, ctx=ctx, instructions=inst, messages=msgs, inv=inv, scanned=len(usage), compactions=s['compactions'], _fp=hashlib.sha1('|'.join(fp_parts).encode('utf-8')).hexdigest()[:12])
