"""Shared transcript events, file references and text handling."""
import hashlib
import json
import os
import re
import tomllib
from collections import Counter
from pathlib import Path

CYR = re.compile('[а-яА-ЯёЁ]')
RESERVED_WIN = {'con', 'prn', 'aux', 'nul', 'com1', 'com2', 'com3', 'com4', 'com5', 'com6',
                'com7', 'com8', 'com9', 'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9'}
READONLY_NAMES = {'config.json', 'plugin.json', 'installed_plugins.json', 'mcp_config.json', 'hooks.json'}
EDITABLE_EXTS = {'.md', '.txt', '.json', '.toml', '.py', '.js', '.ts', '.tsx',
                 '.jsx', '.cs', '.html', '.css', '.ps1', '.sh', '.yml', '.yaml', '.xml', '.sql'}
SECRET = re.compile(r'(?i)(bearer\s+|basic\s+|(?<![A-Za-z0-9_.-])["\']?[A-Za-z0-9_.-]*(?:password|passwd|api[_-]?key|secret|access[_-]?token|auth[_-]?token|refresh[_-]?token|session[_-]?token|csrf[_-]?token|bearer[_-]?token|oauth[_-]?token|github[_-]?token|private[_-]?key)[A-Za-z0-9_.-]*["\']?\s*[:=]\s*["\']?)[^\s"\',;\}]+')
URL_CRED = re.compile(r'(?i)(?<![a-z0-9+.-])([a-z][a-z0-9+.-]*://[^/\s:@]+:)([^/\s@]+)(@)')
RAW_SECRET = re.compile(
    r'\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{16,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[baprs]-[0-9A-Za-z-]{10,}|hf_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,})')
