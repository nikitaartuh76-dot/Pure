"""Read-only inspection of Codex, Antigravity, and Claude Code harnesses and sessions."""
import hashlib
import json
import os
import re
from pathlib import Path
from ru_desc import describe
from icon_resolver import find_local_icon, resolve_remote_icon

from parsers.common import (
    FILES, RESERVED_WIN, as_dict, as_int, as_list, blank, canon, clean, jload, jsonl, norm, read, reg, safe_is_file, safe_stat, strip_line_nums, text, tload, tok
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


def origin_label(origin, kind='', subpath=''):
    if origin == 'unknown':
        return 'Источник неизвестен'
    if origin == 'global' and kind in ('plugin', 'mcp'):
        return 'Внешний'
    if origin == 'project':
        return f'Проект · {subpath}' if subpath else 'Из проекта'
    if origin == 'builtin':
        return 'Встроенная' if kind == 'rule' else 'Встроенный'
    if origin == 'global':
        return 'Глобальная' if kind == 'rule' else 'Глобальный'
    return ''


def classification(x):
    """Keep provenance independent of where the component was configured.

    origin is the legacy inventory field. Explicit evidence takes precedence.
    """
    origin = x.get('origin')
    scope = 'project' if origin == 'project' else 'global' if origin in ('global', 'builtin') else 'unknown'
    if origin == 'builtin':
        provider = 'builtin'
    elif origin not in ('global', 'project'):
        provider = 'unknown'
    elif x.get('plugin') or x.get('kind') in ('plugin', 'mcp'):
        provider = 'external'
    else:
        provider = 'user'
    return dict(provider=x.get('provider', provider), appliesTo=x.get('appliesTo', scope))


def shared_classification(items, ambiguous=False):
    # A name collision may still establish one axis, e.g. two external servers.
    result = {}
    for axis in ('provider', 'appliesTo'):
        values = {classification(x)[axis] for x in items}
        result[axis] = next(iter(values)) if len(values) == 1 else 'unknown' if ambiguous or not values else 'mixed'
    return result


def component_label(x):
    provider = {'builtin': 'Встроенный', 'external': 'Внешний', 'user': 'Пользовательский'}
    scope = {'global': 'глобально', 'project': 'в проекте', 'local': 'лично в проекте', 'session': 'в этой сессии'}
    return ' · '.join(filter(None, (provider.get(x['provider'], 'Источник неизвестен'),
                                    scope.get(x['appliesTo'], 'область неизвестна'), x.get('projectSubpath'))))


def _is_global_config(p):
    for root in (G, A, C, L, H/'.agents', H/'.agent'):
        try:
            if p.is_relative_to(root.resolve()):
                return True
        except (OSError, ValueError):
            pass
    return False


def find_project_root(cwd):
    if not cwd:
        return None
    try:
        p = Path(cwd)
        if not p.is_absolute() or not safe_stat(p):
            return None
        cand = p.resolve() if p.is_dir() else p.parent.resolve()
    except (OSError, ValueError):
        return None
    if cand == H or cand == cand.parent or _is_global_config(cand):
        return None
    for b in (cand, *cand.parents):
        if b == H or b == b.parent:
            break
        if (b/'.git').exists():
            return b
    return cand


def project_scope_info(path, cwd=''):
    if not path or not cwd:
        return None
    try:
        p = Path(path).resolve()
    except (OSError, ValueError):
        return None
    if _is_global_config(p):
        return None
    root = find_project_root(cwd)
    if not root or not p.is_relative_to(root):
        return None
    anchor = p if p.is_dir() else p.parent
    # Strip internal harness folders (.agents/skills/foo, .claude/rules, .codex) to find the project folder owning this config.
    cur = anchor
    while cur != root and cur.parent != cur:
        if cur.name in ('.agents', '.agent', '.claude', '.codex'):
            anchor = cur.parent
            break
        cur = cur.parent
    try:
        rel = anchor.relative_to(root).as_posix()
    except ValueError:
        rel = '.'
    if rel == '.':
        return dict(origin='project', subpath='', scope='Проект (корень) · '+root.name, originLabel='Из проекта')
    return dict(origin='project', subpath=rel, scope='Часть проекта · '+rel, originLabel='Проект · '+rel)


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
    if _is_global_config(p):
        return 'global'
    if cwd and project_scope_info(p, cwd):
        return 'project'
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
             origin='', originLabel='', projectSubpath='', state='on', tokens=0, size=0, here=0, recent=0, plugin='', key='', config='', logo='')
    d.update(kw)
    d.update(classification(d))
    if d['origin'] and not d['originLabel']:
        d['originLabel'] = origin_label(d['origin'], kind, d.get('projectSubpath', ''))
    if d['origin'] == 'global' and d['plugin']:
        d['originLabel'] = 'Внешний плагин'
    raw_desc = d.get('desc', '')
    d['descEn'] = clean(d.get('descEn') or _en_desc(kind, d['name'], raw_desc, d['scope'], 'builtin' if d['provider'] == 'builtin' else d['origin']), 300)
    desc_scope = 'Встроен' if kind == 'mcp' and d['provider'] == 'builtin' else d['scope']
    d['desc'] = clean(describe(kind, d['name'], raw_desc, desc_scope), 300)
    if kind == 'mcp' and d['origin'] == 'unknown':
        d['desc'] = 'Сервер указан в журнале. Источник подключения не найден.'
        d['descEn'] = 'Listed in the log. No matching configuration found.'
    return d


def rule(p, scope, plugin='', logo='', rule_scope='global', origin='', subpath=''):
    t = read(p)
    org = origin or ('project' if rule_scope == 'project' else 'global')
    return item('rule', p.name if p.name != 'SKILL.md' else p.parent.name, p, scope=scope, plugin=plugin, ruleScope=rule_scope, origin=org, projectSubpath=subpath, tokens=tok(t), size=tok(t), key=reg(p, org != 'builtin'), text=t, logo=logo, state='on' if t.strip() else 'empty')


def skill_file(p, scope, plugin='', listed=False, logo='', origin='global', subpath=''):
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
    return item('skill', name, p, desc=desc, scope=scope, plugin=plugin, origin=origin, projectSubpath=subpath, state=state, tokens=tok(f'- {name}: {desc} (file: {p})') if state == 'on' else 0, size=tok(t), key=reg(p, True), dir=p.parent.name, logo=sk_logo)


