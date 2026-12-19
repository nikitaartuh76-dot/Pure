import json
from parsers import evidence
from pathlib import Path
from parsers.common import (
    ACTIONS, RULE_NAMES, add_call, as_dict, as_int, as_list, blank, clean, command_reads, compact, context_event, first_line, jsonl, norm, read_for_call, result, text, tok
)


def _claude_result_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        bits = []
        for b in content:
            if not isinstance(b, dict):
                continue
            bt = str(b.get('type') or '')
            if bt == 'text':
                bits.append(str(b.get('text') or ''))
            elif bt in ('image', 'document'):
                bits.append(f'[{bt}]')
            else:
                bits.append(json.dumps(b, ensure_ascii=False)[:600])
        return '\n'.join(bits)
    return str(content or '')[:4000]


def claude_session(path, s=None, rows=None):
    s = s or blank()
    state = s["runtime"]
    call_map = state.setdefault('calls', {})
    for a in (jsonl(path) if rows is None else rows):
        if a.get('isSidechain'):
            continue
        if isinstance(a.get('cwd'), str) and a['cwd']:
            s['cwd'] = a['cwd']
        msg = as_dict(a.get('message'))
        parts = msg.get('content')
        ts = str(a.get('timestamp') or '')
        if a.get('subtype') == 'compact_boundary':
            compact(s, str(a.get('summary') or a.get('content') or 'История сжата'), ts)
            continue
        if a.get('type') == 'user':
            has_tr = False
            if isinstance(parts, list):
                for x in parts:
                    if isinstance(x, dict) and x.get('type') == 'tool_result':
                        has_tr = True
                        tid = x.get('tool_use_id')
                        if isinstance(tid, str) and tid in call_map:
                            c = call_map[tid]
                            res_t = _claude_result_text(x.get('content'))
                            result(c, res_t, bool(x.get('is_error')))
                            evidence.response(c, res_t, ts, as_dict(a.get('toolUseResult')).get('exitCode'))
            if (a.get('isMeta') or text(parts).lstrip().startswith('<system-reminder>')) and text(parts).strip():
                context_event(s, 'Служебное сообщение', text(parts), ts,
                              'system', 'Запись Claude Code · isMeta')
            if not a.get('isMeta') and not has_tr:
                tx = text(parts).strip()
                if tx and not tx.startswith(('<system-reminder>', '<local-command-', '<command-name>')):
                    s['messages'].append(dict(text=clean(tx, 4000), time=ts, ctxAfter=None, calls=[]))
            continue
        if a.get('type') != 'assistant':
            continue
        if isinstance(msg.get('model'), str) and msg['model']:
            s['model'] = msg['model']
        u = as_dict(msg.get('usage'))
        total = sum(as_int(u.get(k))
                    for k in ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'))
        if total:
            s['used'] = total
            s['cached'] = as_int(u.get('cache_read_input_tokens')) if u.get(
                'cache_read_input_tokens') is not None else None
            s['first'] = s['first'] or total
            if s['messages']:
                s['messages'][-1]['ctxAfter'] = total
        for x in as_list(parts):
            if not isinstance(x, dict) or x.get('type') != 'tool_use':
                continue
            n = str(x.get('name') or '')
            g = as_dict(x.get('input'))
            raw = json.dumps(g, ensure_ascii=False, indent=2)
            w = tok(raw)
            fp = str(g.get('file_path') or g.get('path') or '')
            if n == 'Skill':
                sn = str(g.get('skill') or 'Скилл')
                s['usedSkills'][norm(sn)] += 1
                c = add_call(s, 'skill', sn, 'Вызов скилла', w, raw, True, ts)
            elif n.startswith('mcp__'):
                parts_m = n.split('__')
                srv = parts_m[1] if len(parts_m) > 1 else n
                s['usedMcp'][norm(srv)] += 1
                c = add_call(s, 'mcp', n[5:].replace('__', ' · '), 'Вызов MCP-инструмента', w, raw, True, ts)
            elif n in ('Task', 'Agent'):
                c = add_call(s, 'agent', str(g.get('description') or 'Субагент'),
                             'Запуск субагента', w, str(g.get('prompt') or raw), True, ts)
            elif n == 'Read' and Path(fp).name.lower() == 'skill.md':
                sn = Path(fp).parent.name
                s['usedSkills'][norm(sn)] += 1
                c = add_call(s, 'skill', sn, 'Чтение инструкции скилла (SKILL.md)', w, fp, True, ts, fp)
            elif n == 'Read':
                c = add_call(s, 'file_read', Path(fp).name if fp else 'Read',
                             'Чтение файла', w, fp or raw, True, ts, fp)
            elif n in ('Edit', 'Write', 'MultiEdit'):
                c = add_call(s, 'file_edit', Path(fp).name if fp else n,
                             'Изменение файла', w, raw, True, ts, fp)
            elif n == 'Bash':
                c = add_call(s, 'cmd', first_line(g.get('command'), 'Команда')[
                             :90], 'Команда терминала', w, str(g.get('command') or raw), True, ts)
            elif n in ('WebSearch', 'WebFetch'):
                c = add_call(s, 'search', str(g.get('query') or g.get('url') or n)
                             [:90], 'Веб-поиск', w, raw, True, ts)
            else:
                c = add_call(s, 'tool', n or 'tool', 'Инструмент', w, raw, True, ts, fp)
            c['tool'] = n
            if n in ('Glob', 'Grep'):
                c.update(kind='search', name=clean(g.get('pattern') or n, 140))
            if n in ('TodoWrite', 'TaskCreate', 'TaskUpdate'):
                c['kind'] = 'plan'
            if n in ('Read', 'Task', 'Agent', 'Skill'):
                c['detail'] = clean(raw, 16000)
            if n in ACTIONS:
                c['sub'] = ACTIONS[n]
            if n == 'Read' and Path(fp).name.lower() in RULE_NAMES:
                c.update(kind='rule', sub='Запрошено чтение правил')
            if n == 'Bash':
                read_for_call(s, c, command_reads(str(g.get('command') or '')))
            evidence.request(c, g, command=str(g.get('command') or '') if n == 'Bash' else '')
            if isinstance(x.get('id'), str):
                call_map[x['id']] = c
    return s
