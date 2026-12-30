import contextlib
import ctypes
import datetime
import hashlib
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlparse
sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import H, C, G, A, L, FILES, RESERVED_WIN, clean, jsonl, safe_is_file, safe_stat, text
import harness
import session_event

APPDATA = Path(os.environ.get('LOCALAPPDATA') or H)/'PrismInspector'
SETTINGS_FILE = APPDATA/'settings.json'
ICONS_DIR = Path(__file__).resolve().parent/'icons'
ACTIVE = os.getenv('CODEX_THREAD_ID')
UUID_RE = re.compile(r'^[a-fA-F0-9-]{36}$')
sessions = {}
ICONS_CACHE = None
PROMPT_CACHE = {}
SESSION_DIRS = {}
LAST_TASKS = (0.0, {'Codex': False, 'Antigravity': False, 'Claude Code': False})


def running_apps():
    global LAST_TASKS
    now = time.monotonic()
    if now-LAST_TASKS[0] < 30.0:
        return LAST_TASKS[1]
    try:
        tasks = subprocess.check_output(['tasklist.exe', '/fo', 'csv', '/nh'],
                                        creationflags=0x08000000, timeout=3).decode(errors='ignore').lower()
        res = {name: any('"'+exe+'.exe"' in tasks for exe in exes) for name, exes in [
            ('Codex', ['codex']), ('Antigravity', ['antigravity', 'agy', 'antigravity ide']), ('Claude Code', ['claude'])]}
        LAST_TASKS = (now, res)
        return res
    except (OSError, subprocess.SubprocessError):
        return LAST_TASKS[1]


def load_icons():
    global ICONS_CACHE
    if ICONS_CACHE is not None:
        return ICONS_CACHE
    out = {}
    if ICONS_DIR.is_dir():
        for f in ICONS_DIR.glob('*.svg'):
            try:
                s = re.sub(r'<!--.*?-->', '', f.read_text(encoding='utf-8-sig',
                           errors='replace'), flags=re.S).strip()
                if f.stem.startswith('brand-') and 'fill=' not in s:
                    s = s.replace('<svg ', '<svg fill="currentColor" ', 1)
                out[f.stem] = s
            except OSError:
                continue
    ICONS_CACHE = out
    return out


def load_settings():
    try:
        val = json.loads(SETTINGS_FILE.read_text(encoding='utf-8-sig'))
        return val if isinstance(val, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(obj):
    APPDATA.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, indent=2).encode('utf-8')
    with tempfile.NamedTemporaryFile(dir=APPDATA, delete=False) as tmp:
        tmp.write(data)
        tname = tmp.name
    try:
        os.replace(tname, SETTINGS_FILE)
    finally:
        Path(tname).unlink(missing_ok=True)


def local_ok(p):
    try:
        fp = Path(p)
        if not fp.is_absolute() or str(fp).startswith('\\\\') or not fp.drive:
            return None
        if fp.is_symlink() or fp.stem.lower() in RESERVED_WIN:
            return None
        rp = fp.resolve(strict=True)
        if str(rp).startswith('\\\\') or rp.stem.lower() in RESERVED_WIN:
            return None
        if not (rp.is_file() or rp.is_dir()):
            return None
        return rp
    except (OSError, ValueError):
        return None


CODEX_SKIP_PREFIXES = (
    '# AGENTS.md', '<environment_context>', '<user_instructions>',
    '<permissions', '<skills_instructions>', '<app-context>',
    '<tools>', '<multi_agent', '<command_sessions>', '<turn_aborted>',
    '<collaboration_mode>', '<subagent_notification>',
)