def mcp_item(name, conf, plugin, on, cfgkey='', logo='', folder=None, origin='global', scope='', subpath='', path='', provider=None):
    conf = as_dict(conf)
    url = str(conf.get('serverUrl') or conf.get('url') or '')
    args = as_list(conf.get('args'))
    cmd = url or ' '.join([str(conf.get('command') or '')]+[str(a) for a in args])
    own = find_local_icon(folder, conf, declared_only=True)
    mlogo = own or logo or resolve_remote_icon(name, url=url)
    sc = scope or ('Плагин '+plugin if plugin else ('Проект' if origin == 'project' else 'Ваш конфиг'))
    return item('mcp', name, path, desc=clean(cmd.strip(), 240), plugin=plugin, scope=sc,
                provider=provider or ('builtin' if origin == 'builtin' else 'external'),
                origin=origin, projectSubpath=subpath, state='on' if on and not conf.get('disabled') and conf.get('enabled', True) else 'off', config=cfgkey, tools=[], logo=mlogo, inheritedLogo=bool(logo and not own))


def _dir_scope(b, proj_root):
    try:
        rel = b.resolve().relative_to(proj_root).as_posix()
    except (OSError, ValueError):
        rel = '.'
    if rel == '.':
        return 'Проект (корень) · ' + proj_root.name, ''
    return 'Часть проекта · ' + rel, rel


def project(cwd, names, subs, rules, skills, hooks=None, plugins=None, mcp=None):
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
    seen_m = set()
    bases = [base, *base.parents]
    proj_root = find_project_root(cwd) or base.resolve()
    if 'AGENTS.override.md' in names:
        root = next((b for b in bases if (b/'.git').exists()), base)
        bases = list(reversed(bases[:bases.index(root)+1]))
    for b in bases:
        if b == H or b == b.parent:
            break
        sc, subp = _dir_scope(b, proj_root)
        if 'AGENTS.override.md' in names:
            add_codex_rule(rules, b, sc, 'project', subpath=subp)
            continue
        for n in names:
            p = b/n
            if safe_is_file(p) and canon(p) not in seen_r:
                seen_r.add(canon(p))
                rules.append(rule(p, sc, rule_scope='project', origin='project', subpath=subp))
        for s in subs:
            for p in sorted((b/s/'rules').rglob('*.md')) if (b/s/'rules').is_dir() else []:
                if safe_is_file(p) and canon(p) not in seen_r:
                    seen_r.add(canon(p))
                    rules.append(rule(p, sc, rule_scope='project', origin='project', subpath=subp))
            for p in sorted((b/s/'skills').glob('*/SKILL.md')) if (b/s/'skills').is_dir() else []:
                if safe_is_file(p) and canon(p) not in seen_s:
                    seen_s.add(canon(p))
                    skills.append(skill_file(p, sc, origin='project', subpath=subp))
            if mcp is not None:
                for mf in (b/s/'mcp_config.json', b/'.mcp.json'):
                    if safe_is_file(mf):
                        mk = reg(mf, True)
                        for mn, mc in as_dict(jload(mf).get('mcpServers')).items():
                            if (mf, mn) not in seen_m:
                                seen_m.add((mf, mn))
                                mi = mcp_item(mn, mc, '', True, mk, folder=mf.parent, origin='project', scope=sc, subpath=subp, path=mf)
                                mi['key'] = mk
                                mcp.append(mi)
            if plugins is not None and (b/s/'plugins').is_dir():
                for d in sorted((b/s/'plugins').glob('*')):
                    if d.is_dir() and canon(d) not in seen_p:
                        seen_p.add(canon(d))
                        meta = jload(d/'plugin.json')
                        pname = str(meta.get('name') or d.name)
                        plogo = find_logo(d, meta, name=pname)
                        ps = [skill_file(sp, 'Плагин '+pname, pname, logo=plogo, origin='project', subpath=subp) for sp in sorted(d.glob('skills/*/SKILL.md')) if canon(sp) not in seen_s]
                        pr = [rule(rp, 'Плагин '+pname, pname, logo=plogo, rule_scope='project', origin='project', subpath=subp) for rp in sorted(d.glob('rules/*.md')) if canon(rp) not in seen_r]
                        for sp in ps:
                            seen_s.add(canon(sp['path']))
                        for rp in pr:
                            seen_r.add(canon(rp['path']))
                        skills += ps
                        rules += pr
                        p_servers = []
                        if mcp is not None:
                            for pmf in (d/'mcp_config.json', d/'.mcp.json'):
                                if safe_is_file(pmf):
                                    pmk = reg(pmf, False)
                                    for mn, mc in as_dict(jload(pmf).get('mcpServers')).items():
                                        if (pmf, mn) not in seen_m:
                                            seen_m.add((pmf, mn))
                                            mi = mcp_item(mn, mc, pname, True, '', logo=plogo, folder=d, origin='project', subpath=subp, path=pmf)
                                            mi['key'] = pmk
                                            mcp.append(mi)
                                            p_servers.append(mn)
                        plugins.append(item('plugin', str(meta.get('displayName') or pname), d, id=pname, dir=d.name,
                                            desc=str(meta.get('description') or ''), scope=sc, origin='project', projectSubpath=subp,
                                            key=reg(d/'plugin.json', False) if safe_is_file(d/'plugin.json') else '',
                                            parts=dict(skills=len(ps), mcp=len(p_servers), rules=len(pr), hooks=0), servers=p_servers, logo=plogo))
            if hooks is not None:
                hj = b/s/'hooks.json'
                if safe_is_file(hj) and canon(hj) not in seen_h:
                    seen_h.add(canon(hj))
                    hooks.append(item('hook', 'hooks.json', hj, scope=sc, origin='project', projectSubpath=subp, key=reg(hj, True), size=tok(read(hj))))
                if (b/s/'hooks').is_dir():
                    for p in sorted((b/s/'hooks').glob('*')):
                        if safe_is_file(p) and p.suffix.lower() in ('.json', '.py', '.js', '.ts', '.sh', '.ps1', '.cmd') and canon(p) not in seen_h:
                            seen_h.add(canon(p))
                            hooks.append(item('hook', p.name, p, scope=sc, origin='project', projectSubpath=subp, key=reg(p, True), size=tok(read(p))))
        if (b/'.git').exists():
            break

# ---------------- Inventories ----------------


