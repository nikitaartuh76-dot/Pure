"""Local stdio MCP Apps server for Pure (Codex, Antigravity, Claude Desktop)."""
from collections import OrderedDict
import copy
import json
import os
from pathlib import Path
import secrets
import sys
from urllib.parse import quote

# Keep stdout strictly reserved for MCP JSON-RPC frames.
_PROTO_OUT = sys.stdout.buffer
sys.stdout = sys.stderr

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import core  # noqa: E402

SERVER_VERSION = '0.3.4'
RESOURCE_URI = 'ui://pure/inspector.html'
RESOURCE_MIME = 'text/html;profile=mcp-app'
VALID_APPS = ('Codex', 'Antigravity', 'Claude Code')
ALLOWED_OPS = ('list', 'inspect', 'poll', 'read')
SUPPORTED_PROTOCOLS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
MAX_TOKENS = 64
TOKEN_TTL_SEC = 86400


def _parse_args(argv):
    pinned_app = os.environ.get('PURE_APP', '').strip()
    synthetic = os.environ.get('PURE_SYNTHETIC', '').strip() in ('1', 'true', 'yes')
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == '--synthetic':
            synthetic = True
        elif arg == '--app' and i + 1 < len(argv):
            pinned_app = argv[i + 1].strip()
            i += 1
        elif arg.startswith('--app='):
            pinned_app = arg.split('=', 1)[1].strip()
        i += 1
    if pinned_app not in VALID_APPS:
        low = pinned_app.lower()
        pinned_app = (
            'Codex' if low == 'codex' else
            'Antigravity' if low == 'antigravity' else
            'Claude Code' if low in ('claude', 'claude code', 'claude-code') else
            ''
        )
    return pinned_app, synthetic


def _detect_app_from_client(client_info):
    if not isinstance(client_info, dict):
        return ''
    raw = f"{client_info.get('name', '')} {client_info.get('title', '')}".lower()
    if any(k in raw for k in ('antigravity', 'codeium', 'exa', 'gemini')):
        return 'Antigravity'
    if any(k in raw for k in ('claude', 'anthropic')):
        return 'Claude Code'
    if any(k in raw for k in ('codex', 'openai', 'chatgpt')):
        return 'Codex'
    return ''


def _load_icon_data_uri():
    for rel in ('docs/pure.svg', 'icons/pure-mark.svg'):
        p = ROOT / rel
        if p.is_file():
            svg = p.read_text(encoding='utf-8-sig', errors='replace').strip()
            return 'data:image/svg+xml,' + quote(svg, safe=':/;=,-._~()')
    return ''


ICON_URI = _load_icon_data_uri()
ICON_LIST = [{'src': ICON_URI, 'mimeType': 'image/svg+xml', 'sizes': ['any']}] if ICON_URI else []


def _panel_snapshot(rep, ctx):
    """Only registered Markdown rules get opaque handles local to this panel and snapshot."""
    core.update_editor(ctx.setdefault('editor', {}), rep)
    old = ctx.get('rules', {}) if ctx.get('selected') == rep['id'] else {}
    ctx['selected'] = rep['id']
    rules = ctx['rules'] = {}
    readonly = ctx['readonly'] = set()
    out = _strip_ui_handles(rep)
    if not rep['id']:
        return out
    for group in ('rules', 'skills'):
        for src, dst in zip(rep['inv'][group], out['inv'][group]):
            key = src.get('key')
            if key and (src.get('manageable') or src.get('pluginRule')):
                if src.get('pluginRule') and src.get('provider') != 'external':
                    readonly.add(key)
                rules[key] = old.get(key) or secrets.token_urlsafe(18)
                dst['key'] = rules[key]
    for src, dst in zip(rep['instructions'], out['instructions']):
        if src.get('kind') == 'rule' and src.get('fileKey') in rules:
            dst['fileKey'] = rules[src['fileKey']]
    for msg, copy_msg in zip(rep['messages'], out['messages']):
        for src, dst in zip(msg['calls'], copy_msg['calls']):
            if src.get('kind') in ('rule', 'skill') and src.get('fileKey') in rules:
                dst['fileKey'] = rules[src['fileKey']]
    return out


def _follow(app, args, current):
    """Prefer explicit host signals. Never claim journal freshness proves focus."""
    items = [s for s in core.sessions.values() if s['app'] == app and s.get('path')]
    hint = args.get('activeId')
    if hint:
        match = next((s['id'] for s in items if s['id'] == hint), '')
        return match, 'host' if match else 'waiting'
    root = args.get('workspace')
    if isinstance(root, str) and root:
        norm = lambda x: os.path.normcase(os.path.normpath(x))
        items = [s for s in items if s.get('cwd') and norm(s['cwd']) == norm(root)]
    focused = core.focused_session(app, items)
    if focused is not None:
        return focused, 'host' if focused else 'waiting'
    event = core.session_event.latest(core.APPDATA, app)
    if any(s['id'] == event for s in items):
        return event, 'event'
    items.sort(key=lambda s: s['time'], reverse=True)
    if not items or app == 'Claude Code':
        return '', 'waiting'
    if len(items) > 1 and items[0]['time'] - items[1]['time'] < 8:
        return (current if any(s['id'] == current and items[0]['time'] - s['time'] < 8 for s in items) else ''), 'ambiguous'
    return items[0]['id'], 'recent'