def probe_session(app, path):
    """Return (title, is_subagent) from the start of a session transcript."""
    st = safe_stat(path)
    if not st:
        return '', False
    k = (app, str(path))
    sig = (st.st_mtime_ns, st.st_size)
    hit = PROMPT_CACHE.get(k)
    if hit and hit[0] == sig:
        return hit[1]
    val, subagent = '', False
    saw_agy_system = False
    for i, a in enumerate(jsonl(path)):
        if i > 120:
            break
        if app == 'Antigravity':
            t = a.get('type')
            if t == 'SYSTEM_MESSAGE':
                saw_agy_system = True
            elif t == 'USER_INPUT':
                c = str(a.get('content') or '')
                m = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', c, re.S)
                lines = [ln.strip() for ln in (m.group(1) if m else c).splitlines() if ln.strip()]
                if lines:
                    val = clean(lines[0], 80)
                    break
        elif app == 'Codex':
            t = a.get('type')
            p = a.get('payload') if isinstance(a.get('payload'), dict) else {}
            if t == 'session_meta':
                SESSION_DIRS[k] = p.get('cwd') or ''
                src = p.get('source')
                if (isinstance(src, dict) and 'subagent' in src) or (isinstance(src, str) and 'subagent' in src.lower()):
                    subagent = True
                    break
            elif t == 'event_msg' and p.get('type') == 'user_message':
                tx = str(p.get('message') or '').strip()
                if tx and not tx.startswith(CODEX_SKIP_PREFIXES):
                    lines = [ln.strip() for ln in tx.splitlines() if ln.strip()]
                    if lines:
                        val = clean(lines[0], 80)
                        break
            elif t == 'response_item' and p.get('role') == 'user':
                tx = text(p.get('content')).strip()
                if tx and not tx.startswith(CODEX_SKIP_PREFIXES):
                    ls = [ln.strip() for ln in tx.split('# My request:')[-1].splitlines() if ln.strip()]
                    if ls:
                        val = clean(ls[0], 80)
                        break
        elif app == 'Claude Code':
            if a.get('cwd'):
                SESSION_DIRS[k] = a['cwd']
            if a.get('isSidechain') is True:
                subagent = True
                break
            if a.get('type') == 'user' and not a.get('isMeta'):
                msg = a.get('message') if isinstance(a.get('message'), dict) else {}
                tx = text(msg.get('content')).strip()
                if tx and not tx.startswith('<'):
                    lines = [ln.strip() for ln in tx.splitlines() if ln.strip()]
                    if lines:
                        val = clean(lines[0], 80)
                        break
    if app == 'Antigravity' and not val and saw_agy_system:
        subagent = True
    res = (val, subagent)
    if len(PROMPT_CACHE) >= 256:
        for old in list(PROMPT_CACHE)[:128]:
            PROMPT_CACHE.pop(old, None)
    PROMPT_CACHE[k] = (sig, res)
    return res


def first_prompt(app, path):
    return probe_session(app, path)[0]


def _safe_ts(date_str):
    if not isinstance(date_str, str) or not date_str:
        return 0.0
    try:
        return datetime.datetime.fromisoformat(date_str).timestamp()
    except (ValueError, OSError, OverflowError):
        return 0.0


def list_sessions(include_icons=True):
    global LAST_SCAN
    LAST_SCAN = time.monotonic()
    prev = sessions.copy()
    sessions.clear()
    titles = {r['id']: clean(r.get('thread_name'), 120) for r in jsonl(
        C/'session_index.jsonl') if isinstance(r.get('id'), str) and r.get('thread_name')}
    for provider, folder in [('Codex', C/'sessions'), ('Claude Code', L/'projects')]:
        if not folder.is_dir():
            continue
        for f in folder.rglob('*.jsonl'):
            if 'subagents' in f.parts:
                continue
            key = f.stem[-36:]
            if not UUID_RE.fullmatch(key):
                continue
            st = safe_stat(f)
            if not st:
                continue
            prompt, is_sub = probe_session(provider, f)
            if is_sub and key != ACTIVE:
                continue
            title = titles.get(key) or ('Текущая сессия' if key == ACTIVE else '') or prompt or ('Чат · '+key[:8])
            sessions[key] = dict(id=key, app=provider, title=title, time=st.st_mtime, path=str(f), cwd=SESSION_DIRS.get((provider, str(f)), ''))
    err = ''
    db = A/'conversation_summaries.db'
    if safe_is_file(db):
        try:
            with contextlib.closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True, timeout=1)) as d:
                for row in d.execute('select conversation_id,title,last_modified_time,workspace_uris,step_count from conversation_summaries'):
                    try:
                        key, title, date, uris, n = row
                        if not isinstance(key, str) or not UUID_RE.fullmatch(key):
                            continue
                        paths = json.loads(uris or '[]') if isinstance(uris, str) else []
                        if not isinstance(paths, list):
                            paths = []
                        first_uri = str(paths[0]) if paths else ''
                        cwd = unquote(urlparse(first_uri).path).lstrip(
                            '/') if first_uri.startswith('file:///') else ''
                        tr = A/'brain'/key/'.system_generated'/'logs'/'transcript.jsonl'
                        ts = _safe_ts(date)
                        tr_st = safe_stat(tr)
                        if tr_st:
                            ts = max(ts, tr_st.st_mtime)
                        clean_title = clean(title, 120) if isinstance(title, str) and title.strip() else ''
                        prompt, is_sub = probe_session('Antigravity', tr) if (tr_st and not clean_title) else ('', False)
                        if not clean_title and not prompt and not tr_st and not n:
                            continue
                        if not clean_title and is_sub:
                            continue
                        folder_hint = Path(cwd).name if cwd else ''
                        t = clean_title or prompt or (f'Чат ({folder_hint})' if folder_hint else 'Чат · '+key[:8])
                        sessions[key] = dict(id=key, app='Antigravity', title=t, time=ts,
                                             cwd=cwd, steps=n, path=str(tr) if tr_st else '')
                    except Exception:
                        continue
        except Exception:
            err = 'Индекс Antigravity временно занят'
    if (A/'brain').is_dir():
        for tr in (A/'brain').glob('*/.system_generated/logs/transcript.jsonl'):
            key = tr.parts[-4]
            if not UUID_RE.fullmatch(key):
                continue
            tr_st = safe_stat(tr)
            if not tr_st:
                continue
            if key not in sessions:
                old = prev.get(key) or {}
                prompt, is_sub = probe_session('Antigravity', tr)
                if is_sub and not old.get('title'):
                    continue
                sessions[key] = dict(id=key, app='Antigravity', title=old.get('title') or prompt or ('Чат · '+key[:8]),
                                     time=tr_st.st_mtime, cwd=old.get('cwd', ''), path=str(tr))
            elif not sessions[key].get('path'):
                sessions[key]['path'] = str(tr)
                sessions[key]['time'] = max(sessions[key]['time'], tr_st.st_mtime)
    running = running_apps()
    ordered = sorted(sessions.values(), key=lambda x: (x['id'] == ACTIVE, x['time']), reverse=True)
    out = dict(sessions=ordered, running=running, error=err)
    if include_icons:
        out['icons'] = load_icons()
        saved_lang = load_settings().get('lang')
        out['lang'] = saved_lang if saved_lang in ('ru', 'en') else ''
    return out