def agy_inventory(cwd, seen=None):
    cfg = as_dict(jload(G/'config.json').get('plugins'))
    ck = reg(G/'config.json', False)
    rules, skills, plugins, mcp, hooks = [], [], [], [], []
    hj = G/'hooks.json'
    if safe_is_file(hj):
        for group, spec in jload(hj).items():
            for event, commands in as_dict(spec).items():
                if commands:
                    hooks.append(item('hook', event, hj, scope='Глобальный', origin='global',
                                      desc=str(group), key=reg(hj, False)))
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
            m = mcp_item(s, conf, name, on, '', logo=logo, folder=d, origin=p_origin, path=d/'mcp_config.json')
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
                p, False), state=('on' if p == hj else 'unverified') if on else 'off', size=tok(read(p)), logo=logo))
        ver = str(meta.get('version') or '')
        plugins.append(item('plugin', str(meta.get('displayName') or name), d, id=name, dir=d.name, desc=str(meta.get('description') or ''), scope=('Встроен в Antigravity' if builtin else (f'v{ver}' if ver else '')), origin=p_origin, state='on' if on else 'off', config=ck,
                            key=reg(d/'plugin.json', False), parts=dict(skills=len(ps), mcp=len(servers), rules=len(pr), hooks=len(ph)), servers=names, logo=logo))
    gk = reg(G/'mcp_config.json', True)
    for s, conf in as_dict(jload(G/'mcp_config.json').get('mcpServers')).items():
        m = mcp_item(s, conf, '', True, gk, folder=G, origin='global', path=G/'mcp_config.json')
        m['key'] = gk
        td = tooldirs.get(s)
        if td:
            m['tools'] = sorted(f.stem for f in td.glob('*.json'))
            m['_toolDir'] = str(td)
            m['tokens'] = tok(s+' '.join(m['tools']))+10
        mcp.append(m)
    project(cwd, ['GEMINI.md', 'AGENTS.md'], ['.agents', '.agent'], rules, skills, hooks, plugins, mcp)
    return dict(rules=rules, skills=skills, plugins=plugins, mcp=mcp, hooks=hooks)


def codex_plugin_dir(name, market):
    if not all(re.fullmatch(r'[\w.-]+', part) and part not in ('.', '..') for part in (name, market)):
        return None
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


def add_codex_rule(rules, folder, scope, level, subpath=''):
    conf = tload(C/'config.toml')
    fallbacks = as_list(conf.get('project_doc_fallback_filenames')) if level == 'project' else []
    for name in ['AGENTS.override.md', 'AGENTS.md', *fallbacks]:
        if not isinstance(name, str) or not name or Path(name).name != name:
            continue
        p = folder/name
        if safe_is_file(p) and read(p).strip():
            rules.append(rule(p, scope, rule_scope=level, subpath=subpath))
            return
    # Keep an existing blank instruction file editable without counting it as loaded.
    default = folder / 'AGENTS.md'
    if safe_is_file(default) and not read(default).strip():
        rules.append(rule(default, scope, rule_scope=level, subpath=subpath))


def codex_market_origin(market):
    return 'builtin' if market.lower() in ('openai-bundled', 'openai-primary-runtime', 'system', 'builtin') else 'global'


def codex_builtin_server(conf):
    command = str(as_dict(conf).get('command') or '')
    return bool(re.search(r'(?i)[\\/]WindowsApps[\\/]OpenAI\.Codex_[^\\/]+[\\/]app[\\/]resources[\\/]', command))