def _strip_ui_handles(rep):
    """Remove disk edit keys from read-only embedded snapshots."""
    out = copy.deepcopy(rep)
    for inst in out.get('instructions') or []:
        if isinstance(inst, dict):
            inst.pop('fileKey', None)
    for msg in out.get('messages') or []:
        if isinstance(msg, dict):
            for call in msg.get('calls') or []:
                if isinstance(call, dict):
                    call.pop('fileKey', None)
    inv = out.get('inv')
    if isinstance(inv, dict):
        for items in inv.values():
            if isinstance(items, list):
                for it in items:
                    if isinstance(it, dict):
                        it.pop('key', None)
    sess = out.get('session')
    if isinstance(sess, dict):
        sess.pop('path', None)
    return out


def _clean_sessions(raw_sessions, app, bound_thread=''):
    out = []
    for s in raw_sessions or []:
        if not isinstance(s, dict) or s.get('app') != app:
            continue
        if bound_thread and s.get('id') != bound_thread:
            continue
        out.append({k: v for k, v in s.items() if k != 'path'})
    return out


SYNTHETIC_THREAD_ID = '11111111-1111-4111-8111-111111111111'


def _synthetic_sessions(app):
    now = 1798450000
    return [
        {'id': SYNTHETIC_THREAD_ID, 'app': app, 'title': f'Тестовая беседа · {app}', 'time': now, 'cwd': 'workspace/demo'},
        {'id': '22222222-2222-4222-8222-222222222222', 'app': app, 'title': 'Второй чат (проверка изоляции)', 'time': now - 300, 'cwd': 'workspace/other'},
    ]


def _synthetic_report(app, sid):
    sessions = {s['id']: s for s in _synthetic_sessions(app)}
    s = sessions.get(sid)
    if not s:
        return {
            'app': app, 'id': '', 'cwd': '', 'selection': 'pinned', 'scanned': 2, 'compactions': 0, 'hash': 'synth-empty',
            'session': {'id': '', 'app': app, 'title': 'Без активного чата (только конфиг на диске)', 'time': 0, 'cwd': ''},
            'ctx': {'limitSource': 'Приблизительный лимит', 'used': None, 'limit': 200000, 'guess': True, 'cached': None, 'first': None, 'base': None, 'pct': None, 'model': '', 'quotas': {}},
            'instructions': [], 'messages': [],
            'inv': {'rules': [], 'skills': [], 'plugins': [], 'mcp': [], 'hooks': [], 'tools': []},
        }
    is_first = sid == SYNTHETIC_THREAD_ID
    used = 24000 if is_first else 15000
    return {
        'app': app, 'id': sid, 'cwd': s['cwd'], 'selection': 'pinned', 'scanned': 2, 'compactions': 0,
        'hash': 'synth-' + sid[:8],
        'session': s,
        'ctx': {'limitSource': 'Лимит из журнала', 'used': used, 'limit': 200000, 'guess': False, 'cached': 8000, 'first': 6000, 'base': 4200, 'pct': round(used * 100 / 200000), 'model': 'synthetic-check', 'quotas': {}},
        'instructions': [
            {'kind': 'rule', 'name': 'AGENTS.md', 'sub': 'Проект · синтетический тест', 'evidence': 'log', 'provider': 'user', 'appliesTo': 'project', 'tokens': 420, 'text': 'Synthetic rule block.', 'historical': False},
        ],
        'messages': [
            {'text': 'Проверка вкладки Pure внутри беседы' if is_first else 'Второй синтетический чат', 'time': s['time'], 'ctxAfter': used, 'toolsTokens': 180, 'calls': [
                {'kind': 'mcp', 'name': 'pure · pure_inspector', 'tool': 'pure_inspector', 'sub': 'MCP · синтетический тест', 'ok': True, 'received': True, 'tokens': 180, 'provider': 'user', 'appliesTo': 'global', 'detail': 'Synthetic MCP call OK', 'facts': {'Сервер': 'pure', 'Метод': 'pure_inspector'}},
            ]},
        ],
        'inv': {
            'rules': [{'kind': 'rule', 'name': 'AGENTS.md', 'provider': 'user', 'appliesTo': 'project', 'desc': 'Синтетическое правило', 'descEn': 'Synthetic rule', 'state': 'on', 'tokens': 420, 'inContext': True, 'inPrompt': True, 'instructionIndex': 0, 'here': 0, 'recent': 1}],
            'mcp': [{'kind': 'mcp', 'name': 'pure', 'provider': 'user', 'appliesTo': 'global', 'desc': 'Инспектор контекста Pure', 'descEn': 'Pure context inspector', 'state': 'on', 'tokens': 180, 'inContext': True, 'here': 1, 'recent': 1, 'tools': ['pure_inspector']}],
            'plugins': [], 'skills': [], 'hooks': [], 'tools': [],
        },
    }