def codex_sidebar_route(root):
    """Read only the latest local sidebar route, never infer focus from RPC traffic."""
    today = datetime.date.today()
    for day in (today, today - datetime.timedelta(days=1)):
        folder = root / day.strftime('%Y/%m/%d')
        logs = list(folder.glob('codex-desktop-*-t0-*.log'))
        if not logs:
            continue
        # Renderer helpers share the launch UUID and can write after the main process.
        logs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        launch = logs[0].name[:len('codex-desktop-') + 36]
        for log in logs:
            if not log.name.startswith(launch):
                continue
            with log.open('rb') as f:
                f.seek(max(0, log.stat().st_size - 524288))
                for line in reversed(f.read().splitlines()):
                    if b' IAB_LIFECYCLE received browser sidebar owner sync ' not in line:
                        continue
                    route = re.search(rb' ownerRoutePath=([^ ]+)', line)
                    if route:
                        value = route[1].decode('ascii', 'ignore')
                        return value[7:] if value.startswith('/local/') and UUID_RE.fullmatch(value[7:]) else ''
        break
    return None


def window_title(app):
    """Only consider visible windows owned by the requested client."""
    if os.name != 'nt':
        return ''
    from ctypes import wintypes as w
    user = ctypes.WinDLL('user32')
    kernel = ctypes.WinDLL('kernel32')
    kernel.OpenProcess.restype = w.HANDLE
    user.GetForegroundWindow.restype = w.HWND
    foreground = user.GetForegroundWindow()
    names = {'Antigravity': ('antigravity.exe', 'antigravity ide.exe'), 'Claude Code': ('claude.exe',)}
    titles = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(hwnd, _):
        handle = w.HWND(hwnd)
        if not user.IsWindowVisible(handle) or not user.GetWindowTextLengthW(handle):
            return True
        pid = w.DWORD()
        user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
        process = kernel.OpenProcess(0x1000, False, pid)
        if not process:
            return True
        try:
            path = ctypes.create_unicode_buffer(1024)
            size = w.DWORD(len(path))
            if kernel.QueryFullProcessImageNameW(w.HANDLE(process), 0, path, ctypes.byref(size)) and Path(path.value).name.lower() in names.get(app, ()):
                title = ctypes.create_unicode_buffer(512)
                user.GetWindowTextW(handle, title, len(title))
                titles.append((hwnd == foreground, title.value))
        finally:
            kernel.CloseHandle(w.HANDLE(process))
        return True

    user.EnumWindows(visit, 0)
    return titles[0][1] if len(titles) == 1 else next((t for focused, t in titles if focused), '')