def codex_inventory(cwd, seen):
    conf = tload(C/'config.toml')
    ck = reg(C/'config.toml', True)
    rules = []
    add_codex_rule(rules, C, 'Глобальное (ваше)', 'global')
    plug_logos = {}
    plug_origins = {}
    plugins_raw = []
    project_dirs = []
    configs = [(conf, ck, None)]
    if cwd and Path(cwd).is_absolute():
        root = find_project_root(cwd) or Path(cwd).resolve()
        for folder in (Path(cwd), *Path(cwd).parents):
            if folder == H or folder.parent == folder:
                break
            sc, subp = _dir_scope(folder, root)
            pt = folder/'.codex'/'config.toml'
            settings, pk = {}, ''
            if safe_is_file(pt):
                settings, pk = tload(pt), reg(pt, True)
                configs.append((settings, pk, subp))
            project_dirs.append((folder, sc, subp, settings, pk))
            if (folder/'.git').exists():
                break
    for settings, config_key, subpath in configs:
        for key, v in as_dict(settings.get('plugins')).items():
            plugins_raw.append((str(key), as_dict(v).get('enabled', True), config_key, subpath))
    packages = {}
    for key, _, _, _ in plugins_raw:
        name, _, market = key.partition('@')
        plug_origins[name] = codex_market_origin(market)
        if key in packages:
            continue
        d = codex_plugin_dir(name, market)
        meta = jload(d/'.codex-plugin'/'plugin.json') if d else {}
        plug_logos[name] = find_logo(d, meta, name=name)
        packages[key] = (d, meta, plug_logos[name])
    skills = []
    if seen and seen.get('skills'):
        shared_root = H/'.agents'
        for name, path in seen['skills']:
            p = Path(path)
            m = re.search(r'plugins[\\/]cache[\\/]([^\\/]+)[\\/]([^\\/]+)', str(p))
            plugin = m.group(2) if m else name.split(':')[0] if ':' in name else ''
            try:
                rp = p.resolve()
                in_shared = rp.is_relative_to(shared_root.resolve())
            except (OSError, ValueError):
                in_shared = False
            proj_info = project_scope_info(p, cwd) if cwd else None
            subp = ''
            if proj_info:
                scope = proj_info['scope']
                s_origin = 'project'
                subp = proj_info['subpath']
            elif plugin:
                scope = 'Плагин '+plugin
                s_origin = codex_market_origin(m.group(1)) if m else plug_origins.get(plugin, 'unknown')
            elif '.system' in p.parts:
                scope = 'Системный Codex'
                s_origin = 'builtin'
            elif in_shared:
                scope = 'Общий ~/.agents'
                s_origin = 'global'
            else:
                scope = 'Глобальный'
                s_origin = 'global'
            it = skill_file(p, scope, plugin, True, logo=plug_logos.get(plugin, ''), origin=s_origin, subpath=subp) if safe_is_file(p) else item(
                'skill', name, p, state='broken', desc='Файл SKILL.md не найден на диске.', plugin=plugin, scope=scope, origin=s_origin, projectSubpath=subp)
            it['listed'] = True
            if plugin and not proj_info:
                locations = [sub for key, _, _, sub in plugins_raw if key.partition('@')[0] == plugin
                             and (not m or key.partition('@')[2] == m.group(1))]
                if locations and None not in locations:
                    it.update(origin='project', appliesTo='project', projectSubpath=locations[0])
            it['name'] = name
            it['tokens'] = tok(f'- {name}: {it["desc"]} (file: {path})') if it['state'] == 'on' else 0
            skills.append(it)
    known_paths = {os.path.normcase(x['path']) for x in skills}
    for root, scope, org in [(C/'skills', 'Глобальный', 'global'), (H/'.agents'/'skills', 'Общий ~/.agents', 'global'), (C/'skills'/'.system', 'Системный Codex', 'builtin')]:
        for p in sorted(root.glob('*/SKILL.md')) if root.is_dir() else []:
            if os.path.normcase(str(p)) not in known_paths:
                skills.append(skill_file(p, scope, origin=org))
    plugins = []
    mcp = []
    hook_state = as_dict(as_dict(conf.get('hooks')).get('state'))
    for key, on, config_key, subpath in plugins_raw:
        name, _, market = key.partition('@')
        d, meta, logo = packages[key]
        local = subpath is not None
        p_origin = codex_market_origin(market)
        area = 'project' if local else 'global'
        own = [s for s in skills if s['plugin'] == name and s['appliesTo'] == area and s['projectSubpath'] == (subpath or '')]
        if d:
            paths = {os.path.normcase(s['path']) for s in own}
            ps = [skill_file(p, 'Плагин '+name, name, listed=on, logo=logo, origin=p_origin, subpath=subpath or '')
                  for p in sorted(d.glob('skills/*/SKILL.md')) if os.path.normcase(str(p)) not in paths]
            for x in ps:
                x['appliesTo'] = area
            skills += ps
            own += ps
        if not on:
            for x in own:
                x['state'] = 'off'
        hookn = sum(1 for h in hook_state if not local and str(h).startswith(str(key)+':'))
        servers = {}
        if d:
            declaration = meta.get('mcpServers')
            inline = isinstance(declaration, dict)
            source = d/'.codex-plugin'/'plugin.json' if inline else d/'.mcp.json'
            servers = as_dict(declaration if inline else jload(source).get('mcpServers'))
            for server, options in servers.items():
                entry = mcp_item(server, options, name, on, logo=logo, folder=d, origin=p_origin, path=source, subpath=subpath or '')
                entry['appliesTo'] = area
                entry['key'] = reg(source, False)
                mcp.append(entry)
        iface = as_dict(meta.get('interface'))
        plugins.append(item('plugin', str(iface.get('displayName') or meta.get('name') or name), d or '', id=name, tomlKey='' if local else key,
                            appliesTo=area, projectSubpath=subpath or '', desc=str(meta.get('description') or iface.get('shortDescription') or ''),
                            scope=market, origin=p_origin, state='on' if on else 'off', config=config_key,
                            key=reg(d/'.codex-plugin'/'plugin.json', False) if d and safe_is_file(d /
                                                                                                  '.codex-plugin'/'plugin.json') else config_key,
                            parts=dict(skills=len(own), mcp=len(servers), rules=0, hooks=hookn), servers=list(servers), logo=logo))
    for s, c in as_dict(conf.get('mcp_servers')).items():
        cd = as_dict(c)
        builtin = codex_builtin_server(cd)
        m = mcp_item(s, cd, '', True, '' if builtin else ck, folder=C, origin='builtin' if builtin else 'global', path=C/'config.toml')
        if builtin:
            m['scope'] = 'Встроен в Codex'
        else:
            m['key'] = ck
        mcp.append(m)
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
        if not market:
            continue
        enabled = next((on for k, on, _, sub in plugins_raw if k == plug and sub is None), None)
        state = 'off' if enabled is False else 'on' if enabled and p else 'unverified'
        hooks.append(item('hook', ev.split(':')[0] or rest, p or '', scope='Плагин '+name, plugin=name,
                          state=state, origin=codex_market_origin(market), key=reg(
            p, False) if p else '', desc=f, size=tok(read(p)) if p else 0, logo=plug_logos.get(name, '')))
    if safe_is_file(C/'hooks.json'):
        hooks.append(item('hook', 'hooks.json', C/'hooks.json', scope='Глобальный', origin='global',
                     key=reg(C/'hooks.json', True), size=tok(read(C/'hooks.json'))))
    project(cwd, ['AGENTS.override.md', 'AGENTS.md'], [], rules, skills, hooks)
    for folder, sc, subp, settings, pk in project_dirs:
        hj = folder/'.codex'/'hooks.json'
        if safe_is_file(hj):
            hooks.append(item('hook', hj.name, hj, scope=sc, origin='project', projectSubpath=subp,
                              key=reg(hj, False), size=tok(read(hj))))
    budget = as_int(conf.get('project_doc_max_bytes', 32768))
    for r in rules:
        if r['ruleScope'] != 'project':
            continue
        size = len(r['text'].encode('utf-8'))
        if size > budget:
            r['state'] = 'partial' if budget > 0 else 'limit'
        budget = max(0, budget-size)
    for folder, sc, subp, settings, pk in project_dirs:
        for p in (folder/'.agents'/'skills').glob('*/SKILL.md'):
            if not any(canon(x['path']) == canon(p) for x in skills):
                skills.append(skill_file(p, sc, origin='project', subpath=subp))
        pt = folder/'.codex'/'config.toml'
        for s, c in as_dict(settings.get('mcp_servers')).items():
            mi = mcp_item(s, c, '', True, '', folder=pt.parent, origin='project', scope=sc, subpath=subp,
                          path=pt, provider='builtin' if codex_builtin_server(c) else 'external')
            mi['key'] = pk
            mcp.append(mi)
    for ns, (desc, chars) in (seen or {}).get('namespaces', {}).items():
        hits = [m for m in mcp if norm(m['name']) == norm(ns)]
        if not hits:
            hits = [item('mcp', ns.removeprefix('mcp__'), desc=clean(desc, 300),
                         scope='В журнале модели', origin='unknown', tools=[])]
            mcp.extend(hits)
        if len(hits) == 1:
            hits[0]['listed'] = True
            hits[0]['tokens'] = tok(chars) if isinstance(chars, str) else 0
    return dict(rules=rules, skills=skills, plugins=plugins, mcp=mcp, hooks=hooks)


