import json
from parsers import evidence
import re
from pathlib import Path
from parsers.common import (
    ACTIONS, RULE_NAMES, add_call, as_dict, as_int, as_list, blank, clean, command_reads, compact, context_event, first_line, jsonl, norm, read_for_call, result, tok
)


def agy_args(c):
    out = {}
    for k, v in as_dict(c.get('args')).items():
        try:
            out[k] = json.loads(v) if isinstance(v, str) else v
        except ValueError:
            out[k] = v
    return out


def agy_session(path, s=None, rows=None):
    s = s or blank()
    state = s["runtime"]
    prev_ctx = state.get('prev')
    pending = state.get('pending', [])

    def settle(cur_ctx):
        nonlocal prev_ctx, pending
        real = [(c, w) for c, w in pending if c is not None]
        if prev_ctx is not None and cur_ctx is not None and real:
            delta = max(0, cur_ctx - prev_ctx)
            if delta > 0:
                for c, _ in real:
                    c['estimate'] = 'delta'
                if len(real) == 1:
                    real[0][0]['tokens'] = delta
                else:
                    tot = sum(max(1, w) for _, w in real)
                    for c, w in real:
                        c['tokens'] = round(delta * max(1, w) / tot)
        pending = []
        if cur_ctx is not None:
            prev_ctx = cur_ctx

    gen_idx = state.get('idx', 0)
    for a in (jsonl(path) if rows is None else rows):
        typ = a.get('type')
        ts = str(a.get('created_at') or '')
        if typ == 'SYSTEM_MESSAGE':
            body = str(a.get('content') or '')
            if body:
                context_event(s, 'Системное сообщение', body, ts, 'system',
                              'Событие Antigravity · SYSTEM_MESSAGE')
        elif typ == 'USER_INPUT':
            gen_idx = 0
            pending = []
            prev_ctx = None
            c = str(a.get('content') or '')
            m = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', c, re.S)
            txt = clean((m.group(1) if m else c).strip(), 4000)
            if txt:
                s['messages'].append(dict(text=txt, time=ts, ctxAfter=None, calls=[]))
        elif typ == 'PLANNER_RESPONSE':
            if isinstance(a.get('model'), str) and a['model']:
                s['model'] = a['model']
            u = as_int(a.get('input_tokens')) + as_int(a.get('cache_read_tokens'))
            settle(u if u else None)
            if u:
                s['used'] = u
                s['cached'] = as_int(a.get('cache_read_tokens')) if a.get(
                    'cache_read_tokens') is not None else None
                s['first'] = s['first'] or u
                if s['messages']:
                    s['messages'][-1]['ctxAfter'] = u
            gen_idx = 0
            for tc in as_list(a.get('tool_calls')):
                if not isinstance(tc, dict):
                    continue
                n = str(tc.get('name') or '')
                g = agy_args(tc)
                raw_arg = json.dumps(g, ensure_ascii=False, indent=2)
                w = tok(raw_arg)
                fp = str(g.get('Path') or '')
                if n in ('update_focus', 'update_steps', 'manage_task', 'schedule'):
                    c = add_call(s, 'plan', ACTIONS[n], 'Управление задачей', w, raw_arg, True, ts)
                elif n == 'call_mcp_tool':
                    srv = str(g.get('ServerName') or '')
                    tl = str(g.get('ToolName') or '')
                    s['usedMcp'][norm(srv)] += 1
                    c = add_call(s, 'mcp', f'{srv} · {tl}', 'Вызов MCP-инструмента', w, raw_arg, True, ts)
                elif n in ('invoke_subagent', 'define_subagent'):
                    c = add_call(s, 'agent', str(g.get('Role') or g.get('Name') or 'Субагент'),
                                 'Запуск субагента', w, str(g.get('Prompt') or raw_arg), True, ts)
                elif n == 'read_file' and Path(fp).name.lower() == 'skill.md':
                    sn = Path(fp).parent.name
                    s['usedSkills'][norm(sn)] += 1
                    c = add_call(s, 'skill', sn, 'Чтение инструкции скилла (SKILL.md)', w, fp, True, ts, fp)
                elif n == 'read_file' and Path(fp).name.lower() in RULE_NAMES:
                    c = add_call(s, 'rule', Path(fp).name, 'Чтение файла инструкций', w, fp, True, ts, fp)
                elif n == 'read_file':
                    p_obj = Path(fp) if fp else None
                    par = p_obj.parent.name if p_obj and p_obj.parent.name else ''
                    c = add_call(s, 'file_read', p_obj.name if p_obj else 'Чтение файла',
                                 'Чтение файла' + (f' · {par}' if par else ''), w, fp, True, ts, fp)
                elif n in ('edit_file', 'write_file'):
                    p_obj = Path(fp) if fp else None
                    c = add_call(s, 'file_edit', p_obj.name if p_obj else n, 'Изменение файла' if n ==
                                 'edit_file' else 'Запись файла', w, raw_arg, True, ts, fp)
                elif n == 'run_command':
                    cmd = str(g.get('CommandLine') or '')
                    c = add_call(s, 'cmd', str(g.get('toolSummary') or first_line(
                        cmd, 'Команда')[:85]), 'Команда терминала', w, cmd, True, ts)
                    read_for_call(s, c, command_reads(cmd))
                elif n == 'search_web':
                    c = add_call(s, 'search', str(g.get('query') or 'Поиск в интернете')
                                 [:90], 'Поиск в интернете', w, raw_arg, True, ts)
                else:
                    c = add_call(s, 'tool', (n or 'tool') + (' · ' + Path(fp).name if fp else ''),
                                 'Инструмент харнесса', w, raw_arg, True, ts, fp)
                c['tool'] = n
                if n in ACTIONS and c['kind'] != 'plan':
                    c['sub'] = ACTIONS[n]
                if n == 'define_subagent':
                    c['sub'] = 'Настройка субагента'
                if n in ('read_file', 'invoke_subagent', 'define_subagent'):
                    c['detail'] = clean(raw_arg, 16000)
                if n in ('grep_search', 'find_by_name'):
                    c['kind'] = 'search'
                evidence.request(c, g, command=cmd if n == 'run_command' else '')
                pending.append([c, w])
        elif typ == 'GENERIC':
            body = str(a.get('content') or '')
            if gen_idx < len(pending):
                c, w = pending[gen_idx]
                gen_idx += 1
                if c is not None:
                    pending[gen_idx - 1][1] = w + tok(body)
                    result(c, body or str(a.get('error') or ''), a.get('exit_code')
                           not in (None, 0) or a.get('status') == 'ERROR' or bool(a.get('error')), ordered=True)
                    evidence.response(c, body, ts, a.get('exit_code'))
                    if a.get('truncated_fields'):
                        evidence.field(c, 'Журнал', 'Часть полей сокращена источником')
        elif typ == 'CHECKPOINT':
            compact(s, str(a.get('content') or ''), ts)
            prev_ctx = None
            pending = []
            gen_idx = 0
        elif typ == 'ERROR_MESSAGE':
            body = str(a.get('error') or a.get('content') or '')
            context_event(s, 'Ошибка выполнения', body, ts, 'error', 'Системная ошибка шага')['ok'] = False
    state.update(prev=prev_ctx, pending=pending, idx=gen_idx)
    return s