def focused_session(app, items):
    if app == 'Codex':
        root = APPDATA.parent / 'Packages/OpenAI.Codex_2p2nqsd0c76g0/LocalCache/Local/Codex/Logs'
        try:
            route = codex_sidebar_route(root)
        except OSError:
            return None
        if route is not None:
            return route if any(s['id'] == route for s in items) else ''
        return None
    title = window_title(app).strip()
    if not title:
        return None
    truncated = title.endswith(('...', '…'))
    prefix = title.rstrip('.…')
    matches = [s for s in items if s['title'] == title or
               (truncated and len(prefix) >= 12 and s['title'].startswith(prefix))]
    return matches[0]['id'] if len(matches) == 1 else None


def select_session(q):
    sid = q.get('id') if isinstance(q.get('id'), str) else ''
    app = q.get('app')
    if not isinstance(app, str) or app not in harness.PARSE:
        app = sessions.get(sid, {}).get('app', 'Codex')
    current = sessions.get(sid)
    if current and current['app'] != app:
        current = None
    if q.get('follow') is not True or q.get('empty'):
        return current, 'pinned' if sid else 'recent'
    event = sessions.get(session_event.latest(APPDATA, app))
    if event and event['app'] == app and event.get('path'):
        return event, 'event'
    candidates = sorted((x for x in sessions.values() if x['app'] == app and x.get('path')),
                        key=lambda x: x['time'], reverse=True)
    if len(candidates) > 1 and candidates[0]['time'] - candidates[1]['time'] < 8:
        if current and current.get('path') and candidates[0]['time'] - current['time'] < 8:
            return current, 'ambiguous'
        return candidates[0], 'ambiguous'
    return candidates[0] if candidates else current, 'recent'


def instruction_targets(app, cwd):
    """Only offer instruction paths the selected host discovers automatically."""
    home, name = {'Codex': (C, 'AGENTS.md'), 'Antigravity': (G, 'GEMINI.md'),
                  'Claude Code': (L, 'CLAUDE.md')}[app]
    project = harness.find_project_root(cwd)
    targets = []
    for scope, folder in (('project', project), ('global', home)):
        if not folder or not folder.is_dir() or str(folder).startswith('//') or folder.drive.startswith(chr(92)):
            continue
        path = folder / name
        override = folder / 'AGENTS.override.md'
        if app == 'Codex' and safe_is_file(override) and harness.read(override).strip():
            path = override
        targets.append(dict(scope=scope, path=str(path), exists=path.exists()))
    return targets


def user_markdown(item, cwd):
    """A transcript may list arbitrary paths. Accept user skill trees only."""
    registered = FILES.get(item.get('key'))
    if not registered or not registered[1] or item.get('provider') != 'user' or item.get('plugin'):
        return False
    path = registered[0]
    if path.suffix.lower() not in ('.md', '.mdc') or '.system' in path.parts:
        return False
    if item['kind'] == 'rule':
        return True  # Rules are enumerated by the host inventory, never by log paths.
    if path.name.lower() != 'skill.md':
        return False
    roots = [base / 'skills' for base in (C, G, L, H/'.agents', H/'.gemini')]
    if cwd:
        roots.extend(b / sub / 'skills' for b in (Path(cwd), *Path(cwd).parents)
                     for sub in ('.agents', '.agent', '.claude', '.codex'))
    return any(path.is_relative_to(root.resolve()) for root in roots)


def _new_markdown(path, data):
    if len(data) > 2_000_000 or b'\0' in data:
        raise ValueError('Нужен непустой текст до 2 МБ')
    if path.parent.is_symlink() or path.parent.resolve() != path.parent.absolute():
        raise ValueError('Недоступная папка или ссылка')
    try:
        with path.open('xb') as f:
            f.write(data)
    except FileExistsError:
        raise ValueError('Файл уже существует. Обновите список и откройте его для правки.')
    return dict(path=str(path), version=hashlib.sha256(data).hexdigest())