def claude_inventory(cwd, seen=None):
    settings = jload(L/'settings.json')
    sk = reg(L/'settings.json', True)
    rules = [rule(p, 'Глобальное (ваше)', origin='global') for p in (L/'CLAUDE.md',) if safe_is_file(p)]
    rules.extend(rule(p, 'Глобальное (ваше)', origin='global') for p in sorted((L/'rules').rglob('*.md')) if safe_is_file(p))
    skills = [skill_file(p, 'Глобальный', origin='global')
              for p in sorted((L/'skills').glob('*/SKILL.md'))] if (L/'skills').is_dir() else []
    plugins, mcp, hooks = [], [], []
    enabled = as_dict(settings.get('enabledPlugins'))
    installed = as_dict(jload(L/'plugins'/'installed_plugins.json').get('plugins'))
    for key, entry in ((key, as_dict(record)) for key, inst in installed.items()
                       for record in (inst if isinstance(inst, list) else [inst])):
        name = str(key).split('@')[0]
        if entry.get('projectPath') and (not cwd or not Path(cwd).is_relative_to(str(entry['projectPath']))):
            continue
        start = len(mcp)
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
            mcp.append(mcp_item(s, c, name, on, sk, logo=logo, folder=d, origin=p_origin, path=d/'.mcp.json'))
        plugins.append(item('plugin', name, d or '', id=name, scope=str(entry.get('version') or ''), origin=p_origin, state='on' if on else 'off', config=sk, parts=dict(
            skills=len(ps), mcp=len(servers), rules=0, hooks=0), servers=list(servers), logo=logo))
        if entry.get('scope') == 'local':
            for child in [plugins[-1], *ps, *mcp[start:]]:
                child['appliesTo'] = 'local'
    cj = H/'.claude.json'
    data = jload(cj)
    ck = reg(cj, True)

    def add_mcp(src, cfgk, org='global', scope='', subpath='', path=''):
        for s, c in as_dict(src).items():
            mi = mcp_item(s, c, '', True, cfgk, origin=org, scope=scope, subpath=subpath, path=path)
            mcp.append(mi)
    add_mcp(data.get('mcpServers'), ck, 'global', path=cj)
    for ev in as_dict(settings.get('hooks')):
        hooks.append(item('hook', ev, L/'settings.json', scope='Глобальный', origin='global', key=sk))
    if cwd and Path(cwd).is_absolute():
        proj_root = find_project_root(cwd) or Path(cwd).resolve()
        projects_map = {os.path.normcase(os.path.normpath(str(pk))): pv for pk, pv in as_dict(data.get('projects')).items()}
        for folder in (Path(cwd), *Path(cwd).parents):
            if folder == H or folder.parent == folder:
                break
            sc, subp = _dir_scope(folder, proj_root)
            pv = projects_map.get(os.path.normcase(os.path.normpath(str(folder))))
            if pv:
                add_mcp(as_dict(pv).get('mcpServers'), ck, 'project', scope=sc, subpath=subp, path=cj)
            for sf in (folder/'.claude'/'settings.json', folder/'.claude'/'settings.local.json'):
                if safe_is_file(sf):
                    sfk = reg(sf, True)
                    for ev in as_dict(jload(sf).get('hooks')):
                        hooks.append(item('hook', ev, sf, scope=sc, origin='project', projectSubpath=subp, key=sfk))
            if (folder/'.git').exists():
                break
    project(cwd, ['CLAUDE.md', 'CLAUDE.local.md', '.claude/CLAUDE.md'], ['.claude'], rules, skills, hooks, plugins, mcp)
    for entry in rules + hooks + mcp + plugins + skills:
        if entry['appliesTo'] == 'project' and (Path(entry['path']).name in ('CLAUDE.local.md', 'settings.local.json')
                or entry['path'] == str(cj)):
            entry['appliesTo'] = 'local'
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


def collect_origins(items, kind=''):
    order = {'builtin': 0, 'global': 1, 'project': 2}
    seen = {}
    for x in items:
        org = x.get('origin') or ''
        if not org:
            continue
        sub = x.get('projectSubpath', '')
        axes = classification(x)
        key = (org, sub, axes['provider'], axes['appliesTo'])
        if key not in seen:
            seen[key] = dict(origin=org, projectSubpath=sub, originLabel=origin_label(org, kind, sub), **axes)
    return [seen[k] for k in sorted(seen, key=lambda k: (order.get(k[0], 9), k[1]))]


def _codex_rule_origins_from_text(norm_b, cwd=''):
    # Codex logs prefix each AGENTS.md block with "# AGENTS.md instructions" (global) or "... for <dir>" (project/subfolder).
    found = []
    for m in re.finditer(r'(?m)^#\s*AGENTS\.md instructions(?: for ([^\r\n]+))?\s*$', norm_b):
        folder = (m.group(1) or '').strip()
        if not folder:
            found.append(dict(origin='global', projectSubpath='', originLabel=origin_label('global', 'rule')))
            continue
        pinfo = project_scope_info(Path(folder)/'AGENTS.md', cwd) if cwd else None
        if pinfo:
            found.append(dict(origin='project', projectSubpath=pinfo['subpath'], originLabel=pinfo['originLabel']))
        else:
            org = infer_origin_from_path(Path(folder)/'AGENTS.md', cwd) or 'unknown'
            found.append(dict(origin=org, projectSubpath='', originLabel=origin_label(org, 'rule')))
    return collect_origins(found, 'rule')