PEM_BLOCK = re.compile(r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----')
FILES = {}
TEXT_CACHE = {}
def as_dict(x): return x if isinstance(x, dict) else {}
def as_list(x): return x if isinstance(x, list) else []


def as_int(x):
    if isinstance(x, bool):
        return 0
    if isinstance(x, (int, float)):
        return int(x)
    return 0


def first_line(s, default=''):
    ls = str(s or '').strip().splitlines()
    return ls[0] if ls else default


def norm(name): return re.sub(r'[^a-zа-яё0-9]', '',
                              str(name or '').lower().split(':')[-1].replace('mcp__', ''))


def safe_stat(p):
    try:
        fp = Path(p)
        if fp.stem.lower() in RESERVED_WIN:
            return None
        return fp.stat()
    except (OSError, ValueError):
        return None


def safe_is_file(p):
    try:
        fp = Path(p)
        if fp.stem.lower() in RESERVED_WIN:
            return False
        return fp.is_file()
    except (OSError, ValueError):
        return False


def canon(p):
    try:
        return os.path.normcase(str(Path(p).resolve()))
    except (OSError, ValueError):
        return os.path.normcase(str(p))


def clean(t, n=60000):
    s = str(t or '')
    s = PEM_BLOCK.sub('•••• [PRIVATE KEY] ••••', s)
    s = URL_CRED.sub(r'\1••••\3', s)
    s = SECRET.sub(r'\1••••', s)
    s = RAW_SECRET.sub('••••', s)
    return s[:n]


def tok(s):
    s = str(s or '')
    return round((len(s) + len(CYR.findall(s))) / 3.6) if s else 0


def read(p):
    st = safe_stat(p)
    if not st or st.st_size > 2_000_000:
        return ''
    k = str(p)
    sig = (st.st_mtime_ns, st.st_size)
    hit = TEXT_CACHE.get(k)
    if hit and hit[0] == sig:
        return hit[1]
    try:
        val = Path(p).read_text(encoding='utf-8-sig', errors='replace')
    except OSError:
        return ''
    if len(TEXT_CACHE) >= 256:
        for old in list(TEXT_CACHE)[:128]:
            TEXT_CACHE.pop(old, None)
    TEXT_CACHE[k] = (sig, val)
    return val


def jload(p):
    try:
        val = json.loads(read(p) or '{}')
        return val if isinstance(val, dict) else {}
    except ValueError:
        return {}


def tload(p):
    try:
        val = tomllib.loads(read(p))
        return val if isinstance(val, dict) else {}
    except (tomllib.TOMLDecodeError, ValueError):
        return {}


def jsonl(p):
    try:
        f = open(p, encoding='utf-8-sig', errors='replace')
    except OSError:
        return
    with f:
        for line in f:
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    yield obj
            except ValueError:
                pass


def text(parts):
    if isinstance(parts, str):
        return parts
    if not isinstance(parts, list):
        return ''
    out = []
    for p in parts:
        if isinstance(p, dict) and str(p.get('type') or '').lower() in ('text', 'input_text', 'output_text'):
            v = p.get('text')
            if isinstance(v, str):
                out.append(v)
    return '\n'.join(out)


def reg(p, editable=True):
    try:
        fp = Path(p)
        if fp.is_symlink() or not safe_is_file(fp):
            return ''
        rp = fp.resolve()
        if str(rp).startswith('\\\\') or rp.stem.lower() in RESERVED_WIN:
            return ''
        cp = os.path.normcase(str(rp))
    except (OSError, ValueError):
        return ''
    key = hashlib.sha256(cp.encode('utf-8')).hexdigest()[:16]
    if key in FILES:
        editable = bool(editable) and bool(FILES[key][1])
    elif len(FILES) >= 1024:
        for old in list(FILES)[:256]:
            FILES.pop(old, None)
    FILES[key] = (rp, bool(editable))
    return key


def blank():
    return dict(messages=[], model='', cwd='', used=None, cached=None, limit=None, first=None, quotas={},
                blocks={}, runtime={}, skills=[], namespaces={}, usedSkills=Counter(), usedMcp=Counter(), compactions=0)


def ensure_msg(s, ts=''):
    if not s['messages']:
        s['messages'].append(dict(text='', time=ts, ctxAfter=None, calls=[]))
    return s['messages'][-1]


def resolve_call_file(s, path):
    if not path or str(path).startswith(('\\\\', '//')):
        return '', ''
    try:
        p = Path(str(path))
        if not p.is_absolute() and s.get('cwd'):
            p = Path(s['cwd']) / p
        if not safe_is_file(p):
            return '', str(path)
        editable = p.suffix.lower() in EDITABLE_EXTS and p.name.lower() not in READONLY_NAMES
        return reg(p, editable), str(p)
    except (OSError, ValueError):
        return '', str(path)


def add_call(s, kind, name, sub='', tokens=0, detail='', ok=True, time='', path=''):
    m = ensure_msg(s, time)
    fk, fp = resolve_call_file(s, path)
    c = dict(kind=kind, name=clean(name, 140), sub=clean(sub, 160), tokens=max(0, as_int(tokens)),
             detail=clean(detail, 16000), ok=bool(ok), time=str(time or ''), fileKey=fk, filePath=fp, logo='')
    m['calls'].append(c)
    return c


RULE_NAMES = {'agents.md', 'agents.override.md', 'gemini.md', 'claude.md'}
ACTIONS = {
    'exec': 'Выполнение кода обвязки', 'wait': 'Ожидание результата операции',
    'js': 'Выполнение JavaScript', 'apply_patch': 'Изменение файлов по патчу',
    'send_message_to_user_async': 'Уведомление пользователя',
    'request_user_input_async': 'Запрос уточнения у пользователя',
    'search_web': 'Поиск информации в интернете', 'manage_task': 'Управление задачей',
    'send_message': 'Отправка сообщения', 'schedule': 'Планирование действия',
    'update_steps': 'Обновление плана', 'update_focus': 'Обновление текущей цели',
    'list_dir': 'Просмотр содержимого папки', 'grep_search': 'Поиск текста в файлах',
    'Glob': 'Поиск файлов по шаблону', 'Grep': 'Поиск текста по выражению',
    'TodoWrite': 'Обновление списка задач', 'WebFetch': 'Загрузка страницы',
    'write_stdin': 'Передача ввода запущенному процессу',
}


def context_event(s, name, body, ts, kind='system', origin='Инструкция в журнале'):
    c = add_call(s, kind, name, origin, tok(body), body, True, ts)
    c.update(event=True, received=True)
    return c


def compact(s, body, ts):
    s['compactions'] += 1
    s.update(used=None, cached=None, first=None)
    for block in s['blocks'].values():
        block['historical'] = True
    context_event(s, 'Сжатие контекста', body, ts, 'compact', 'Состав окна до этой точки мог измениться')


def read_for_call(s, c, paths):
    # A path in the arguments is evidence of a request only.
    names = []
    for path in dict.fromkeys(paths):
        p = Path(path)
        if p.name.lower() == 'skill.md':
            sn = p.parent.name
            if sn:
                names.append(sn)
                s['usedSkills'][norm(sn)] += 1
    if names:
        c.update(kind='skill', name=clean(', '.join(names), 140),
                 skills=names, sub='Запрошено чтение SKILL.md')
    elif paths and Path(paths[0]).name.lower() in RULE_NAMES:
        c.update(kind='rule', name=Path(paths[0]).name, sub='Запрошено чтение правил')
    elif paths:
        c.update(kind='file_read', name=clean(Path(paths[0]).name, 140), sub='Чтение файла')
    if len(paths) > 1:
        c['readPaths'] = list(dict.fromkeys(paths))
        c.setdefault('facts', {})['Пути в запросе'] = clean('\n'.join(paths), 600)
    if len(paths) == 1:
        c['fileKey'], c['filePath'] = resolve_call_file(s, paths[0])


def command_reads(cmd):
    # Only inspect explicit read commands. Ignore Test-Path, searches and echoed paths.
    found = []
    # Only literal paths. Shell variables, substitutions and globbing are not resolved.
    for part in re.split(r'[;\r\n|]', cmd):
        match = re.match(r'^\s*(?:get-content|cat|type|gc)\s+(.+)', part, re.I)
        if not match:
            continue
        tokens = re.findall(r"""'[^']*'|"[^"]*"|[^\s,]+""", match[1])
        skip = False
        for token in tokens:
            if skip:
                skip = False
                continue
            if token.startswith('-'):
                skip = token.lower() in ('-encoding', '-first', '-last', '-tail', '-totalcount', '-readcount')
                continue
            path = token.strip("'\"")
            if not path or any(ch in path for ch in '$*?\x60<>(){}') or path.startswith(('//', '\\\\')):
                continue
            if Path(path).suffix.lower() in EDITABLE_EXTS:
                found.append(path)
    return list(dict.fromkeys(found))


LINE_NUM_PREFIX = re.compile(r'(?m)^[ \t]*\d+(?::[ \t]?|→|\t)')


def strip_line_nums(body):
    return LINE_NUM_PREFIX.sub('', str(body or ''))


def result(c, body, bad=False, ordered=False):
    c['ok'] = c['ok'] and not bad
    c['received'] = bool(body.strip())
    if c['kind'] == 'skill' and body and not bad:
        # A combined shell command can return just one of several requested files.
        headers = re.findall(r'(?im)^---[ \t]*\r?\nname:\s*["\x27]?([^\s"\x27]+)', strip_line_nums(body))
        matched = {norm(n) for n in headers}
        c['returnedSkills'] = [n for n in c.get('skills', [c['name']]) if norm(n) in matched]
    c['ordered'] = ordered
    c['tokens'] += tok(body)
    if body:
        preview = clean(body, 16000)
        if len(preview) == 16000:
            preview += '\n… Вывод сокращён в Prism'
        c['detail'] += '\n\n── Результат ──\n' + preview