def manage_markdown(q, state):
    op = q['op']
    if not state.get('id') or state['id'] != q.get('id'):
        raise ValueError('Обновите список инструкций')
    if op == 'create':
        target = next((t for t in state['targets'] if t['scope'] == q.get('scope')), None)
        if not target or target['exists'] or not isinstance(q.get('text'), str) or not q['text'].strip():
            raise ValueError('Обновите список инструкций')
        path = Path(target['path'])
        if target not in instruction_targets(state['app'], state['cwd']):
            raise ValueError('Папка или файл изменились. Обновите список.')
        return _new_markdown(path, q['text'].encode('utf-8'))
    if op == 'restore':
        deleted = state.get('deleted')
        if not deleted or q.get('key') != deleted[0]:
            raise ValueError('Восстановление недоступно')
        _, path, backup, version = deleted
        raw = backup.read_bytes()
        if hashlib.sha256(raw).hexdigest() != version:
            raise ValueError('Резервная копия изменилась')
        result = _new_markdown(path, raw)
        state.pop('deleted')
        return result
    key = q.get('key')
    if not isinstance(key, str) or key not in state['managed'] or key not in FILES:
        raise ValueError('Файл недоступен')
    path, editable = FILES[key]
    if not editable or not _is_safe_regular(path, safe_stat(path)) or path.parent.resolve() != path.parent:
        raise ValueError('Файл недоступен для удаления')
    raw = path.read_bytes()
    version = hashlib.sha256(raw).hexdigest()
    if op != 'delete' or version != q.get('version'):
        raise ValueError('Файл изменился на диске. Откройте заново.')
    nonce = secrets.token_hex(12)
    backup = APPDATA/'Deleted'/nonce/path.name
    backup.parent.mkdir(parents=True)
    backup.write_bytes(raw)
    backup.with_name('original-path.txt').write_text(str(path), encoding='utf-8')
    if not _is_safe_regular(path, safe_stat(path)) or path.read_bytes() != raw:
        raise ValueError('Файл изменился на диске')
    path.unlink()
    state['deleted'] = (nonce, path, backup, version)
    return dict(undo=nonce, backup=str(backup))


def update_editor(state, rep):
    if state.get('id') != rep['id'] or state.get('app') != rep['app']:
        state.clear()
    state.update(id=rep['id'], app=rep['app'], cwd=rep['cwd'], targets=rep['ruleTargets'],
                 managed={it['key'] for group in ('rules', 'skills') for it in rep['inv'][group]
                          if it.get('manageable')})


DESKTOP_EDITOR = {}


def desktop_markdown(q):
    return manage_markdown(q, DESKTOP_EDITOR)


def inspect_target(q, selected=None):
    if not sessions:
        list_sessions(include_icons=False)
    sid = q.get('id') if isinstance(q.get('id'), str) else ''
    s, selection = selected or select_session(q)
    raw_app = q.get('app') if isinstance(q.get('app'), str) else ''
    app = s['app'] if s else (raw_app if raw_app in harness.PARSE else 'Codex')
    app_sessions = sorted((x for x in sessions.values() if x['app'] == app and x.get(
        'path')), key=lambda x: x['time'], reverse=True)
    if not s and app_sessions and not q.get('empty') and not sid:
        s = app_sessions[0]
    history = [x['path'] for x in app_sessions[:15] if (
        app, x['path']) in harness.CACHE or (s and x['id'] == s['id'])]
    overrides = load_settings().get('limits')
    overrides = overrides if isinstance(overrides, dict) else {}
    rep = harness.report(app, s['id'] if s else '', s.get('path', '') if s else '',
                         s.get('cwd', '') if s else '', history, overrides)
    rep['ruleTargets'] = instruction_targets(app, rep['cwd']) if rep['id'] else []
    for group in ('rules', 'skills'):
        for item in rep['inv'][group]:
            item['manageable'] = user_markdown(item, rep['cwd'])
            if group == 'rules' and item.get('key') and item.get('plugin'):
                registered = FILES.get(item['key'])
                if (registered and harness.canon(registered[0]) == harness.canon(item['path'])
                        and registered[0].suffix.lower() == '.md'
                        and registered[0].parent.name == 'rules'
                        and registered[0].parent.parent.parent.name == 'plugins'):
                    item['pluginRule'] = True
    if __name__ == '__main__':
        update_editor(DESKTOP_EDITOR, rep)
    fp = rep.pop('_fp', '')
    rep['session'] = s or dict(
        id='', app=app, title='Без активного чата (только конфиг на диске)', time=0, cwd='')
    rep['selection'] = selection
    hash_src = dict(selection=selection, app=rep['app'], id=rep['id'], cwd=rep['cwd'], ctx=rep['ctx'], instructions=rep['instructions'],
                    messages=rep['messages'], inv=rep['inv'], compactions=rep['compactions'], fp=fp)
    rep['hash'] = hashlib.sha1(json.dumps(hash_src, ensure_ascii=False,
                               sort_keys=True).encode('utf-8')).hexdigest()[:16]
    watch_report(rep)
    return rep