def session_instructions(app, s, inv, cwd=''):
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
                       '\n'+r['text'].replace('\r\n', '\n').strip()+'\n' in '\n'+norm_b.strip()+'\n'] if kind == 'rule' else []
            headers = _codex_rule_origins_from_text(norm_b, cwd) if kind == 'rule' and app == 'Codex' else []
            if len(headers) > 1:
                matches = []
            elif len(headers) == 1:
                matches = [r for r in matches if r['origin'] == headers[0]['origin']
                           and r['projectSubpath'] == headers[0]['projectSubpath']]
            r = matches[0] if len(matches) == 1 else {}
            org = r.get('origin', '') if kind == 'rule' else ''
            subp = r.get('projectSubpath', '') if kind == 'rule' else ''
            origins = []
            axes = None
            if kind == 'rule' and len(matches) > 1:
                origins = collect_origins(matches, 'rule')
            elif kind == 'rule' and not matches:
                origins = headers
                if not headers and norm_b.lstrip().startswith('<user_instructions>'):
                    axes = dict(provider='user', appliesTo='session')
            elif kind == 'catalog':
                if any(w in name.lower() for w in ('скилл', 'навык', 'skill')):
                    listed_sk = [x for x in inv.get('skills', []) if x.get('listed')]
                    origins = collect_origins(listed_sk, 'catalog')
                else:
                    origins = collect_origins([x for x in inv.get('mcp', []) if x.get('listed')], 'catalog')
            elif kind == 'schema':
                ns = name.partition(': ')[2].strip() if ': ' in name else ''
                if ns.startswith('mcp__'):
                    hits = [m for m in inv.get('mcp', []) if norm(ns) in (norm(m['name']), norm(m.get('full', '')))]
                    r = hits[0] if len(hits) == 1 else {}
                    axes = shared_classification(hits, ambiguous=True)
                    org, subp = r.get('origin', 'unknown'), r.get('projectSubpath', '')
                    if r and not archived:
                        r['schemaIndex'] = len(out)
                elif ns:
                    org = 'builtin'
            elif kind in ('system', 'developer', 'environment'):
                org = 'builtin'
                if kind == 'environment':
                    axes = dict(provider='builtin', appliesTo='session')
            elif kind == 'memory':
                org = 'global'
            if origins:
                axes = shared_classification(origins)
            if len(origins) == 1 and not org:
                org, subp = origins[0]['origin'], origins[0]['projectSubpath']
                origins = []
            if kind == 'rule' and r:
                r.update(inPrompt=True, instructionIndex=len(out))
            out.append(dict(kind=kind, name=name, sub=sub, evidence='log', ruleScope=r.get('ruleScope', org or 'unknown'),
                            plugin=r.get('plugin', ''), origin=org, projectSubpath=subp, origins=origins,
                            originLabel=origin_label(org, kind, subp) if org else '',
                            tokens=tok(b['text']), exact=False, fileKey=r.get('key', '') if kind == 'rule' else '', filePath=r.get('path', ''),
                            text=clean(b['text'], 50000), historical=archived))
            out[-1].update(axes or classification(r or out[-1]))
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
                        ruleScope=r.get('ruleScope', 'global'), plugin=r.get('plugin', ''), **classification(r),
                        origin=r.get('origin', ''), projectSubpath=r.get('projectSubpath', ''),
                        originLabel=r.get('originLabel', ''), logo=r.get('logo', ''),
                        tokens=t, exact=False, fileKey=r.get('key', ''), filePath=r.get('path', ''),
                        text=clean(r.get('text') or read(Path(r['path'])) if r.get('path') else '', 50000), historical=False))
    on_skills = [x for x in inv.get('skills', []) if x.get('state') == 'on']
    if on_skills:
        sk_tok = sum(x.get('tokens', 0) for x in on_skills)
        disk_tok += sk_tok
        sk_origins = collect_origins(on_skills, 'catalog')
        preview = '\n'.join(f"- {x['name']} ({component_label(x)}): {x.get('desc','')}" for x in on_skills)
        out.append(dict(kind='catalog', name=f'Каталог навыков ({len(on_skills)})',
                        sub='Краткие описания SKILL.md на диске', ruleScope='unknown',
                        origin=sk_origins[0]['origin'] if len(sk_origins) == 1 else '',
                        projectSubpath=sk_origins[0]['projectSubpath'] if len(sk_origins) == 1 else '',
                        originLabel=sk_origins[0]['originLabel'] if len(sk_origins) == 1 else '',
                        origins=sk_origins if len(sk_origins) > 1 else [], **shared_classification(sk_origins),
                        tokens=sk_tok, exact=False, fileKey='', filePath='', text=clean(preview, 50000), historical=False))
    on_mcp = [m for m in inv.get('mcp', []) if m.get('state') == 'on']
    if on_mcp:
        mcp_tok = sum(m.get('tokens', 0) for m in on_mcp)
        disk_tok += mcp_tok
        mcp_origins = collect_origins(on_mcp, 'schema')
        preview = '\n'.join(f"- {m['name']} ({component_label(m)}): {', '.join(m.get('tools') or []) or m.get('desc','')}" for m in on_mcp)
        out.append(dict(kind='schema', name=f'Схемы MCP-серверов ({len(on_mcp)})',
                        sub='Подключённые серверы и их инструменты', ruleScope='unknown',
                        origin=mcp_origins[0]['origin'] if len(mcp_origins) == 1 else '',
                        projectSubpath=mcp_origins[0]['projectSubpath'] if len(mcp_origins) == 1 else '',
                        originLabel=mcp_origins[0]['originLabel'] if len(mcp_origins) == 1 else '',
                        origins=mcp_origins if len(mcp_origins) > 1 else [], **shared_classification(mcp_origins),
                        tokens=mcp_tok, exact=False, fileKey='', filePath='', text=clean(preview, 50000), historical=False))
    for h in inv.get('hooks', []):
        if h.get('state') != 'on':
            continue
        out.append(dict(kind='hook', name=h['name'], sub=(h.get('scope') or 'Хук')+' · на диске',
                        ruleScope='unknown', plugin=h.get('plugin', ''), **classification(h),
                        origin=h.get('origin', ''), projectSubpath=h.get('projectSubpath', ''),
                        originLabel=h.get('originLabel', ''),
                        logo=h.get('logo', ''), tokens=0, exact=False, fileKey=h.get('key', ''), filePath=h.get('path', ''),
                        text=clean(read(Path(h['path'])) if h.get('path') else h.get('desc', ''), 50000), historical=False))
    if s.get('first') and s.get('used') and s['first'] <= s['used']:
        first_msg_tok = tok(s['messages'][0]['text']) if s.get('messages') and s['messages'][0].get('text') else 0
        est_sys = s['first'] - disk_tok - first_msg_tok
        if est_sys > 200:
            out.append(dict(kind='system', name=f'Системный промпт и инструменты {app}',
                            sub='Оценка по первому запросу в журнале', ruleScope='unknown',
                            origin='builtin', originLabel=origin_label('builtin', 'system'), provider='builtin', appliesTo='unknown',
                            tokens=est_sys, exact=False, fileKey='', filePath='',
                            text=f'Журнал {app} не сохраняет встроенный системный промпт в открытом виде.\nОценка получена из объёма первого запроса ({s["first"]} ток.) за вычетом инструкций с диска ({disk_tok} ток.) и первого сообщения ({first_msg_tok} ток.).',
                            historical=False))
    for entry in out:
        entry['evidence'] = 'estimate' if entry['kind'] == 'system' else 'disk'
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


def tool_catalog(s):
    """Only explicit tool definitions count as catalog evidence."""
    catalog = {}
    for block in s['blocks'].values():
        if block.get('kind') != 'tools':
            continue
        try:
            schema = as_dict(json.loads(block['text']))
        except (ValueError, RecursionError):
            continue
        namespace = str(schema.get('name') or '')
        if namespace.startswith('mcp__'):
            continue
        for definition in as_list(schema.get('tools')) or [schema]:
            definition = as_dict(definition)
            name = clean(definition.get('name'), 140)
            if not name or name.startswith('mcp__'):
                continue
            group = namespace if definition is not schema else ''
            catalog[group, name] = agent_tool(name, group, definition)
    return catalog


def agent_tool(name, namespace='', definition=None, known=True):
    x = item('tool', name, origin='builtin' if known else 'unknown', namespace=namespace,
             listed=definition is not None, logOnly=True)
    desc = clean((definition or {}).get('description'), 260)
    x['desc'] = desc or ('Инструмент агента' if known else 'Вызов инструмента в журнале')
    x['descEn'] = desc or ('Agent tool' if known else 'Tool call in the log')
    return x


def record_use(x, event_id, call):
    # One request may touch multiple files in the same plugin.
    uses = x.setdefault('_uses', {})
    uses[event_id] = not call.get('ok', True)
    x.setdefault('useJump', event_id)
    x.setdefault('jump', event_id)


