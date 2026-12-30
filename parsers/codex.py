import json
from parsers import evidence
import re
from pathlib import Path
from parsers.common import (
    ACTIONS, add_call, as_dict, as_int, as_list, blank, clean, command_reads, compact, context_event, first_line, jsonl, norm, read_for_call, result, text, tok
)

CODEX_SKIP = ('<command_sessions>', '<turn_aborted', '<system_notification', '<subagent_notification')
CODEX_LABELS = [
    ('You are Codex', 'Системные инструкции Codex'), ('## Memory', 'Память Codex (memories)'),
    ('<app-context>', 'Контекст приложения Codex'), ('<skills_instructions>', 'Каталог скиллов'),
    ('<permissions', 'Разрешения и песочница'), ('<tools>', 'Каталог отложенных инструментов'),
    ('<multi_agent_role>', 'Роль в команде агентов'), ('<multi_agent_mode>', 'Режим субагентов'),
    ('<collaboration_mode>', 'Режим работы'), ('<personality', 'Личность'),
    ('# AGENTS.md instructions', 'AGENTS.md (ваши инструкции)'),
    ('<environment_context>', 'Окружение (папка, оболочка, дата)'), ('<user_instructions>', 'Инструкции пользователя')
]


def codex_label(t, role):
    st = t.lstrip()
    for pre, label in CODEX_LABELS:
        if role == 'user' and pre not in ('# AGENTS.md instructions', '<environment_context>', '<user_instructions>'):
            continue
        if st.startswith(pre):
            if pre == '# AGENTS.md instructions':
                m = re.match(r'# AGENTS\.md instructions for (.+)', st)
                if m:
                    return 'AGENTS.md · ' + Path(m.group(1).strip()).name
            return label
    if role != 'user' and '### Older Memory' in st[:800]:
        return 'Память: старые темы'
    if role == 'developer':
        head = next((l.strip('# ').strip() for l in st.splitlines() if l.strip()), 'Инструкции')
        return 'Инструкции: ' + head[:40]
    return None