def safe_write(p, raw, text_val, tag):
    if not isinstance(text_val, str):
        raise ValueError('Текст должен быть строкой')
    if len(text_val.encode('utf-8')) > 2_000_000:
        raise ValueError('Файл превышает допустимый размер (2 МБ)')
    suf = p.suffix.lower()
    if suf == '.json':
        json.loads(text_val)
    if suf == '.toml':
        tomllib.loads(text_val)
    if b'\r\n' in raw:
        text_val = text_val.replace('\r\n', '\n').replace('\n', '\r\n')
    data = text_val.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
    version = hashlib.sha256(raw).hexdigest()
    backup = APPDATA/'Backups'/tag
    backup.mkdir(parents=True, exist_ok=True)
    (backup/version[:16]).write_bytes(raw)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as tmp:
        tmp.write(data)
        tname = tmp.name
    try:
        if p.is_symlink() or p.read_bytes() != raw:
            raise ValueError('Файл изменился на диске во время сохранения. Откройте заново.')
        os.replace(tname, p)
    finally:
        Path(tname).unlink(missing_ok=True)
    return hashlib.sha256(data).hexdigest()


def _is_safe_regular(p, st):
    if not st or st.st_size > 2_000_000 or st.st_nlink != 1:
        return False
    if p.is_symlink() or p.parent.is_symlink():
        return False
    try:
        # Compare against resolved parent so Windows 8.3 short paths (e.g. RUNNER~1) pass while file symlinks fail.
        return os.path.normcase(str(p.resolve())) == os.path.normcase(str(p.parent.resolve() / p.name))
    except (OSError, ValueError):
        return False


def fileop(q):
    key = q.get('key')
    if not isinstance(key, str) or key not in FILES:
        raise ValueError('Файл устарел, обновите экран')
    p, edit = FILES[key]
    st = safe_stat(p)
    if not _is_safe_regular(p, st):
        raise ValueError('Файл недоступен для безопасного просмотра')
    raw = p.read_bytes()
    version = hashlib.sha256(raw).hexdigest()
    is_bin = b'\x00' in raw
    utf8_ok = False
    if not is_bin:
        try:
            raw.decode('utf-8-sig')
            utf8_ok = True
        except UnicodeDecodeError:
            utf8_ok = False
    can_edit = bool(edit and utf8_ok)
    if q.get('op') == 'save':
        if not can_edit:
            raise ValueError('Файл доступен только для чтения (или не является UTF-8 текстом).')
        if q.get('version') != version:
            raise ValueError('Файл изменился на диске. Откройте его заново.')
        return dict(version=safe_write(p, raw, q.get('text'), key))
    if is_bin:
        raise ValueError('Бинарный файл не поддерживается для текстового просмотра')
    return dict(text=raw.decode('utf-8-sig', errors='replace'), version=version, editable=can_edit, path=str(p))


def _toml_strip_comment(line):
    in_s = None
    esc = False
    for i, ch in enumerate(line):
        if esc:
            esc = False
            continue
        if in_s == '"' and ch == '\\':
            esc = True
            continue
        if in_s:
            if ch == in_s:
                in_s = None
        else:
            if ch in ('"', "'"):
                in_s = ch
            elif ch == '#':
                return line[:i]
    return line


def _toml_parse_header(line):
    s = _toml_strip_comment(line).strip()
    if not (s.startswith('[') and s.endswith(']') and not s.startswith('[[')):
        return None
    inner = s[1:-1].strip()
    parts = []
    i = 0
    n = len(inner)
    while i < n:
        while i < n and inner[i] in ' \t':
            i += 1
        if i >= n:
            break
        if inner[i] in ('"', "'"):
            q = inner[i]
            i += 1
            buf = []
            while i < n:
                ch = inner[i]
                i += 1
                if q == '"' and ch == '\\' and i < n:
                    buf.append(inner[i])
                    i += 1
                elif ch == q:
                    break
                else:
                    buf.append(ch)
            parts.append(''.join(buf))
        else:
            start = i
            while i < n and inner[i] not in '. \t':
                i += 1
            parts.append(inner[start:i])
        while i < n and inner[i] in ' \t':
            i += 1
        if i < n and inner[i] == '.':
            i += 1
    return parts