def summarize_inventory(inv):
    """Keep local settings, session context and requests as separate evidence."""
    children = {}
    for group in inv.values():
        for x in group:
            x['inContext'] = bool(x.get('listed') or x.get('inPrompt') or x.get('returned'))
            if x.get('plugin'):
                children.setdefault((x['plugin'], x['provider'], x['appliesTo'], x['projectSubpath']), []).append(x)
    for p in inv['plugins']:
        own = children.get((p['id'], p['provider'], p['appliesTo'], p['projectSubpath']), [])
        p['recent'] = sum(x['recent'] for x in own)
        p['tokens'] = sum(x['tokens'] for x in own if x['state'] == 'on')
        p['contextParts'] = [x['name'] for x in own if x['inContext']]
        p['usedParts'] = [x['name'] for x in own if x.get('_uses')]
        p['inContext'] = bool(p['contextParts'])
        events = {k: failed for x in own for k, failed in x.get('_uses', {}).items()}
        if events:
            first = min(events, key=lambda k: tuple(map(int, k.split(':'))))
            p.update(_uses=events, useJump=first, jump=first)
    for group in inv.values():
        for x in group:
            events = x.pop('_uses', {})
            x['here'] = len(events)
            x['failed'] = sum(events.values())


def annotate(inv, s, usage, cwd=''):
    tools = tool_catalog(s)
    logged = {}
    pending_hooks = {}

    def log_entry(kind, name, axes, path=''):
        # A session can outlive a file or a connection. Never link an ambiguous
        # event to an arbitrary configuration or offer to edit that configuration.
        key = (kind, name, path, axes['provider'], axes['appliesTo'])
        if key not in logged:
            entry = item(kind, name, origin='unknown', logOnly=True, state='logged', **axes)
            entry.update(desc='Запись журнала без однозначной связи с настройками.',
                         descEn='Log entry without a unique configuration match.', recordedPath=path)
            logged[key] = entry
        return logged[key]

    mcp_logos = {}
    servers = {}
    for m in inv['mcp']:
        for key in {norm(m['name']), norm(m.get('full', ''))}-{''}:
            servers.setdefault(key, []).append(m)
    for x in inv['skills']:
        keys = {norm(x['name']), norm(x.get('dir', ''))}-{''}
        x['recent'] = sum(u['usedSkills'][k] for u in usage for k in keys)
    for m in inv['mcp']:
        keys = {norm(m['name']), norm(m.get('full', ''))}-{''}
        keys = {k for k in keys if len(servers[k]) == 1}
        m['recent'] = sum(u['usedMcp'][k] for u in usage for k in keys)
        if m.get('logo'):
            for k in keys:
                mcp_logos[k] = m['logo']
    skill_map = {}
    for x in inv['skills']:
        for k in (norm(x['name']), norm(x.get('dir', ''))):
            if k:
                skill_map[k] = None if k in skill_map and skill_map[k] is not x else x

    def attach_origin(call, entry):
        origin = entry.get('origin') or 'unknown'
        subpath = entry.get('projectSubpath', '')
        call.update(origin=origin, originLabel=origin_label(origin, call['kind'], subpath),
                    projectSubpath=subpath, plugin=entry.get('plugin', ''), **classification(entry))

    def attach_path_origin(call):
        fp = call.get('filePath')
        if not fp:
            return
        pinfo = project_scope_info(fp, cwd)
        if pinfo:
            attach_origin(call, dict(origin='project', projectSubpath=pinfo['subpath']))
        else:
            attach_origin(call, dict(origin=infer_origin_from_path(fp, cwd)))

    for ns in s.get('namespaces', {}):
        hits = servers.get(norm(ns), [])
        if len(hits) > 1:
            log_entry('mcp', ns.removeprefix('mcp__'), shared_classification(hits, ambiguous=True))['listed'] = True

    def note_tool(call, event_id):
        if call.get('event') or call['kind'] == 'mcp':
            return
        name = call.get('functionName') or call.get('tool', '')
        if not name or name.startswith('mcp__'):
            return
        ns = call.get('namespace', '')
        candidates = [x for (group, method), x in tools.items() if method == name and (not ns or ns == group)]
        if len(candidates) == 1:
            tool = candidates[0]
        else:
            known = call['kind'] in ('cmd', 'file_read', 'file_edit', 'search', 'plan', 'agent', 'skill', 'rule')
            known = known or name in ('exec', 'wait', 'write_stdin', 'request_user_input', 'list_agents')
            if (ns, name) not in tools:
                tools[ns, name] = agent_tool(name, ns, known=known)
            tool = tools[ns, name]
        record_use(tool, event_id, call)
        # A shell command or a file is not itself a globally configured tool.
        if call['kind'] == 'tool':
            attach_origin(call, tool)
        else:
            call['toolOrigin'] = classification(tool)

    msgs = []
    for m in s['messages']:
        calls = []
        for orig in m['calls']:
            c = dict(orig)
            paths = c.pop('readPaths', [])
            event_id = f'{len(msgs)}:{len(calls)}'
            note_tool(c, event_id)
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
            if c['kind'] in ('system', 'environment', 'developer'):
                attach_origin(c, dict(origin='builtin', appliesTo='session' if c['kind'] == 'environment' else 'global'))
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
                    attach_origin(c, sk)
                elif c.get('filePath'):
                    attach_path_origin(c)
            if c['kind'] == 'skill':
                labels = {norm(n) for n in c.get('skills', [c['name']])}
                requested = {canon(Path(cwd)/p) for p in paths if Path(p).name.lower() == 'skill.md'}
                hits = [x for x in inv['skills'] if labels & {norm(x['name']), norm(x.get('dir', ''))}
                        and (not c.get('filePath') or canon(c['filePath']) == canon(x['path']))
                        and (not requested or not x['path'] or canon(x['path']) in requested)]
                if len(hits) > 1:
                    c.update(shared_classification(hits, ambiguous=len(labels) == 1))
                    if len(labels) == 1 and len(requested) <= 1:
                        hits = []
                        c['origin'] = 'unknown'
                    else:
                        c['origins'] = collect_origins(hits, 'skill')
                if not hits:
                    hits = [log_entry('skill', c['name'], classification(c), c.get('filePath', ''))]
                for x in hits:
                    x.setdefault('jump', event_id)
                    if len(hits) == 1:
                        attach_origin(c, x)
                    if c.get('event'):
                        x['inPrompt'] = True
                    else:
                        record_use(x, event_id, c)
                    if {norm(n) for n in c.get('returnedSkills', [])} & {norm(x['name']), norm(x.get('dir', ''))}:
                        x['returned'] = True
            if c['kind'] == 'mcp':
                hits = servers.get(norm(srv), [])
                if srv == 'codex_apps':
                    connector = c['name'].partition(' · ')[2].split(' · ')[0].split('__')[0].split('.')[0]
                    hits = servers.get(norm(srv+'__'+connector), hits)
                if len(hits) != 1:
                    x = log_entry('mcp', srv, shared_classification(hits, ambiguous=True))
                    attach_origin(c, x)
                else:
                    x = hits[0]
                    c['inheritedLogo'] = x.get('inheritedLogo',False)
                    attach_origin(c, x)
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
                record_use(x, event_id, c)
            if c['kind'] in ('file_read', 'rule', 'skill'):
                requested = {canon(Path(cwd)/p) for p in paths if Path(p).suffix.lower() in ('.md', '.txt')}
                if c.get('filePath'):
                    requested.add(canon(c['filePath']))
                matches = [x for x in inv.get('rules', []) if requested and canon(x['path']) in requested]
                if matches and c['kind'] == 'file_read':
                    c['kind'] = 'rule'
                if not c.get('event'):
                    output = c.get('detail', '').partition('── Результат ──\n')[2].replace('\r\n', '\n')
                    plain_out = strip_line_nums(output)
                    for entry in matches:
                        record_use(entry, event_id, c)
                        rule_text = entry.get('text', '').strip().replace('\r\n', '\n')
                        if c.get('ok') and rule_text and (
                                '\n'+rule_text+'\n' in '\n'+output.strip()+'\n'
                                or '\n'+rule_text+'\n' in '\n'+plain_out.strip()+'\n'):
                            entry['returned'] = True
            if c['kind'] == 'rule':
                if c.get('event') and not matches:
                    body = '\n'+c.get('detail', '').replace('\r\n', '\n').strip()+'\n'
                    matches = [r for r in inv['rules'] if r.get('text', '').strip()
                               and '\n'+r['text'].replace('\r\n', '\n').strip()+'\n' in body]
                    headers = _codex_rule_origins_from_text(body, cwd)
                    if headers:
                        matches = [r for r in matches if len(headers) == 1 and
                                   (r['origin'], r['projectSubpath']) == (headers[0]['origin'], headers[0]['projectSubpath'])]
                    if len(matches) == 1:
                        matches[0].update(inPrompt=True, jump=event_id)
                if len(matches) == 1:
                    attach_origin(c, matches[0])
                    c.update(fileKey=matches[0]['key'], filePath=matches[0]['path'])
                elif len(matches) > 1:
                    c.update(shared_classification(matches))
                elif c.get('filePath'):
                    attach_path_origin(c)
                if not matches and not c.get('event'):
                    entry = log_entry('rule', c['name'], classification(c), c.get('filePath', ''))
                    record_use(entry, event_id, c)
            if c['kind'] == 'hook':
                hk_matches = [x for x in inv.get('hooks', []) if (c.get('filePath') and x.get('path') and canon(x['path']) == canon(c['filePath'])) or norm(x['name']) == norm(c['name'])]
                if len(hk_matches) == 1:
                    attach_origin(c, hk_matches[0])
                elif c.get('filePath'):
                    attach_path_origin(c)
                entry = hk_matches[0] if len(hk_matches) == 1 else log_entry('hook', c['name'], classification(c))
                attach_origin(c, entry)
                if c.get('tool') in ('hook_started', 'hook_completed'):
                    key = c.get('hookId') or c['name']
                    if c['tool'] == 'hook_started':
                        pending_hooks.setdefault(key, []).append(event_id)
                    elif pending_hooks.get(key):
                        event_id = pending_hooks[key].pop(0)
                    record_use(entry, event_id, c)
                elif c.get('event'):
                    entry.update(inPrompt=True, jump=event_id)
                else:
                    record_use(entry, event_id, c)
            calls.append(c)
        msgs.append(dict(text=m['text'], time=m['time'], ctxAfter=m['ctxAfter'],
                    calls=calls, toolsTokens=sum(c['tokens'] for c in calls if not c.get('event'))))
    for m in inv['mcp']:
        m.pop('_toolDir',None)
    inv['tools'] = list(tools.values())
    for entry in logged.values():
        inv[{'rule': 'rules', 'skill': 'skills', 'mcp': 'mcp', 'hook': 'hooks'}[entry['kind']]].append(entry)
    summarize_inventory(inv)
    return msgs