def codex_session(path, s=None, rows=None):
    s = s or blank()
    state = s["runtime"]
    roots = state.setdefault('roots', {})
    seen_skills = state.setdefault('seen', set())
    call_map = state.setdefault('calls', {})
    mcp_seen_ids = state.setdefault('mcp', set())
    for a in (jsonl(path) if rows is None else rows):
        t = a.get('type')
        p = as_dict(a.get('payload'))
        k = p.get('type')
        ts = str(a.get('timestamp') or '')
        if t in ('session_meta', 'turn_context'):
            if isinstance(p.get('cwd'), str) and p['cwd']:
                s['cwd'] = p['cwd']
            if isinstance(p.get('model'), str) and p['model']:
                s['model'] = p['model']
        if t == 'compacted' or k == 'context_compacted':
            if not (k == 'context_compacted' and state.get('compact')):
                compact(s, str(p.get('message') or 'История заменена сводкой'), ts)
            state['compact'] = t == 'compacted'
        if k == 'task_started':
            state['compact'] = False
        if t == 'event_msg':
            if k == 'task_started' and as_int(p.get('model_context_window')):
                s['limit'] = as_int(p.get('model_context_window'))
            elif k == 'token_count':
                info = as_dict(p.get('info'))
                last = as_dict(info.get('last_token_usage'))
                if as_int(info.get('model_context_window')):
                    s['limit'] = as_int(info.get('model_context_window'))
                inp = as_int(last.get('input_tokens'))
                if inp:
                    s['used'] = inp
                    s['cached'] = as_int(last.get('cached_input_tokens')) if last.get(
                        'cached_input_tokens') is not None else None
                    s['first'] = s['first'] or inp
                    if s['messages']:
                        s['messages'][-1]['ctxAfter'] = inp
                rates = as_dict(p.get('rate_limits'))
                if rates.get('limit_id') in (None, 'codex'):
                    for qk in ('primary', 'secondary'):
                        r = as_dict(rates.get(qk))
                        if isinstance(r.get('used_percent'), (int, float)):
                            s['quotas'][qk] = {x: r.get(x) for x in (
                                'used_percent', 'window_minutes', 'resets_at')}
            elif k in ('hook_started', 'hook_completed'):
                c = context_event(s, str(p.get('name') or 'Хук'), json.dumps(
                    p, ensure_ascii=False, indent=2), ts, 'hook', 'Событие хука · ' + str(p.get('status') or k))
                c['tokens'] = 0
                c['tool'] = k
                c['hookId'] = str(p.get('hook_run_id') or p.get('run_id') or p.get('id') or '')
                evidence.field(c, 'Событие', p.get('event') or p.get('hook_event_name') or k)
                evidence.field(c, 'Состояние', p.get('status'))
                evidence.field(c, 'Обработчик', p.get('command'))
                evidence.field(c, 'Вывод', p.get('output') or p.get('stdout'))
                evidence.field(c, 'Длительность, мс', p.get('duration_ms'))
                c['ok'] = p.get('status') not in ('error', 'failed')
            elif k == 'item_completed':
                i = as_dict(p.get('item'))
                typ = i.get('type')
                status = str(i.get('status') or '')
                bad = status in ('failed', 'declined', 'error') or i.get('exit_code') not in (0, None)
                if typ == 'McpToolCall':
                    iid = i.get('id') if isinstance(i.get('id'), str) else ''
                    srv = str(i.get('server') or '')
                    tool = str(i.get('tool') or '')
                    c = call_map.get(iid) if iid else None
                    if not iid or iid not in mcp_seen_ids:
                        if iid:
                            mcp_seen_ids.add(iid)
                        s['usedMcp'][norm(srv)] += 1
                        if srv == 'codex_apps' and tool:
                            s['usedMcp'][norm(f'{srv}__{tool.split(".")[0]}')] += 1
                    if not c:
                        raw = json.dumps(i.get('arguments'), ensure_ascii=False)
                        c = add_call(s, 'mcp', f'{srv} · {tool}',
                                     'Вызов MCP-сервера', tok(raw), raw, not bad, ts)
                        if iid:
                            call_map[iid] = c
                    c.update(kind='mcp', name=clean(f'{srv} · {tool}', 140), tool=clean(tool, 140),
                             sub='Вызов MCP-сервера', ok=c['ok'] and not bad)
                    evidence.request(c, i.get('arguments'))
                    evidence.field(c, 'Состояние', status)
                    evidence.field(c, 'Длительность, мс', i.get('duration_ms'))
                    value = i.get('result')
                    if value is not None:
                        if 'received' not in c:
                            output = value if isinstance(value, str) else json.dumps(
                                value, ensure_ascii=False)
                            result(c, output, bad)
                            c['itemOutput'] = True
                        evidence.structured(c, value)
                    if i.get('error'):
                        c['ok'] = False
                        evidence.field(c, 'Ошибка', as_dict(i['error']).get('message') or i['error'])
        if t != 'response_item':
            continue
        if k == 'additional_tools':
            for ns in as_list(p.get('tools')):
                if not isinstance(ns, dict):
                    continue
                body = json.dumps(ns, ensure_ascii=False)
                name = str(ns.get('name') or '')
                s['blocks']['Инструменты: ' + name] = dict(text=body, kind='tools')
                if s['messages']:
                    context_event(s, name, body, ts, 'catalog', 'Схема инструмента добавлена в журнал')
                if name.startswith('mcp__'):
                    s['namespaces'][name] = (str(ns.get('description') or ''), body)
        elif k == 'hook_prompt':
            tx = text(p.get('content')) or json.dumps(p, ensure_ascii=False)
            context_event(s, 'Инструкция хука', tx, ts, 'hook', 'Текст hook_prompt в журнале')
        elif k == 'message' and p.get('role') in ('developer', 'user', 'system'):
            raw_parts = p.get('content')
            parts = [c['text'] for c in raw_parts if isinstance(c, dict) and str(c.get('type') or '').lower() in ('text', 'input_text', 'output_text') and isinstance(
                c.get('text'), str)] if isinstance(raw_parts, list) else ([raw_parts] if isinstance(raw_parts, str) else [])
            chunks = []
            for tx in parts:
                # Codex can split its memory summary mid-word across adjacent text parts.
                if (p['role'] == 'developer' and chunks and chunks[-1].lstrip().startswith('## Memory')
                        and 'MEMORY_SUMMARY BEGINS' in chunks[-1] and 'MEMORY_SUMMARY ENDS' not in chunks[-1]
                        and not tx.lstrip().startswith('<')):
                    chunks[-1] += tx
                    continue
                head, sep, tail = tx.partition('<environment_context>')
                if head.lstrip().startswith('# AGENTS.md instructions'):
                    chunks.extend(re.split(r'(?m)(?=^# AGENTS\.md instructions(?: for [^\r\n]+)?\r?$)', head))
                else:
                    chunks.append(head)
                if sep:
                    chunks.append(sep+tail)
            user_texts = []
            for tx in chunks:
                st = tx.lstrip()
                if not st or st.startswith(CODEX_SKIP):
                    continue
                if st.startswith('<skill>'):
                    match = re.search(r'<name>([^<]+)</name>', st)
                    sn = match.group(1) if match else 'Навык'
                    context_event(s, sn, tx, ts, 'skill', 'Инструкция навыка в сообщении модели')
                    continue
                label = codex_label(st, p['role'])
                if not label and p['role'] == 'system':
                    label = 'Системное сообщение'
                if label:
                    kind = 'rules' if 'AGENTS' in label or 'пользователя' in label else 'skills' if 'скилл' in label else 'memory' if 'Память' in label else 'tools' if 'инструмент' in label.lower() else 'system'
                    if st.startswith(('<environment_context>', '<permissions')):
                        kind = 'environment'
                    elif st.startswith('<app-context>'):
                        kind = 'environment'
                    elif label == 'Каталог отложенных инструментов':
                        kind = 'catalog'
                    elif label == 'Каталог скиллов':
                        kind = 'skills'
                    elif st.startswith('You are Codex') or (kind == 'system' and p['role'] == 'developer'):
                        kind = 'developer'
                    if s['messages']:
                        context_event(s, label, tx, ts, {'rules': 'rule', 'skills': 'catalog', 'tools': 'catalog'}.get(
                            kind, kind), 'Сообщение для модели · ' + p['role'])
                    if label == 'Каталог скиллов' and label in s['blocks'] and 'Host skills update' in st and not s['blocks'][label].get('historical'):
                        s['blocks'][label]['text'] += '\n\n' + tx
                    else:
                        s['blocks'][label] = dict(text=tx, kind=kind, role=p['role'])
                    if label == 'Каталог скиллов':
                        roots.update(re.findall(r'`(r\d+)`\s*=\s*`([^`]+)`', tx))
                        for n, f in re.findall(r'(?m)^- ([^:\n]+(?::[^:\n(]+)?): .*?\(file: ([^)]+)\)', tx):
                            full = re.sub(r'^(r\d+)', lambda m: roots.get(m.group(1), m.group(1)), f.strip())
                            if (n, full) not in seen_skills:
                                seen_skills.add((n, full))
                                s['skills'].append((n, full))
                    if label == 'Каталог отложенных инструментов':
                        for n, d in re.findall(r'(?m)^- (mcp__[\w-]+): (.*)$', tx):
                            s['namespaces'].setdefault(n, (d, d))
                elif p['role'] == 'user':
                    user_texts.append(tx)
            if user_texts:
                msg_txt = clean('\n'.join(user_texts).split('# My request:')[-1].strip(), 4000)
                if msg_txt:
                    s['messages'].append(dict(text=msg_txt, time=ts, ctxAfter=None, calls=[]))
        elif k in ('function_call', 'custom_tool_call'):
            name = str(p.get('name') or '')
            namespace = str(p.get('namespace') or '')
            if namespace.startswith('mcp__') and not name.startswith('mcp__'):
                name = namespace+'__'+name
            val = p.get('arguments') if p.get('arguments') is not None else p.get('input')
            cid = p.get('call_id') if isinstance(p.get('call_id'), str) else ''
            val_s = val if isinstance(val, str) else json.dumps(val or '', ensure_ascii=False)
            try:
                args = json.loads(val_s) if isinstance(val, str) else (val if isinstance(val, dict) else {})
            except ValueError:
                args = {}
            args = as_dict(args)
            cmd_line = str(args.get('cmd') or args.get('command') or '')
            nested = []
            if name == 'exec' and not cmd_line:
                # The wrapper often contains JS. Never evaluate text from a session.
                match = re.search(
                    r'''\b(?:tools\.)?exec_command\s*\(\s*\{\s*["']?cmd["']?\s*:\s*("(?:\\.|[^"\\])*"|'[^']*'|\x60[^\x60]*\x60)''', val_s)
                if match:
                    raw = match.group(1)
                    try:
                        cmd_line = json.loads(raw) if raw.startswith('"') else raw[1:-1]
                    except ValueError:
                        pass
            if cid and cid in call_map and call_map[cid]['kind'] == 'mcp':
                evidence.request(call_map[cid], args)
                continue
            if name.startswith('mcp__'):
                parts_m = name.split('__')
                srv = parts_m[1] if len(parts_m) > 1 else name
                tl = ' · '.join(parts_m[2:]) or name
                if cid:
                    mcp_seen_ids.add(cid)
                s['usedMcp'][norm(srv)] += 1
                c = add_call(s, 'mcp', f'{srv} · {tl}', 'Вызов MCP-инструмента', tok(val_s), val_s, True, ts)
            elif name in ('spawn_agent', 'spawnAgent'):
                c = add_call(s, 'agent', str(args.get('task_name') or 'Субагент'),
                             'Запуск субагента', tok(val_s), str(args.get('message') or val_s), True, ts)
            elif name in ('edit_file', 'write_file', 'Edit', 'Write', 'MultiEdit'):
                fp = str(args.get('file_path') or args.get('path') or args.get('Path') or '')
                c = add_call(s, 'file_edit', Path(fp).name if fp else name, 'Изменение файла', tok(val_s), val_s, True, ts, fp)
            elif name == 'apply_patch':
                m_f = re.search(r'\*\*\* (?:Update|Add|Delete) File:\s*(.+)', val_s)
                fp = m_f.group(1).strip() if m_f else ''
                c = add_call(s, 'file_edit', Path(fp).name if fp else 'Правка файла',
                             'Изменение файла (apply_patch)', tok(val_s), val_s, True, ts, fp)
            else:
                nested = re.findall(r'\btools\.([a-zA-Z_0-9]+)\s*\(', val_s) if name == 'exec' else []
                title = first_line(cmd_line, ', '.join(dict.fromkeys(nested)) or name or 'Инструмент')[:90]
                sub = 'Команда терминала' if cmd_line else ACTIONS.get(name, 'Вызов инструмента')
                c = add_call(s, 'cmd' if cmd_line else 'tool', title, sub, tok(val_s), val_s, True, ts)
                paths = command_reads(cmd_line) if name in (
                    'exec', 'exec_command', 'shell_command', 'shell') else []
                if name in ('read_file', 'Read'):
                    paths = [str(args.get('path') or args.get('file_path') or '')]
                if name in ('exec', 'exec_command') and not paths and nested == ['apply_patch']:
                    c.update(kind='file_edit', sub='Патч в коде обвязки')
                if name == 'exec' and len(nested) == 1 and nested[0].startswith('mcp__'):
                    srv, _, tl = nested[0][5:].partition('__')
                    c.update(kind='mcp', name=srv + ' · ' + tl, sub='Вызов MCP в коде обвязки')
                    s['usedMcp'][norm(srv)] += 1
                elif paths:
                    c.update(kind='file_read', sub='Чтение файла')
                    read_for_call(s, c, paths)
            if name in ('web_search', 'search_web', 'web_fetch'):
                c.update(kind='search', name=clean(args.get('query')
                         or args.get('url') or name, 140), sub='Поиск в интернете')
            if name in ('update_plan', 'plan'):
                c.update(kind='plan', sub='Обновление плана')
            if name in ('wait_agent', 'send_message', 'close_agent', 'followup_task', 'interrupt_agent'):
                c.update(kind='agent', sub='Управление субагентом')
            if name in ('spawn_agent', 'spawnAgent'):
                c['detail'] = clean(val_s, 16000)
            patch = val_s if name == 'apply_patch' else ''
            if nested == ['apply_patch']:
                literal = re.search(r'tools\.apply_patch\(\s*\x60([^\x60]*)\x60\s*\)', val_s)
                if literal and '$' + '{' not in literal[1]:
                    patch = literal[1]
            evidence.request(c, args, command=cmd_line, patch=patch)
            c['tool'] = name
            c['functionName'] = name
            if isinstance(p.get('namespace'), str):
                c['namespace'] = p['namespace']
            if name == 'exec' and nested:
                c['tool'] = 'exec · ' + ', '.join(dict.fromkeys(nested))
            if name == 'exec' and c['kind'] == 'tool':
                # Unknown helper: a command literal alone is insufficient proof.
                for literal in re.findall(r'[\x60"\x27]((?:Get-Content|cat|type)\s+[^"\x27\x60\n]+)', val_s, re.I):
                    paths = command_reads(literal)
                    if paths:
                        c['possibleReads'] = paths
                        break
            if cid:
                call_map[cid] = c
        elif k in ('function_call_output', 'custom_tool_call_output'):
            cid = p.get('call_id') if isinstance(p.get('call_id'), str) else ''
            out = p.get('output') or ''
            if isinstance(out, list):
                out_s = '\n'.join(str(x.get('text') or '[' + str(x.get('type') or 'вложение') + ']')
                                  if isinstance(x, dict) else str(x) for x in out)
            else:
                out_s = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
            if cid and cid in call_map:
                c = call_map[cid]
                # Parse only transport headers, never phrases appearing in arbitrary output.
                exit_match = re.search(
                    r'(?m)^(?:Process exited with code |Exit code: )(-?\d{1,9})\s*$', out_s.split('Output:', 1)[0][:400])
                code = int(exit_match[1]) if exit_match else None
                duration = None
                envelope = out_s.partition('\nOutput:\n')[2].strip() or out_s.strip()
                wrapped = as_dict(evidence.unpack(envelope))
                if isinstance(wrapped.get('output'), str) and 'exit_code' in wrapped:
                    code = wrapped['exit_code']
                    duration = wrapped.get('wall_time_seconds')
                    out_s = wrapped['output']
                bad = code not in (0, None) or out_s.startswith(('Script failed\n', 'Error executing tool'))
                candidates = c.pop('possibleReads', [])
                if candidates and not bad:
                    matched = [p for p in candidates if Path(p).name.lower() == 'skill.md' and
                               re.search(r'(?im)^name:\s*["\x27]?' + re.escape(Path(p).parent.name) + r'(?=["\x27\s]|$)', out_s)]
                    if matched:
                        read_for_call(s, c, matched)
                if not c.pop('itemOutput', False):
                    result(c, out_s, bool(bad))
                evidence.response(c, out_s, ts, code, duration)
        elif k == 'web_search_call':
            q = str(as_dict(p.get('action')).get('query') or '')
            c = add_call(s, 'search', q or 'Поиск в сети', 'Веб-поиск',
                         tok(q), json.dumps(p, ensure_ascii=False), True, ts)
            c['tool'] = k
            evidence.request(c, p.get('action'))
            evidence.structured(c, p.get('action'))
            evidence.field(c, 'Состояние', p.get('status'))
            if p.get('status') == 'failed':
                c['ok'] = False
    return s