def build_mcp_html():
    load = lambda name: (ROOT / 'ui' / name).read_text(encoding='utf-8')
    styles = load('styles.css') + """
html,body{width:100%;height:100%}
body.embedded .nav-bar{padding:6px 10px;gap:6px}
@media(max-width:390px){
  body.embedded .nav-bar{padding:5px 7px;gap:4px}
  body.embedded #navSeg .seg-btn{padding:5px 7px;font-size:12px;gap:4px}
  body.embedded #navSeg .ic{display:none}
}
"""
    favicon_tag = f'<link rel="icon" href="{ICON_URI}">\n' if ICON_URI else ''
    app_code = load('app.js').replace('chrome.webview', 'pureBridge')
    bridge = f"""
(() => {{
  const listeners = [];
  const rpcPending = new Map();
  let rpcId = 1;
  let tornDown = false;
  let booted = false;
  let uiToken = '';
  let hostDark = null;
  let requestedHeight = 0;

  window.pureEmbedded = true;
  window.purePreferredApp = 'Codex';
  window.pureThreadId = '';
  window.pureHostDark = () => hostDark === null ? matchMedia('(prefers-color-scheme: dark)').matches : hostDark;

  function emit(data) {{
    for (const fn of listeners) {{
      try {{ fn({{ data }}); }} catch {{}}
    }}
  }}

  function abortPending(reason) {{
    for (const [, entry] of rpcPending) {{
      clearTimeout(entry.timer);
      entry.reject(new Error(reason));
    }}
    rpcPending.clear();
  }}

  function postToHost(payload) {{
    if (window.parent && window.parent !== window) {{
      window.parent.postMessage(payload, '*');
    }} else {{
      window.postMessage(payload, '*');
    }}
  }}

  function rpcNotify(method, params = {{}}) {{
    if (tornDown) return;
    postToHost({{ jsonrpc: '2.0', method, params }});
  }}

  function rpcReply(id, result) {{
    postToHost({{ jsonrpc: '2.0', id, result }});
  }}

  function rpcError(id, code, message) {{
    postToHost({{ jsonrpc: '2.0', id, error: {{ code, message }} }});
  }}

  function rpcRequest(method, params = {{}}, timeoutMs = 22000) {{
    if (tornDown) return Promise.reject(new Error('Pure panel closed'));
    return new Promise((resolve, reject) => {{
      const id = rpcId++;
      const timer = setTimeout(() => {{
        if (rpcPending.delete(id)) reject(new Error('Host timeout: ' + method));
      }}, timeoutMs);
      rpcPending.set(id, {{ resolve, reject, timer }});
      postToHost({{ jsonrpc: '2.0', id, method, params }});
    }});
  }}

  function applyHostContext(ctx) {{
    if (!ctx || typeof ctx !== 'object') return;
    if (ctx.theme === 'dark' || ctx.theme === 'light') {{
      hostDark = ctx.theme === 'dark';
      document.documentElement.dataset.theme = ctx.theme;
    }}
    const dims = ctx.containerDimensions;
    if (dims && !dims.height && dims.maxHeight > 0 && dims.maxHeight !== requestedHeight) {{
      requestedHeight = dims.maxHeight;
      rpcNotify('ui/notifications/size-changed', {{height:requestedHeight}});
    }}
    const active = ctx.threadId ?? ctx['openai/threadId'] ?? ctx.conversationId ??
      ctx['com.google.antigravity/conversationId'] ?? ctx['openai/session']?.threadId ?? ctx.sessionId;
    const workspace = ctx.cwd ?? ctx.workspaceRoot;
    if (typeof active === 'string') window.pureActiveId = /^[a-f0-9-]{{36}}$/i.test(active) ? active : '';
    else if (workspace !== undefined && workspace !== window.pureWorkspace) window.pureActiveId = '';
    if (typeof workspace === 'string') window.pureWorkspace = workspace;
    if (booted && (active !== undefined || workspace !== undefined)) window.pureSync?.();
  }}

  // Some panels resize the visible viewport independently of the iframe.
  let clippedHeight = Infinity, clippedTop = 0;
  function fitPanel() {{
    const h = Math.min(clippedHeight, innerHeight, window.visualViewport?.height || innerHeight);
    const size = h > 0 ? h+'px' : '100dvh';
    document.body.style.height = size;
    document.body.style.setProperty('--panel-top', clippedTop+'px');
    document.body.style.setProperty('--panel-height', size);
  }}
  window.addEventListener('resize', fitPanel);
  window.visualViewport?.addEventListener('resize', fitPanel);
  fitPanel();
  // Observe a viewport-sized probe independent of the content's own height.
  const probe = document.createElement('div');
  probe.style.cssText = 'position:fixed;inset:0;pointer-events:none;visibility:hidden';
  document.body.append(probe);
  const visibility = new IntersectionObserver(entries => {{
    // Host and frame resizes can arrive together in one batch.
    const entry = entries[entries.length - 1];
    if (!entry.isIntersecting) return;
    const visible = entry.intersectionRect;
    clippedTop = Math.max(0, visible.top);
    clippedHeight = visible.height > 0 ? visible.height : Infinity;
    fitPanel();
  }}, {{threshold:Array.from({{length:101}}, (_,i)=>i/100)}});
  visibility.observe(probe);
  // A host can scroll the iframe without changing its intersection ratio.
  // Refresh both bounds on focus changes and when a modal enters the top layer.
  function refreshBounds() {{
    visibility.unobserve(probe);
    visibility.observe(probe);
  }}
  document.addEventListener('focusin', refreshBounds);
  new MutationObserver(refreshBounds).observe(document.getElementById('dlg'), {{
    attributes:true, attributeFilter:['open']
  }});
  let measure;
  window.addEventListener('resize', () => {{
    clearTimeout(measure);
    measure = setTimeout(() => {{
      visibility.unobserve(probe);
      visibility.observe(probe);
    }}, 100);
  }});

  const pureBridge = {{
    addEventListener(type, fn) {{
      if (type === 'message' && typeof fn === 'function') listeners.push(fn);
    }},
    postMessage(msg) {{
      if (typeof msg === 'string') {{
        if (msg.startsWith('copy:')) navigator.clipboard?.writeText(msg.slice(5))?.catch(() => {{}});
        return;
      }}
      if (!msg || !Number.isInteger(msg.seq)) return;
      const seq = msg.seq;
      if (tornDown) {{
        queueMicrotask(() => emit({{ seq, error: 'Вкладка Pure закрыта' }}));
        return;
      }}
      if (!uiToken) {{
        queueMicrotask(() => emit({{ seq, error: 'Сессия MCP UI не инициализирована' }}));
        return;
      }}
      rpcRequest('tools/call', {{
        name: ['save','delete','create','restore'].includes(msg.op) ? 'pure_save_rule' : 'pure_ui_rpc',
        arguments: ['save','delete','create','restore'].includes(msg.op) ? {{
          token: uiToken, id: msg.id, action: msg.op, scope: msg.scope || '',
          key: msg.key || '', version: msg.version || '', text: msg.text || '',
        }} : {{
          key: msg.key || '', follow: Boolean(msg.follow),
          activeId: window.pureActiveId || '', workspace: window.pureWorkspace || '',
          token: uiToken,
          op: String(msg.op || ''),
          id: typeof msg.id === 'string' ? msg.id : '',
          hash: typeof msg.hash === 'string' ? msg.hash : '',
          overview: Boolean(msg.overview),
          full: Boolean(msg.full),
        }},
      }}).then(res => {{
        if (tornDown) return;
        if (res && res.isError) {{
          const txt = res._meta?.pure?.error || (res.content && res.content[0] && res.content[0].text ? res.content[0].text : 'Ошибка MCP сервера');
          emit({{ seq, error: txt }});
          return;
        }}
        const pure = res && res._meta && res._meta.pure;
        if (!pure || pure.error) {{
          emit({{ seq, error: (pure && pure.error) || 'Пустой ответ MCP UI' }});
          return;
        }}
        emit({{ seq, result: pure.result }});
      }}).catch(err => {{
        if (!tornDown) emit({{ seq, error: err && err.message ? err.message : String(err) }});
      }});
    }},
  }};

  function showFatal(text) {{
    const box = document.getElementById('main');
    if (box && !booted) {{
      const div = document.createElement('div');
      div.className = 'empty';
      div.textContent = text;
      box.replaceChildren(div);
      document.body.classList.remove("loading");
    }}
  }}

  function bootWithMeta(pureMeta) {{
    if (booted && pureMeta?.token) {{
      window.pureRebind(() => {{
        uiToken = pureMeta.token;
        window.pureThreadId = pureMeta.threadId || '';
        if (window.pureThreadId) window.pureActiveId = '';
      }});
      return;
    }}
    if (pureMeta && typeof pureMeta === 'object') {{
      if (typeof pureMeta.token === 'string' && pureMeta.token) uiToken = pureMeta.token;
      if (typeof pureMeta.app === 'string' && pureMeta.app) window.purePreferredApp = pureMeta.app;
      window.pureThreadId = typeof pureMeta.threadId === 'string' ? pureMeta.threadId : '';
    }}
    if (booted) return;
    if (!uiToken) {{
      showFatal('Хост не передал метаданные MCP UI (_meta).');
      return;
    }}
    booted = true;
    startPureApp();
  }}

  function startPureApp() {{
{app_code}
  }}

  window.addEventListener('pagehide', () => {{
    tornDown = true;
    emit({{ hidden: true }});
    abortPending('Page unloaded');
  }});

  window.addEventListener('message', event => {{
    if (window.parent && window.parent !== window && event.source !== window.parent) return;
    const data = event.data;
    if (!data || typeof data !== 'object' || data.jsonrpc !== '2.0') return;

    if (data.id !== undefined && !data.method) {{
      const pending = rpcPending.get(data.id);
      if (!pending) return;
      rpcPending.delete(data.id);
      clearTimeout(pending.timer);
      if (data.error) pending.reject(new Error(data.error.message || 'Host RPC error'));
      else pending.resolve(data.result);
      return;
    }}

    if (data.id !== undefined && typeof data.method === 'string') {{
      if (data.method === 'ping') {{
        rpcReply(data.id, {{}});
      }} else if (data.method === 'ui/resource-teardown') {{
        tornDown = true;
        emit({{ hidden: true }});
        abortPending('Resource teardown');
        rpcReply(data.id, {{}});
      }} else {{
        rpcError(data.id, -32601, 'Method not found');
      }}
      return;
    }}

    if (typeof data.method === 'string') {{
      const params = data.params || {{}};
      if (data.method === 'ui/notifications/host-context-changed') {{
        applyHostContext(params);
        if (booted) document.documentElement.dataset.theme = window.pureHostDark() ? 'dark' : 'light';
      }} else if (data.method === 'ui/notifications/tool-result') {{
        bootWithMeta(params && params._meta && params._meta.pure);
      }} else if (data.method === 'ui/notifications/tool-cancelled') {{
        showFatal('Запуск панели Pure отменён хостом.');
      }}
    }}
  }});

  document.body.classList.add('embedded');
  const mainEl = document.getElementById('main');
  if (mainEl) mainEl.innerHTML = '<div class="empty">Подключение к Pure…</div>';

  rpcRequest('ui/initialize', {{
    protocolVersion: '2026-01-26',
    appInfo: {{ name: 'Pure', version: '{SERVER_VERSION}' }},
    appCapabilities: {{ availableDisplayModes: ['inline', 'fullscreen'] }},
  }}, 12000).then(res => {{
    if (res && res.hostContext) applyHostContext(res.hostContext);
    rpcNotify('ui/notifications/initialized', {{}});
  }}).catch(err => {{
    showFatal('Не удалось подключиться к MCP Apps хосту: ' + (err && err.message ? err.message : String(err)));
  }});
}})();
"""
    html = load('index.html')
    html = html.replace('<style>{{style}}</style>', favicon_tag + '<style>{{style}}</style>', 1)
    html = html.replace('{{HOTKEY}}', '')
    html = html.replace('{{style}}', styles)
    html = html.replace('{{script}}', bridge)
    return html