def include_read_rules(app, session, inv, cwd):
    # A nested file read is evidence of use, not automatic startup context.
    root = find_project_root(cwd)
    if not root:
        return
    names = {'Codex': {'agents.md', 'agents.override.md'},
             'Antigravity': {'agents.md', 'gemini.md'},
             'Claude Code': {'claude.md', 'claude.local.md'}}[app]
    seen = {canon(r['path']) for r in inv['rules']}
    for msg in session['messages']:
        for call in msg['calls']:
            if call['kind'] not in ('file_read', 'rule') or call.get('event'):
                continue
            for raw in [call.get('filePath'), *call.get('readPaths', [])]:
                if not raw or Path(raw).name.lower() not in names:
                    continue
                p = Path(cwd)/raw
                try:
                    rp = p.resolve()
                    # Compare against resolved parent so Windows 8.3 short paths (e.g. RUNNER~1) pass while symlinks fail.
                    if (not rp.is_relative_to(root) or p.is_symlink() or p.parent.is_symlink()
                            or os.path.normcase(str(rp)) != os.path.normcase(str(p.parent.resolve()/p.name))
                            or not safe_is_file(rp) or canon(rp) in seen):
                        continue
                    info = project_scope_info(rp, cwd)
                    if not info or any(x.startswith('.') for x in rp.relative_to(root).parts[:-1]):
                        continue
                    entry = rule(rp, info['scope'], rule_scope='project', subpath=info['subpath'])
                    entry['state'] = 'manual'
                    inv['rules'].append(entry)
                    seen.add(canon(rp))
                except (ValueError, OSError, RuntimeError):
                    continue


def report(app, sid, path, cwd, history, overrides):
    s = parsed(app, path) if path else blank()
    cwd = s['cwd'] or cwd
    usage = [CACHE[(app, p)][1] for p in history if (app, p) in CACHE]
    inv = INVENTORY[app](cwd, s)
    include_read_rules(app, s, inv, cwd)
    inst = session_instructions(app, s, inv, cwd)
    msgs = annotate(inv, s, usage, cwd)
    limit, guess = limit_for(s['model'], s, overrides)
    pct = round(100*s['used']/limit) if s['used'] and limit else None
    for i, block in enumerate(inst):
        if block['kind'] == 'rule' and block['evidence'] == 'log' and not block.get('filePath'):
            inv['rules'].append(item('rule', block['name'], origin=block.get('origin') or 'unknown',
                                     **classification(block), projectSubpath=block.get('projectSubpath', ''),
                                     instructionIndex=i, logOnly=True, inPrompt=True, inContext=True, tokens=block['tokens']))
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
