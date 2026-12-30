"""Small, bounded summaries of recorded fields. Never execute a logged command."""
import json
from difflib import SequenceMatcher
import re
from datetime import datetime
from parsers.common import as_dict, clean


def field(c, label, value, limit=320):
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        value = clean(str(value), limit + 1).strip()
        if value:
            c.setdefault('facts', {})[label] = value[:limit] + ('…' if len(value) > limit else '')


def unpack(value):
    if isinstance(value, str) and value.lstrip().startswith(('{', '[')):
        try:
            return json.loads(value)
        except (ValueError, RecursionError):
            return None
    return value


def choice(d, *names):
    return next((d[k] for k in names if k in d and d[k] not in (None, '')), None)


def preview(c, key, value):
    masked = clean(value, 16001)
    c[key] = masked[:16000]
    if len(masked) > 16000:
        c['previewClipped'] = True


def patch_fields(c, args, patch):
    # The proposal can fail, or touch only part of a file. Never claim an applied diff.
    if isinstance(patch, str) and patch.lstrip().startswith('*** Begin Patch'):
        files = re.findall(r'(?m)^\*\*\* (?:Update|Delete|Add) File: ([^\r\n]+)', patch)
        if not files:
            return
        field(c, 'Файлы патча', '\n'.join(files), 600)
        lines = patch.splitlines()
        preview(c, 'diff', patch)
    else:
        raw_edits = choice(args, 'edits', 'Edits')
        if any(isinstance(v, str) and re.search(r'<truncated \d+ bytes>', v)
               for v in (raw_edits, args.get('Content'), args.get('Target'), args.get('Replacement'))):
            c['sourceClipped'] = True
        edits = unpack(raw_edits) or [args]
        if not isinstance(edits, list):
            return
        lines = []
        for edit in edits[:50]:
            edit = as_dict(unpack(edit))
            before = choice(edit, 'old_string', 'Target')
            after = choice(edit, 'new_string', 'Replacement')
            if not isinstance(before, str) and not isinstance(after, str):
                continue
            if lines:
                lines.append('@@')
            old, new = [clean(v, len(v)).splitlines() if isinstance(v, str) else [] for v in (before, after)]
            if max(len(old), len(new)) > 500:
                lines.extend('-'+v for v in old)
                lines.extend('+'+v for v in new)
                continue
            for op, i, j, k, end in SequenceMatcher(None, old, new).get_opcodes():
                if op == 'equal':
                    lines.extend(' '+v for v in old[i:j])
                else:
                    lines.extend('-'+v for v in old[i:j])
                    lines.extend('+'+v for v in new[k:end])
        if len(edits) > 50:
            c['previewClipped'] = True
        if lines:
            preview(c, 'diff', '\n'.join(lines))
    plus = sum(x.startswith('+') for x in lines)
    minus = sum(x.startswith('-') for x in lines)
    if plus or minus:
        field(c, 'В запросе', f'+{plus}  −{minus} строк')


def request(c, args, command='', patch=''):
    args = as_dict(unpack(args))
    kind = c['kind']
    if kind == 'mcp':
        nested = as_dict(unpack(choice(args, 'Arguments', 'arguments')))
        args = nested or args
        server, _, method = c['name'].partition(' · ')
        field(c, 'Сервер', server)
        field(c, 'Метод', method)
        field(c, 'Библиотека', choice(args, 'libraryId', 'library_id', 'libraryName', 'library'))
        field(c, 'Параметры', ', '.join(str(k) for k in list(args)[:12]
              if k not in ('libraryId', 'library_id', 'libraryName', 'library', 'query', 'q', 'ServerName', 'ToolName')))
    if kind in ('search', 'mcp'):
        field(c, 'Запрос', choice(args, 'query', 'q', 'pattern', 'url', 'search_query'))
        field(c, 'Домен', args.get('domain'))
    if kind == 'agent':
        field(c, 'Задача', choice(args, 'message', 'prompt', 'Prompt', 'description'), 600)
        field(c, 'Роль', choice(args, 'agent_type', 'subagent_type', 'Role', 'TypeName'))
        field(c, 'Модель', choice(args, 'Model', 'model'))
    if kind == 'plan':
        tasks = unpack(choice(args, 'plan', 'todos', 'Steps', 'steps'))
        if isinstance(tasks, list):
            c['steps'] = [dict(title=clean(choice(t, 'step', 'content', 'title'), 300),
                               status=clean(t.get('status'), 30)) for t in tasks[:50]
                          if isinstance(t, dict) and choice(t, 'step', 'content', 'title')]
    if command:
        field(c, 'Команда', command, 480)
        field(c, 'Папка', choice(args, 'cwd', 'workdir', 'WorkingDirectory'))
        for pattern, action in (
            (r'dotnet\s+test\b|(?:python\s+-m\s+)?pytest\b|npm\s+test\b', 'Запуск тестов'),
            (r'dotnet\s+build\b|npm\s+run\s+build\b', 'Сборка проекта'),
            (r'git\s+status\b', 'Проверка состояния Git'),
            (r'git\s+diff\b', 'Просмотр изменений Git'),
            (r'rg\b|grep\b|select-string\b', 'Поиск по тексту'),
            (r'get-content\b|cat\b', 'Чтение файла'),
        ):
            if re.match(pattern, command.strip(), re.I):
                field(c, 'Действие', action)
                break
    if kind in ('file_read', 'skill', 'rule'):
        start, end = args.get('StartLine'), args.get('EndLine')
        if start is not None or end is not None:
            field(c, 'Запрошено',
                  f'Строки {start if start is not None else "…"}–{end if end is not None else "…"}')
        field(c, 'Смещение', choice(args, 'offset', 'ByteOffset'))
        field(c, 'Лимит', args.get('limit'))
    if kind == 'file_edit':
        patch_fields(c, args, patch)
        body = args.get('content', args.get('Content'))
        if isinstance(body, str):
            preview(c, 'writePreview', body)
            field(c, 'Для записи', f'{len(body.splitlines())} строк · {len(body)} симв.')