class PureMcpServer:
    def __init__(self, pinned_app='', synthetic=False):
        self.pinned_app = pinned_app
        self.detected_app = ''
        self.synthetic = synthetic
        self.client_ui_ext = False
        self.tokens = OrderedDict()
        self._html_cache = None

    @property
    def active_app(self):
        return self.pinned_app or self.detected_app or 'Codex'

    def _html(self):
        if os.environ.get('PURE_DEV_RELOAD') == '1' or self._html_cache is None:
            self._html_cache = build_mcp_html()
        return self._html_cache

    def _issue_token(self, app, thread_id):
        now = core.time.monotonic()
        expired = [k for k, v in self.tokens.items() if now - v['created'] > TOKEN_TTL_SEC]
        for k in expired:
            self.tokens.pop(k, None)
        while len(self.tokens) >= MAX_TOKENS:
            self.tokens.popitem(last=False)
        tok = secrets.token_urlsafe(24)
        self.tokens[tok] = {'app': app, 'thread_id': thread_id, 'created': now}
        return tok

    def _check_token(self, tok):
        if not isinstance(tok, str) or not tok:
            return None
        entry = self.tokens.get(tok)
        if not entry:
            return None
        if core.time.monotonic() - entry['created'] > TOKEN_TTL_SEC:
            self.tokens.pop(tok, None)
            return None
        self.tokens.move_to_end(tok)
        return entry

    def _resolve_verified_thread(self, app, req_meta):
        if not isinstance(req_meta, dict):
            return ''
        candidates = []
        for key in ('threadId', 'openai/threadId', 'conversationId', 'com.google.antigravity/conversationId', 'sessionId'):
            val = req_meta.get(key)
            if isinstance(val, str):
                candidates.append(val.strip())
        oai_sess = req_meta.get('openai/session')
        if isinstance(oai_sess, dict):
            for key in ('threadId', 'id', 'sessionId'):
                val = oai_sess.get(key)
                if isinstance(val, str):
                    candidates.append(val.strip())
        elif isinstance(oai_sess, str):
            candidates.append(oai_sess.strip())

        valid_uuids = [c for c in candidates if core.UUID_RE.fullmatch(c)]
        if not valid_uuids:
            return ''

        if self.synthetic:
            synth_ids = {s['id'] for s in _synthetic_sessions(app)}
            for uid in valid_uuids:
                if uid in synth_ids:
                    return uid
            return ''

        if not all(uid in core.sessions for uid in valid_uuids):
            core.list_sessions(include_icons=False)
        for uid in valid_uuids:
            s = core.sessions.get(uid)
            if s and s.get('app') == app and s.get('path'):
                return uid
        return ''

    def _handle_ui_rpc(self, args, meta=None, write=False):
        if not isinstance(args, dict):
            return self._ui_error('Некорректные аргументы')
        ctx = self._check_token(args.get('token'))
        if not ctx:
            return self._ui_error('Доступ запрещён: недействительный токен панели Pure')
        op = args.get('op')
        if op not in (('save','delete','create','restore') if write else ALLOWED_OPS):
            return self._ui_error('Операция не разрешена в встроенном режиме')

        app = ctx['app']
        bound_thread = ctx['thread_id']
        if op in ('create', 'restore'):
            try:
                return self._ui_ok(core.manage_markdown(args, ctx.get('editor', {})))
            except (ValueError, OSError) as exc:
                return self._ui_error(exc)
        if op in ('read', 'save', 'delete'):
            key = next((k for k, handle in ctx.get('rules', {}).items() if handle == args.get('key')), None)
            if not key or not ctx.get('selected') or ctx['selected'] != args.get('id'):
                return self._ui_error('Обновите список инструкций')
            try:
                if op == 'delete':
                    return self._ui_ok(core.manage_markdown(dict(args, key=key), ctx['editor']))
                readonly = key in ctx.get('readonly', ())
                if readonly and op != 'read':
                    return self._ui_error('Только чтение')
                data = core.fileop(dict(args, key=key))
                if readonly:
                    data['editable'] = False
                return self._ui_ok(data)
            except (ValueError, OSError) as exc:
                return self._ui_error(exc)
        verified = ''
        if meta and args.get('follow') and op in ('poll', 'inspect'):
            verified = self._resolve_verified_thread(app, meta)
            if verified and verified != bound_thread:
                ctx.pop('rules', None)
                ctx.pop('focused', None)
                ctx['thread_id'] = bound_thread = verified
        req_id = args.get('id') if isinstance(args.get('id'), str) else ''
        target_id = bound_thread if bound_thread else req_id.strip()

        if self.synthetic:
            return self._handle_synthetic_rpc(op, app, bound_thread, target_id, args)

        if op == 'list':
            raw = core.list_sessions(include_icons=True)
            res = {
                'sessions': _clean_sessions(raw.get('sessions'), app, bound_thread),
                'running': {k: bool(v) if k == app else False for k, v in (raw.get('running') or {}).items()},
                'error': raw.get('error', ''),
                'icons': raw.get('icons', {}),
                'lang': raw.get('lang', ''),
            }
            return self._ui_ok(res)

        raw = core.list_sessions(include_icons=False) if op == 'poll' or not core.sessions else None
        # A browser hint alone cannot change a server-bound panel. For a reused
        # panel, follow a local transition only after seeing the original chat.
        mode = 'host' if bound_thread else 'pinned'
        if bound_thread and args.get('follow'):
            items = [s for s in core.sessions.values() if s['app'] == app and s.get('path')]
            focused = core.focused_session(app, items)
            if focused == bound_thread:
                ctx['focused'] = focused
            elif not verified and focused is not None and (
                    ctx.get('focused') == bound_thread or (focused and focused == args.get('activeId'))):
                if focused:
                    ctx['focused'] = ctx['thread_id'] = bound_thread = target_id = focused
                else:
                    target_id, mode = '', 'waiting'
        if not bound_thread and args.get('follow'):
            target_id, mode = _follow(app, args, req_id)
        if target_id:
            if not core.UUID_RE.fullmatch(target_id):
                return self._ui_error('Некорректный идентификатор сессии')
            if target_id not in core.sessions:
                core.list_sessions(include_icons=False)
            sess = core.sessions.get(target_id)
            if not sess or sess.get('app') != app or not sess.get('path'):
                return self._ui_error('Сессия не найдена для текущего приложения')

        if op == 'inspect':
            q = {'app': app, 'id': target_id, 'empty': not bool(target_id), 'follow': False}
            snap = _panel_snapshot(core.inspect_target(q, (core.sessions.get(target_id), mode)), ctx)
            return self._ui_ok(snap)

        # op == 'poll'
        out = {
            'sessions': _clean_sessions(raw.get('sessions'), app, bound_thread),
            'running': {k: bool(v) if k == app else False for k, v in (raw.get('running') or {}).items()},
        }
        if args.get('overview'):
            q = {'app': app, 'id': target_id, 'empty': not bool(target_id), 'follow': False}
            snap = _panel_snapshot(core.inspect_target(q, (core.sessions.get(target_id), mode)), ctx)
            if args.get('hash') and snap.get('hash') == args.get('hash'):
                out['unchanged'] = True
            else:
                out['snapshot'] = snap
        return self._ui_ok(out)

    def _handle_synthetic_rpc(self, op, app, bound_thread, target_id, args):
        sessions = _clean_sessions(_synthetic_sessions(app), app, bound_thread)
        if op == 'list':
            return self._ui_ok({
                'sessions': sessions,
                'running': {'Codex': app == 'Codex', 'Antigravity': app == 'Antigravity', 'Claude Code': app == 'Claude Code'},
                'error': '',
                'icons': core.load_icons(),
                'lang': 'ru',
            })
        if target_id and not any(s['id'] == target_id for s in sessions):
            return self._ui_error('Сессия не найдена для текущего приложения')
        snap = _synthetic_report(app, target_id)
        if op == 'inspect':
            return self._ui_ok(snap)
        out = {
            'sessions': sessions,
            'running': {'Codex': app == 'Codex', 'Antigravity': app == 'Antigravity', 'Claude Code': app == 'Claude Code'},
        }
        if args.get('overview'):
            if args.get('hash') and snap.get('hash') == args.get('hash'):
                out['unchanged'] = True
            else:
                out['snapshot'] = snap
        return self._ui_ok(out)

    @staticmethod
    def _ui_ok(result):
        return {
            'content': [{'type': 'text', 'text': 'OK'}],
            'structuredContent': {'ok': True},
            '_meta': {'pure': {'result': result}},
        }

    @staticmethod
    def _ui_error(message):
        return {
            'content': [{'type': 'text', 'text': 'Pure UI request rejected.'}],
            'isError': True,
            '_meta': {'pure': {'error': str(message)[:240]}},
        }

    def tool_definitions(self):
        inspector_tool = {
            'name': 'pure_inspector',
            'title': 'Pure',
            'description': 'Open the Pure session and context inspector panel.',
            'inputSchema': {
                'type': 'object',
                'properties': {},
            },
            'annotations': {
                'readOnlyHint': True,
                'destructiveHint': False,
                'openWorldHint': False,
            },
            '_meta': {
                'ui': {
                    'resourceUri': RESOURCE_URI,
                    'visibility': ['model', 'app'],
                    'entrypoints': [{'type': 'thread'}],
                },
                'openai/ui': {
                    'entrypoints': [{'type': 'thread'}],
                },
                'openai/iconStyle': 'monochrome',
                'com.google.antigravity/ui': {
                    'entrypoints': [
                        {
                            'type': 'aux_pane',
                            'title': 'Pure',
                            'tabKey': 'resourceUri',
                        }
                    ],
                },
            },
        }
        if ICON_LIST:
            inspector_tool['icons'] = ICON_LIST

        rpc_tool = {
            'name': 'pure_ui_rpc',
            'title': 'Pure UI RPC',
            'description': 'Internal read-only UI bridge for the Pure MCP App.',
            'inputSchema': {
                'type': 'object',
                'properties': {
                    'token': {'type': 'string'},
                    'op': {'type': 'string', 'enum': list(ALLOWED_OPS)},
                    'id': {'type': 'string'},
                    'hash': {'type': 'string'},
                    'follow': {'type': 'boolean'},
                    'activeId': {'type': 'string'},
                    'workspace': {'type': 'string'},
                    'key': {'type': 'string'},
                    'overview': {'type': 'boolean'},
                    'full': {'type': 'boolean'},
                },
                'required': ['token', 'op'],
            },
            'annotations': {
                'readOnlyHint': True,
                'destructiveHint': False,
                'openWorldHint': False,
            },
            '_meta': {
                'ui': {
                    'visibility': ['app'],
                },
            },
        }
        save_tool = {
            'name': 'pure_save_rule', 'title': 'Pure · Manage Markdown',
            'description': 'Create, update, back up, delete or restore a user instruction or skill file.',
            'inputSchema': {
                'type': 'object',
                'properties': {key: {'type': 'string'} for key in ('token', 'id', 'key', 'version', 'text', 'action', 'scope')},
                'required': ['token', 'id', 'key', 'version', 'text'],
            },
            'annotations': {'readOnlyHint': False, 'destructiveHint': True, 'openWorldHint': False},
            '_meta': {'ui': {'visibility': ['app']}},
        }
        return [inspector_tool, rpc_tool, save_tool]

    def resource_meta(self):
        return {
            'ui': {
                'prefersBorder': False,
                'availableDisplayModes': ['inline', 'fullscreen'],
            }
        }

    def handle_request(self, msg):
        if not isinstance(msg, dict) or msg.get('jsonrpc') != '2.0':
            return {'jsonrpc': '2.0', 'id': msg.get('id') if isinstance(msg, dict) else None,
                    'error': {'code': -32600, 'message': 'Invalid Request'}}

        req_id = msg.get('id')
        method = msg.get('method')
        params = msg.get('params') if isinstance(msg.get('params'), dict) else {}

        # JSON-RPC notifications have no 'id'
        if 'id' not in msg:
            return None

        if method == 'initialize':
            client_proto = params.get('protocolVersion')
            proto = client_proto if client_proto in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
            self.detected_app = _detect_app_from_client(params.get('clientInfo'))
            caps = params.get('capabilities') if isinstance(params.get('capabilities'), dict) else {}
            exts = caps.get('extensions') if isinstance(caps.get('extensions'), dict) else {}
            self.client_ui_ext = 'io.modelcontextprotocol/ui' in exts
            server_info = {'name': 'pure', 'title': 'Pure', 'version': SERVER_VERSION}
            if ICON_LIST:
                server_info['icons'] = ICON_LIST
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'protocolVersion': proto,
                    'capabilities': {
                        'tools': {},
                        'resources': {},
                        'extensions': {
                            'io.modelcontextprotocol/ui': {
                                'mimeTypes': [RESOURCE_MIME],
                            }
                        },
                    },
                    'serverInfo': server_info,
                },
            }

        if method == 'ping':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {}}

        if method == 'tools/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'tools': self.tool_definitions()}}

        if method == 'resources/list':
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'resources': [
                        {
                            'uri': RESOURCE_URI,
                            'name': 'pure_inspector',
                            'title': 'Pure',
                            'description': 'Pure session and context inspector UI',
                            'mimeType': RESOURCE_MIME,
                            '_meta': self.resource_meta(),
                        }
                    ]
                },
            }

        if method == 'resources/templates/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'resourceTemplates': []}}

        if method == 'prompts/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'prompts': []}}

        if method == 'resources/read':
            uri = params.get('uri')
            if not isinstance(uri, str) or uri.split('?', 1)[0] != RESOURCE_URI:
                return {
                    'jsonrpc': '2.0',
                    'id': req_id,
                    'error': {'code': -32602, 'message': 'Unknown resource URI'},
                }
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'contents': [
                        {
                            'uri': uri,
                            'mimeType': RESOURCE_MIME,
                            'text': self._html(),
                            '_meta': self.resource_meta(),
                        }
                    ]
                },
            }

        if method == 'tools/call':
            name = params.get('name')
            args = params.get('arguments') if isinstance(params.get('arguments'), dict) else {}
            req_meta = params.get('_meta') if isinstance(params.get('_meta'), dict) else {}

            if name == 'pure_inspector':
                app = self.active_app
                thread_id = self._resolve_verified_thread(app, req_meta)
                token = self._issue_token(app, thread_id)
                return {
                    'jsonrpc': '2.0',
                    'id': req_id,
                    'result': {
                        'content': [{'type': 'text', 'text': f'Pure inspector opened ({app}).'}],
                        'structuredContent': {'ok': True, 'app': app, 'bound': bool(thread_id)},
                        '_meta': {
                            'pure': {
                                'token': token,
                                'app': app,
                                'threadId': thread_id,
                            }
                        },
                    },
                }

            if name in ('pure_ui_rpc', 'pure_save_rule'):
                write = name == 'pure_save_rule'
                if write:
                    args = dict(args, op=args.get('action', 'save'))
                return {
                    'jsonrpc': '2.0',
                    'id': req_id,
                    'result': self._handle_ui_rpc(args, req_meta, write),
                }

            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'error': {'code': -32602, 'message': f'Unknown tool: {name}'},
            }

        return {
            'jsonrpc': '2.0',
            'id': req_id,
            'error': {'code': -32601, 'message': f'Method not found: {method}'},
        }