def _toml_toggle_section(src, want_parts, want_bool):
    lines = src.splitlines(keepends=True)
    nl = '\r\n' if '\r\n' in src else '\n'
    in_ml = None
    sec_start = -1
    sec_end = len(lines)
    enabled_idx = -1
    for idx, raw_line in enumerate(lines):
        if in_ml:
            if in_ml in raw_line:
                in_ml = None
            continue
        code = _toml_strip_comment(raw_line)
        hdr = _toml_parse_header(code)
        if hdr is not None:
            if sec_start >= 0:
                sec_end = idx
                break
            if hdr == want_parts:
                sec_start = idx
            continue
        if sec_start >= 0 and enabled_idx < 0:
            if re.match(r'^\s*enabled\s*=\s*(?:true|false)\s*$', code):
                enabled_idx = idx
        # Track start of multiline strings (""" or ''') on lines that don't close on the same line
        for q in ('"""', "'''"):
            if code.count(q) % 2 == 1:
                in_ml = q
                break
    if sec_start < 0:
        return None
    val = 'true' if want_bool else 'false'
    if enabled_idx >= 0:
        lines[enabled_idx] = re.sub(r'^(\s*enabled\s*=\s*)(?:true|false)\b',
                                    rf'\g<1>{val}', lines[enabled_idx], count=1)
    else:
        if not lines[sec_start].endswith(('\n', '\r')):
            lines[sec_start] += nl
        lines.insert(sec_start+1, f'enabled = {val}{nl}')
    return ''.join(lines)


def toggle_codex(q):
    kind = q.get('kind')
    target = q.get('target')
    want = q.get('enabled')
    if kind not in ('plugin', 'mcp'):
        raise ValueError('Неподдерживаемый тип переключения')
    if not isinstance(target, str) or not target:
        raise ValueError('Не указана цель переключения')
    if not isinstance(want, bool):
        raise ValueError('Ожидалось булево значение enabled')
    p = C/'config.toml'
    st = safe_stat(p)
    if not _is_safe_regular(p, st):
        raise ValueError('config.toml недоступен для безопасного редактирования')
    raw = p.read_bytes()
    src = raw.decode('utf-8-sig')
    want_parts = ['plugins', target] if kind == 'plugin' else ['mcp_servers', target]
    updated = _toml_toggle_section(src, want_parts, want)
    if updated is None:
        raise ValueError(f'Секция {want_parts[0]}.{target} не найдена в config.toml')
    parsed_toml = tomllib.loads(updated)
    tbl = parsed_toml.get('plugins' if kind == 'plugin' else 'mcp_servers')
    entry = tbl.get(target) if isinstance(tbl, dict) else None
    if not isinstance(entry, dict) or entry.get('enabled') is not want:
        raise ValueError('Проверка TOML не прошла, файл не изменён')
    safe_write(p, raw, updated, 'codex-config')
    return inspect_target(dict(id=q.get('id', ''), app='Codex'))


def set_limit(q):
    model = q.get('model')
    if not isinstance(model, str) or not model.strip():
        raise ValueError('Модель не определена')
    raw_lim = q.get('limit')
    if isinstance(raw_lim, bool):
        raise ValueError('Некорректный лимит')
    try:
        limit = int(raw_lim or 0)
    except (TypeError, ValueError):
        raise ValueError('Некорректный лимит')
    st = load_settings()
    lims = st.setdefault('limits', {})
    if not isinstance(lims, dict):
        lims = {}
        st['limits'] = lims
    if limit <= 0:
        lims.pop(model.strip(), None)
    else:
        lims[model.strip()] = max(4000, min(10_000_000, limit))
    save_settings(st)
    return inspect_target(q)


def _is_allowed_reveal(rp):
    allowed_roots = []
    for root in (C, G, A, L, H/'.agents'):
        try:
            if root.exists():
                allowed_roots.append(root.resolve())
        except OSError:
            pass
    for s in sessions.values():
        if s.get('cwd'):
            try:
                cp = Path(s['cwd']).resolve()
                if cp.exists():
                    allowed_roots.append(cp)
            except OSError:
                pass
    for fp, _ in FILES.values():
        if rp == fp or rp == fp.parent:
            return True
    return any(rp == r or rp.is_relative_to(r) for r in allowed_roots)


def _shell_select_file(rp):
    ole32 = ctypes.windll.ole32
    shell32 = ctypes.windll.shell32
    ole32.CoInitialize(None)
    shell32.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p
    shell32.ILFree.argtypes = [ctypes.c_void_p]
    shell32.SHOpenFolderAndSelectItems.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
    pidl = shell32.ILCreateFromPathW(str(rp))
    if not pidl:
        raise OSError('Не удалось открыть путь в Проводнике')
    try:
        hr = shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
        if hr != 0:
            raise OSError(f'SHOpenFolderAndSelectItems failed: {hr}')
    finally:
        shell32.ILFree(pidl)