def structured(c, value):
    data = unpack(value)
    obj = as_dict(data)
    if obj.get('isError') is True or obj.get('is_error') is True:
        c['ok'] = False
    if isinstance(obj.get('error'), (dict, str)) and obj['error']:
        field(c, 'Ошибка ответа', as_dict(obj['error']).get('message') or obj['error'])
        c['ok'] = False
    if c['kind'] == 'agent':
        field(c, 'Идентификатор', choice(obj, 'agent_id', 'agentId', 'id'))
        field(c, 'Состояние', obj.get('status'))
        field(c, 'Ответ', choice(obj, 'summary', 'message', 'result'))
    if c['kind'] not in ('mcp', 'search'):
        return
    nested = as_dict(obj.get('structuredContent')) or as_dict(obj.get('result'))
    if nested:
        obj = nested
    entries = data if isinstance(data, list) else choice(
        obj, 'results', 'items', 'matches', 'sources', 'documents', 'hits')
    blocks = obj.get('content')
    if entries is None and isinstance(blocks, list):
        field(c, 'Блоки ответа', len(blocks))
        if len(blocks) == 1:
            inner = unpack(as_dict(blocks[0]).get('text'))
            entries = inner if isinstance(inner, list) else choice(
                as_dict(inner), 'results', 'items', 'matches')
    if isinstance(entries, list):
        field(c, 'В ответе', f'Элементов в списке: {len(entries)}')
        titles = [choice(as_dict(row), 'title', 'name', 'url', 'path') for row in entries[:5]]
        field(c, 'Первые записи', '\n'.join(t for t in titles if isinstance(t, str)), 450)
    elif type(obj.get('total')) is int:
        field(c, 'Всего по данным сервиса', obj['total'])


def response(c, body, ts='', code=None, duration=None):
    if type(code) is int:
        field(c, 'Код выхода', code)
        if code:
            c['ok'] = False
    if type(duration) in (float, int) and duration >= 0:
        field(c, 'Длительность', f'{duration:.3f} с')
    elif ts and c.get('time'):
        try:
            delta = (datetime.fromisoformat(ts) - datetime.fromisoformat(c['time'])).total_seconds()
            if delta > 0:
                field(c, 'До ответа', f'{delta:.3f} с')
        except (ValueError, TypeError, OverflowError):
            pass
    if not body.strip():
        return
    if c['kind'] == 'file_edit':
        totals = re.search(r'\(\+(\d+)/-(\d+) lines?\)', body)
        if totals:
            c['reportedChanges'] = [totals[1], totals[2]]
            field(c, 'В ответе', f'+{totals[1]}  −{totals[2]}')
        if re.search(r'(?m)^Created file\.\s*$', body):
            c['createdFile'] = True
    if c['kind'] == 'cmd' and c.get('facts', {}).get('Действие') == 'Просмотр изменений Git':
        start = re.search(r'(?m)^diff --git ', body)
        if start:
            preview(c, 'gitDiff', body[start.start():])
    if c['kind'] in ('mcp', 'agent', 'search') and len(body) < 2_000_000:
        structured(c, body)
    if c['kind'] in ('file_read', 'skill', 'rule'):
        field(c, 'Вывод в логе', f'{len(body):,} симв.'.replace(',', ' '))
    if c['kind'] == 'cmd' and c.get('facts', {}).get('Действие') == 'Запуск тестов':
        # Quote the runner's summary; logs may contain more than one test suite.
        summaries = [line.strip() for line in body.splitlines() if re.match(
            r'^\s*(?:(?:Passed!|Failed!|Пройдено!|Ошибка!)\s*[-–]|Failed:\s*\d+|Tests:\s+\d+|=+\s*\d+\s+(?:passed|failed)|Ran \d+ tests? in )', line, re.I)]
        field(c, 'Отчёт тестов', '\n'.join(summaries[:3]))
    if c['kind'] in ('mcp', 'agent', 'search', 'hook') and not body.lstrip().startswith(('{', '[')):
        field(c, 'Фрагмент ответа', body.strip(), 260)