def _read_frames(stream):
    while True:
        line = stream.readline()
        if not line:
            break
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower().startswith(b'content-length:'):
            length = int(stripped.split(b':', 1)[1].strip())
            while True:
                hdr = stream.readline()
                if not hdr or not hdr.strip():
                    break
            body = stream.read(length)
            if not body:
                break
            yield body, True
        else:
            yield stripped.lstrip(b'\xef\xbb\xbf'), False


def _write_frame(out, obj, use_headers=False):
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if use_headers:
        out.write(f'Content-Length: {len(raw)}\r\n\r\n'.encode('ascii') + raw)
    else:
        out.write(raw + b'\n')
    out.flush()


def main(argv=None):
    pinned_app, synthetic = _parse_args(sys.argv[1:] if argv is None else argv)
    srv = PureMcpServer(pinned_app=pinned_app, synthetic=synthetic)
    for raw, framed in _read_frames(sys.stdin.buffer):
        try:
            parsed = json.loads(raw.decode('utf-8-sig'))
        except ValueError:
            _write_frame(_PROTO_OUT, {
                'jsonrpc': '2.0', 'id': None,
                'error': {'code': -32700, 'message': 'Parse error'},
            }, framed)
            continue

        if isinstance(parsed, list):
            replies = [r for item in parsed if (r := srv.handle_request(item)) is not None]
            if replies:
                _write_frame(_PROTO_OUT, replies, framed)
        else:
            reply = srv.handle_request(parsed)
            if reply is not None:
                _write_frame(_PROTO_OUT, reply, framed)


if __name__ == '__main__':
    main()