def reveal(q):
    rp = local_ok(q.get('path') or '')
    if not rp:
        raise ValueError('Путь не найден на диске')
    if not _is_allowed_reveal(rp):
        raise ValueError('Путь вне разрешённых директорий Pure')
    if rp.is_file():
        _shell_select_file(rp)
    else:
        os.startfile(str(rp))
    return dict(ok=True)


WATCH = {}
LAST_SCAN = 0.0


def stamp(path):
    st = safe_stat(path)
    return (st.st_mtime_ns, st.st_size) if st else None


def watch_report(rep):
    paths = {str(SETTINGS_FILE), str(C/'config.toml'), str(G/'config.json'), str(L/'settings.json')}
    for group in rep['inv'].values():
        paths.update(x['path'] for x in group if x.get('path'))
    WATCH.update(id=rep['id'], app=rep['app'], selection=rep['selection'], hash=rep['hash'], time=time.monotonic(),
                 paths={p: stamp(p) for p in paths}, session=stamp(rep['session'].get('path') or ''))


def warm_history(q):
    app = q.get('app')
    recent = sorted((x for x in sessions.values() if x['app'] == app and x.get('path')),
                    key=lambda x: x['time'], reverse=True)[:15]
    for x in recent:
        p = x['path']
        cached = harness.CACHE.get((app, p))
        if not cached or cached[0][:2] != stamp(p):
            harness.parsed(app, p)
            WATCH.clear()
            return {'more': True}
    return {'more': False}


def poll(q):
    saved = FILES.copy()
    follow = q.get('follow') is True
    event = session_event.latest(APPDATA, q.get('app')) if follow else ''
    if sessions and time.monotonic()-LAST_SCAN < (6 if follow else 24) and not q.get('full') and not (event and event not in sessions):
        res = dict(sessions=sorted(sessions.values(), key=lambda x: (
            x['id'] == ACTIVE, x['time']), reverse=True), running=LAST_TASKS[1])
    else:
        res = list_sessions(include_icons=False)
    if q.get('overview'):
        sid = q.get('id')
        current, selection = select_session(q)
        if (current and current['id'] == sid and selection == WATCH.get('selection')
                and WATCH.get('id') == sid and q.get('app') == WATCH.get('app')
            and q.get('hash') == WATCH.get('hash') and time.monotonic()-WATCH['time'] < 60
            and stamp(current.get('path') or '') == WATCH['session']
                and all(stamp(p) == v for p, v in WATCH['paths'].items())):
            res['unchanged'] = True
            return res
        snap = inspect_target(q, (current, selection))
        for k, v in saved.items():
            if k in FILES:
                FILES[k] = (FILES[k][0], FILES[k][1] and v[1])
            else:
                FILES[k] = v
        if q.get('hash') and snap.get('hash') == q.get('hash'):
            res['unchanged'] = True
        else:
            res['snapshot'] = snap
    return res


def set_lang(q):
    val = str(q.get('lang') or '').lower()
    if val not in ('ru', 'en'):
        raise ValueError('Unsupported language')
    st = load_settings()
    st['lang'] = val
    save_settings(st)
    return dict(lang=val)


OPS = {'warm': warm_history, 'list': lambda q: list_sessions(
    True), 'create': desktop_markdown, 'delete': desktop_markdown, 'restore': desktop_markdown, 'poll': poll, 'inspect': inspect_target, 'read': fileop, 'save': fileop, 'toggle': toggle_codex, 'set_limit': set_limit, 'set_lang': set_lang, 'reveal': reveal}

if __name__ == '__main__':
    for line in sys.stdin:
        line = line.lstrip('\ufeff')
        if not line.strip():
            continue
        q = {}
        try:
            parsed_q = json.loads(line)
            if not isinstance(parsed_q, dict):
                raise ValueError('Ожидался JSON-объект')
            q = parsed_q
            fn = OPS.get(q.get('op'))
            if not fn:
                raise ValueError('Неизвестная команда')
            print(json.dumps(dict(seq=q.get('seq'), result=fn(q)), ensure_ascii=False), flush=True)
        except Exception as e:
            seq = q.get('seq') if isinstance(q, dict) else None
            print(json.dumps(dict(seq=seq, error=str(e)[:300]), ensure_ascii=False), flush=True)
