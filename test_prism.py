"""Regression & security self-check for Pure."""
import json
import re
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import icon_resolver
import harness
import core
import session_event
from unittest.mock import patch


def check_active_window():
    sid = '11111111-1111-4111-8111-111111111111'
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td) / core.datetime.date.today().strftime('%Y/%m/%d')
        folder.mkdir(parents=True)
        log = folder / f'codex-desktop-{sid}-100-t0-test.log'
        prefix = 'test IAB_LIFECYCLE received browser sidebar owner sync ownerRoutePath='
        log.write_text(prefix + '/local/' + sid + ' windowId=1')
        (folder / f'codex-desktop-{sid}-200-t0-test.log').write_text('renderer')
        assert core.codex_sidebar_route(Path(td)) == sid
        with log.open('a') as f:
            f.write(chr(10) + prefix + '/local/client-new-thread:pending windowId=1')
        assert core.codex_sidebar_route(Path(td)) == ''
    item = {'id': sid, 'title': 'A long conversation title'}
    with patch.object(core, 'window_title', return_value='A long conversation...'):
        assert core.focused_session('Antigravity', [item]) == sid
        assert core.focused_session('Antigravity', [item, item]) is None


def check_session_follow():
    with tempfile.TemporaryDirectory() as td, patch.object(core, 'APPDATA', Path(td)), patch.object(core, 'sessions', {}):
        folder = Path(td)
        first, second, old = [f'{n:08d}-1111-4111-8111-111111111111' for n in range(3)]
        for key, ts in [(old, 1), (first, 30), (second, 60)]:
            core.sessions[key] = dict(app='Codex', id=key, time=ts, path=key)
        q = dict(app='Codex', id=first, follow=True)
        assert core.select_session(q) == (core.sessions[second], 'recent')
        core.sessions[first]['time'] = 59
        assert core.select_session(q) == (core.sessions[first], 'ambiguous')
        assert core.select_session(dict(q, id=old))[0]['id'] == second
        for provider, app in session_event.PROVIDERS.items():
            session_event.publish(folder, provider, dict(session_id=second, conversationId=second, prompt='secret'))
            assert session_event.latest(folder, app) == second
            assert set(json.loads((folder / (app+'.event')).read_text())) == {'id', 'time'}
        assert core.select_session(q) == (core.sessions[second], 'event')
        assert core.select_session(dict(q, follow=False)) == (core.sessions[first], 'pinned')
        assert core.select_session(dict(q, app='Claude Code', follow=False))[0] is None
        session_event.publish(folder, 'codex', dict(session_id='../invalid'))
        assert session_event.latest(folder, 'Codex') == second
        for val in ['{', 'null', '{"id":"bad","time":0}', json.dumps(dict(id=second, time=1))]:
            (folder/'Codex.event').write_text(val)
            assert session_event.latest(folder, 'Codex') == ''
        del core.sessions[first]
        assert core.select_session(dict(q, follow=False))[0] is None


def check_icons_integrity():
    html = (ROOT / 'ui' / 'app.js').read_text(encoding='utf-8')
    avail = {p.stem for p in (ROOT / 'icons').glob('*.svg')}
    referenced = set(re.findall(r"ic\('([a-z0-9-]+)'", html))
    referenced.update(re.findall(r":'([a-z0-9-]+)'", html[html.find('KIND_ICON'):html.find('const ic=')]))
    referenced.update(re.findall(r":'([a-z0-9-]+)'",
                      html[html.find('setupChromeIcons'):html.find('for(const [id')]))
    missing = referenced - avail
    assert not missing, f'Missing SVG icon files: {sorted(missing)}'


def check_dynamic_local_icon_and_security():
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        secret = base / 'secret.png'
        secret.write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 120)
        d = base / 'custom-plugin'
        (d / 'images').mkdir(parents=True)
        (d / 'images' / 'custom-logo.svg').write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>', encoding='utf-8')
        assert icon_resolver.find_local_icon(d).startswith('data:image/svg+xml;base64,')
        # Path traversal and absolute path overrides must be rejected
        d2 = base / 'evil-plugin'
        d2.mkdir()
        assert icon_resolver.find_local_icon(d2, {'logo': str(secret)}) == ''
        assert icon_resolver.find_local_icon(d2, {'logo': 'sub/../../secret.png'}) == ''
        # Unsafe SVG rejected
        d3 = base / 'xss-plugin'
        d3.mkdir()
        (d3 / 'logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', encoding='utf-8')
        assert icon_resolver.find_local_icon(d3) == ''
    # SSRF/IPv6/intranet guards
    assert icon_resolver.public_domain('http://[::1]:8080/mcp') == ''
    assert icon_resolver.public_domain('http://[fe80::1]/') == ''
    assert icon_resolver.public_domain('http://jenkins:8080') == ''
    assert icon_resolver.public_domain('https://mcp.notion.com/mcp') == 'mcp.notion.com'


def check_secret_redaction():
    s = harness.clean(
        '{"api_key": "live_secret_999", "GITHUB_TOKEN": "abc123456"} postgres://adm:pass123@db/app max_tokens=4096')
    assert 'live_secret_999' not in s and 'abc123456' not in s and 'pass123' not in s, s
    assert 'max_tokens=4096' in s, s


def check_readonly_no_escalation():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / 'config.json'
        p.write_text('{}', encoding='utf-8')
        k1 = harness.reg(p, False)
        k2 = harness.reg(p, True)
        assert k1 == k2 and harness.FILES[k1][1] is False


def check_js_syntax():
    html = (ROOT / 'ui' / 'app.js').read_text(encoding='utf-8')
    subprocess.run(['node', '--check', str(ROOT / 'ui' / 'app.js')], check=True)
    template = (ROOT / 'ui' / 'index.html').read_text(encoding='utf8')
    assert all('{{' + tag + '}}' in template for tag in ('style', 'script'))


def check_rpc():
    proc = subprocess.Popen([sys.executable, '-I', '-u', '-X', 'utf8', 'core.py'], cwd=ROOT,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')

    def rpc_raw(line):
        proc.stdin.write(line + '\n')
        proc.stdin.flush()
        return json.loads(proc.stdout.readline())

    def rpc(seq, op, **kw):
        msg = rpc_raw(json.dumps({'seq': seq, 'op': op, **kw}))
        assert msg['seq'] == seq and 'error' not in msg, msg
        return msg['result']
    try:
        # Adversarial non-dict JSON must NOT crash the daemon
        for bad in ('123', 'null', '[1,2]', '"str"', '{broken'):
            resp = rpc_raw(bad)
            assert 'error' in resp, resp
        # UTF-8 BOM prefixed JSON (e.g. PowerShell 5.1 with UTF8 $OutputEncoding) must succeed
        bom_resp = rpc_raw('\ufeff' + json.dumps({'seq': 99, 'op': 'inspect', 'app': 'Codex', 'empty': True}))
        assert bom_resp.get('seq') == 99 and bom_resp.get('result', {}).get('app') == 'Codex', bom_resp
        lst = rpc(1, 'list')
        assert isinstance(lst['sessions'], list) and len(lst['icons']) >= 40
        for i, app in enumerate(('Codex', 'Antigravity', 'Claude Code'), 2):
            rep = rpc(i, 'inspect', app=app)
            assert rep['app'] == app and set(rep['inv']) == {'rules', 'skills', 'plugins', 'mcp', 'hooks', 'tools'}
            assert 'messages' in rep and 'instructions' in rep and 'advice' not in rep
            rule = next((r for r in rep['inv']['rules'] if r.get('key')), None)
            if rule:
                fd = rpc(10 + i, 'read', key=rule['key'])
                assert fd['version'] and isinstance(fd['text'], str)
                if rule.get('state') == 'empty':
                    assert not fd['text'].strip()
                else:
                    assert fd['text']
        polled = rpc(30, 'poll', app='Antigravity', overview=True)
        assert 'snapshot' in polled and polled['snapshot']['app'] == 'Antigravity' and polled['snapshot'].get(
            'hash')
        polled2 = rpc(31, 'poll', app='Antigravity', overview=True, hash=polled['snapshot']['hash'])
        assert polled2.get('unchanged') is True and 'snapshot' not in polled2
    finally:
        proc.stdin.close()
        proc.wait(timeout=5)


def check_parser_adversarial():
    # 1. Antigravity update_steps sentinel alignment + empty CommandLine + non-dict lines
    with tempfile.NamedTemporaryFile('w', suffix='.jsonl', encoding='utf-8', delete=False) as f:
        rows = [
            None, 123, [],
            {'type': 'USER_INPUT', 'created_at': '2026-01-01T10:00:00Z',
                'content': '<USER_REQUEST>\nТест\n</USER_REQUEST>'},
            {'type': 'PLANNER_RESPONSE', 'created_at': '2026-01-01T10:00:01Z', 'model': 'gemini-pro', 'input_tokens': 10000, 'cache_read_tokens': 2000, 'tool_calls': [
                {'name': 'update_steps', 'args': {'steps': '[]'}},
                {'name': 'run_command', 'args': {'CommandLine': '""'}}
            ]},
            {'type': 'GENERIC', 'created_at': '2026-01-01T10:00:02Z', 'exit_code': 0, 'content': 'OK'},
            {'type': 'GENERIC', 'created_at': '2026-01-01T10:00:03Z',
                'exit_code': 1, 'content': 'real error output'},
            {'type': 'PLANNER_RESPONSE', 'created_at': '2026-01-01T10:00:04Z', 'model': 'gemini-pro',
                'input_tokens': 500, 'cache_read_tokens': 12100, 'tool_calls': []}
        ]
        for r in rows:
            f.write(json.dumps(r) + '\n')
        p = Path(f.name)
    try:
        s = harness.agy_session(str(p))
        assert len(s['messages']) == 1 and len(s['messages'][0]['calls']) == 2
        assert s['messages'][0]['calls'][0]['kind'] == 'plan'
        c = s['messages'][0]['calls'][1]
        assert c['ok'] is False and 'real error output' in c['detail'] and 0 < c['tokens'] < 600, c
    finally:
        p.unlink(missing_ok=True)
    # 2. Claude Code empty Bash + tool_result + isMeta + base64 image stripping
    with tempfile.NamedTemporaryFile('w', suffix='.jsonl', encoding='utf-8', delete=False) as f:
        rows = [
            {'type': 'user', 'isMeta': True, 'message': {'content': '<system-reminder>hi</system-reminder>'}},
            {'type': 'user', 'message': {'content': 'Привет'}},
            {'type': 'assistant', 'message': {'model': 'claude-opus', 'usage': {'input_tokens': 5000},
                                              'content': [{'type': 'tool_use', 'id': 't1', 'name': 'Bash', 'input': {'command': ''}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': 't1', 'content': [{'type': 'image', 'source': {'data': 'A' * 50000}}]}]}}
        ]
        for r in rows:
            f.write(json.dumps(r) + '\n')
        p = Path(f.name)
    try:
        s = harness.claude_session(str(p))
        assert len(s['messages']) == 2 and len(s['messages'][1]['calls']) == 1
        assert s['messages'][0]['calls'][0]['event']
        assert s['messages'][1]['calls'][0]['tokens'] < 200
    finally:
        p.unlink(missing_ok=True)
    # 3. Codex McpToolCall dedup
    with tempfile.NamedTemporaryFile('w', suffix='.jsonl', encoding='utf-8', delete=False) as f:
        rows = [
            {'type': 'response_item', 'payload': {'type': 'message', 'role': 'user',
                                                  'content': [{'type': 'input_text', 'text': 'Найди доки'}]}},
            {'type': 'response_item', 'payload': {'type': 'function_call',
                                                  'name': 'mcp__context7__query', 'call_id': 'c1', 'arguments': '{"q":"x"}'}},
            {'type': 'response_item', 'payload': {
                'type': 'function_call_output', 'call_id': 'c1', 'output': 'result text'}},
            {'type': 'event_msg', 'payload': {'type': 'item_completed', 'item': {'type': 'McpToolCall',
                                                                                 'id': 'c1', 'server': 'context7', 'tool': 'query', 'status': 'completed'}}}
        ]
        for r in rows:
            f.write(json.dumps(r) + '\n')
        p = Path(f.name)
    try:
        s = harness.codex_session(str(p))
        assert len(s['messages']) == 1 and len(s['messages'][0]
                                               ['calls']) == 1 and s['usedMcp']['context7'] == 1
    finally:
        p.unlink(missing_ok=True)


def check_toml_toggle():
    orig_c = core.C
    with tempfile.TemporaryDirectory() as td:
        tp = Path(td)
        (tp / 'config.toml').write_text(
            '[other]\n# [mcp_servers.context7]\nnote = "[mcp_servers.context7]"\n\n'
            "[plugins.'ponytail@ponytail']\nenabled = true\n\n"
            '[mcp_servers.context7]\ndesc = """\nenabled = true\n"""\ncommand = "cmd"\nargs = ["/c", "npx"]\n',
            encoding='utf-8')
        core.C = harness.C = tp
        try:
            # Also verify Windows 8.3 short paths (e.g. C:\Users\RUNNER~1\... on GitHub Actions) pass safely
            if sys.platform == 'win32':
                import ctypes
                buf = ctypes.create_unicode_buffer(512)
                if ctypes.windll.kernel32.GetShortPathNameW(str(tp), buf, 512):
                    core.C = harness.C = Path(buf.value)
            core.toggle_codex({'kind': 'plugin', 'target': 'ponytail@ponytail', 'enabled': False})
            core.toggle_codex({'kind': 'mcp', 'target': 'context7', 'enabled': False})
            parsed = harness.tload(tp / 'config.toml')
            assert parsed['other'].get('enabled') is None
            assert parsed['plugins']['ponytail@ponytail']['enabled'] is False
            assert parsed['mcp_servers']['context7']['enabled'] is False
            assert 'enabled = true' in parsed['mcp_servers']['context7']['desc']
            core.toggle_codex({'kind': 'mcp', 'target': 'context7', 'enabled': True})
            assert harness.tload(tp / 'config.toml')['mcp_servers']['context7']['enabled'] is True
        finally:
            core.C = harness.C = orig_c


def check_evidence_and_incremental():
    def message(role, body):
        return dict(type='response_item', payload=dict(type='message', role=role, content=body))

    def call(cid, cmd):
        return dict(type='response_item', payload=dict(type='function_call', name='exec_command',
                    call_id=cid, arguments=json.dumps({'cmd': cmd})))

    def output(cid, body):
        return dict(type='response_item', payload=dict(type='function_call_output', call_id=cid, output=body))
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'chat.jsonl'

        def append(*rows):
            with path.open('a', encoding='utf8') as f:
                for r in rows:
                    f.write(json.dumps(r) + '\n')
        append(message('developer', '<skills_instructions>\n- foo: doc (file: C:/foo/SKILL.md)'),
               message('user', 'First'), call('a', 'Test-Path C:/foo/SKILL.md'),
               call('b', 'Get-Content C:/foo/SKILL.md,C:/bar/SKILL.md'))
        s = harness.parsed('Codex', path)
        assert s['usedSkills'] == {'foo': 1, 'bar': 1}
        assert s['messages'][0]['calls'][0]['kind'] == 'cmd'
        assert s['skills'] == [('foo', 'C:/foo/SKILL.md')]
        append(message('user', 'Second'), output('b', 'Script completed\nOutput:\n\n' + json.dumps(dict(exit_code=0, output='---\nname: foo\n---\nActual instructions'))),
               message('user', '<skill>\n<name>bar</name>\nInstructions\n</skill>'),
               call('c', 'Get-Content C:/bar/SKILL.md'), output('c', 'Exit code: 1\nFile missing'))
        updated = harness.parsed('Codex', path)
        assert updated is s
        assert s['messages'][0]['calls'][1]['returnedSkills'] == ['foo']
        assert s['messages'][1]['calls'][0]['event']
        assert not s['messages'][1]['calls'][1]['ok']
        assert s['messages'] == harness.codex_session(path)['messages']
        inv = dict(skills=[harness.item('skill', n, f'C:/{n}/SKILL.md')
                   for n in ('foo', 'bar')], plugins=[], mcp=[], rules=[], hooks=[])
        harness.annotate(inv, s, [])
        foo, bar = inv['skills']
        assert foo['returned'] and foo['jump'] == '0:1' and not foo.get('inPrompt')
        assert bar['inPrompt'] and not bar.get('returned')
        assert foo['inContext'] and foo['here'] == 1
        assert bar['inContext'] and bar['here'] == 2 and bar['failed'] == 1
        append(dict(type='compacted', payload=dict(message='summary')))
        s = harness.parsed('Codex', path)
        assert s['used'] is None and s['compactions'] == 1
        assert all(b['historical'] for b in harness.session_instructions('Codex', s, inv))
        path.write_text('{"type":"response_item",', encoding='utf8')
        assert not harness.parsed('Codex', path)['messages']
        with path.open('a', encoding='utf8') as f:
            f.write('"payload":{"type":"message","role":"user","content":"New"}}\n')
        assert harness.parsed('Codex', path)['messages'][0]['text'] == 'New'


def check_other_appends():
    cases = {
        'Antigravity': [dict(type='USER_INPUT', content='task'),
                        dict(type='PLANNER_RESPONSE', input_tokens=5, tool_calls=[
                             dict(name='read_file', args={'Path': 'C:/foo/SKILL.md'})]),
                        dict(type='GENERIC', content='---\nname: foo\n---\nbody'), dict(type='PLANNER_RESPONSE', input_tokens=17)],
        'Claude Code': [dict(type='user', message={'content': 'task'}),
                        dict(type='assistant', message={'content': [
                             dict(type='tool_use', id='7', name='Read', input={'file_path': 'C:/foo/SKILL.md'})]}),
                        dict(type='user', message={'content': [dict(type='tool_result', tool_use_id='7', content='---\nname: foo\n---\nbody')]})]}
    with tempfile.TemporaryDirectory() as d:
        for app, rows in cases.items():
            p = Path(d) / (app + '.jsonl')
            for row in rows:
                with p.open('a', encoding='utf8') as f:
                    f.write(json.dumps(row) + '\n')
                actual = harness.parsed(app, p)
                assert actual['messages'] == harness.PARSE[app](p)['messages']
            assert actual['messages'][0]['calls'][0]['returnedSkills'] == ['foo']


def check_rules_and_redaction():
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        root = base / 'project'
        src = root / 'src'
        src.mkdir(parents=True)
        (root / '.git').mkdir()
        for folder in (base, root, src):
            (folder / 'AGENTS.md').write_text(folder.name, encoding='utf8')
        (root / 'AGENTS.override.md').write_text('override', encoding='utf8')
        rules = []
        harness.project(str(src), ['AGENTS.override.md', 'AGENTS.md'], [], rules, [])
        assert [x['text'] for x in rules] == ['override', 'src']
        s = harness.blank()
        s['blocks']['AGENTS.md'] = dict(kind='rules', text='unmatched')
        assert not harness.session_instructions('Codex', s, dict(rules=rules))[0]['fileKey']
        # CRLF in logged block must still match LF text read from disk
        rules[0]['text'] = 'line1\nline2'
        s['blocks']['AGENTS.md'] = dict(kind='rules', text='# AGENTS.md\r\nline1\r\nline2\r\n')
        matched = harness.session_instructions('Codex', s, dict(rules=rules))[0]
        assert matched['fileKey'] == rules[0]['key'] and matched['origin'] == 'project'
    assert harness.clean('a' * 30000 + ' API_KEY=mytestvalue').endswith('API_KEY=••••')
    assert 'mytestvalue' not in harness.clean('https://user:mytestvalue@example.com/')


def check_call_evidence():
    from parsers import evidence
    from parsers.common import command_reads
    assert command_reads('Get-Content -Raw "src/Hello World.cs",test.py') == ['src/Hello World.cs', 'test.py']
    assert command_reads('Test-Path SKILL.md; cat $file.py; echo foo.txt') == []

    def request(name, key, args):
        return dict(type='response_item', payload=dict(type='function_call', name=name,
                    call_id=key, arguments=json.dumps(args)))

    def output(key, value):
        return dict(type='response_item', payload=dict(type='function_call_output', call_id=key, output=value))

    rows = [request('exec_command', 'a', {'cmd': 'dotnet test'}),
            request('mcp__context7__query-docs', 'b', {'libraryId': 'catalog', 'query': 'cancel'}),
            output('b', '{"results":[{"title":"Example"},{"title":"Other"}]}'),
            output('a', '{"exit_code":1,"wall_time_seconds":2.4,"output":"Failed: 1, Passed: 3"}'),
            request('exec_command', 'c', {'cmd': 'echo test'}),
            output('c', 'Script completed\nOutput:\nExit code: 9'),
            dict(type='event_msg', payload=dict(type='hook_completed', name='guard', status='failed',
                 event='PreToolUse', duration_ms=70)),
            dict(type='response_item', payload=dict(type='custom_tool_call', name='apply_patch',
                 call_id='edit', input='*** Begin Patch\n*** Update File: demo.cs\n@@\n-old\n+new\n+more\n*** End Patch'))]
    cmd, mcp, echo, hook, patch = harness.codex_session(None, rows=rows)['messages'][0]['calls']
    assert not cmd['ok'] and cmd['facts']['Код выхода'] == '1'
    assert cmd['facts']['Отчёт тестов'] == 'Failed: 1, Passed: 3'
    assert cmd['facts']['Длительность'] == '2.400 с'
    assert mcp['facts']['Библиотека'] == 'catalog' and mcp['facts']['Запрос'] == 'cancel'
    assert mcp['facts']['В ответе'].endswith('2') and 'Other' in mcp['facts']['Первые записи']
    assert echo['ok'] and 'Код выхода' not in echo['facts']
    assert not hook['ok'] and hook['event'] and hook['facts']['Событие'] == 'PreToolUse'
    assert patch['facts']['В запросе'] == '+2  −1 строк' and 'received' not in patch
    assert '+new' in patch['diff'] and patch['facts']['Файлы патча'] == 'demo.cs'
    evidence.structured(mcp, {'isError': True})
    assert not mcp['ok']
    tool = {'kind': 'mcp', 'name': 'custom · lookup', 'ok': True}
    evidence.request(tool, {'arguments': {'api_key': 'fake-private-value', 'query': 'docs'}})
    evidence.response(tool, 'no structured results')
    assert 'fake-private-value' not in str(tool) and 'В ответе' not in tool['facts']

    rows = [dict(type='PLANNER_RESPONSE', tool_calls=[
        dict(name='read_file', args={'Path': 'sample.py', 'StartLine': 5, 'EndLine': 20}),
        dict(name='edit_file', args={'Path': 'sample.py', 'Target': 'a', 'Replacement': 'b'}),
        dict(name='invoke_subagent', args={'Role': 'Reviewer', 'Prompt': 'Check patch'})]),
        dict(type='GENERIC', content='line'), dict(type='GENERIC', content='error', status='ERROR')]
    read, edit, agent = harness.agy_session(None, rows=rows)['messages'][0]['calls']
    assert read['facts']['Запрошено'] == 'Строки 5–20' and read['ordered']
    assert not edit['ok'] and edit['diff'] == '-a\n+b'
    assert agent['facts']['Задача'] == 'Check patch' and 'received' not in agent

    rows = [dict(type='assistant', message={'content': [dict(type='tool_use', id='1', name='WebSearch',
                                                             input={'query': 'docs'})]}), dict(type='user', message={'content': [dict(type='tool_result',
                                                                                                                                      tool_use_id='1', content='{"sources":[{"url":"https://example.org"}]}')]})]
    search = harness.claude_session(None, rows=rows)['messages'][0]['calls'][0]
    assert search['facts']['Первые записи'] == 'https://example.org'


def check_original_icons():
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        for i in ('primary', 'secondary'):
            (folder / (i + '.svg')
             ).write_text(f'<svg xmlns="http://www.w3.org/2000/svg"><title>{i}</title></svg>', encoding='utf8')
        first = icon_resolver.find_local_icon(folder, {'icon': 'primary.svg'})
        second = icon_resolver.find_local_icon(folder, {'icons': [{'src': 'secondary.svg'}]})
        assert first and second and first != second
        server = harness.mcp_item('demo', {'icon': 'secondary.svg'}, 'demo', True, logo=first, folder=folder)
        assert server['logo'] == second and not server['inheritedLogo']
        assert not icon_resolver.find_local_icon(folder, {'icon': '../unsafe.svg'}, declared_only=True)


def check_origins_and_subagent_filter():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        # Codex subagent must be flagged as subagent
        sub_codex = d / 'codex_sub.jsonl'
        sub_codex.write_text(json.dumps({
            'type': 'session_meta',
            'payload': {'source': {'subagent': {'thread_spawn': {'depth': 1}}}}
        }) + '\n', encoding='utf8')
        assert core.probe_session('Codex', sub_codex) == ('', True)

        # Codex real chat with user prompt past line 40
        real_codex = d / 'codex_real.jsonl'
        lines = [json.dumps({'type': 'response_item', 'payload': {'role': 'developer', 'content': 'sys'}})] * 42
        lines.append(json.dumps({'type': 'event_msg', 'payload': {'type': 'user_message', 'message': 'Реальная задача'}}))
        real_codex.write_text('\n'.join(lines) + '\n', encoding='utf8')
        assert core.probe_session('Codex', real_codex) == ('Реальная задача', False)

        # Antigravity subagent (SYSTEM_MESSAGE only, no USER_INPUT)
        sub_agy = d / 'agy_sub.jsonl'
        sub_agy.write_text(json.dumps({'type': 'SYSTEM_MESSAGE', 'content': 'subagent brief'}) + '\n' +
                           json.dumps({'type': 'PLANNER_RESPONSE', 'tool_calls': []}) + '\n', encoding='utf8')
        assert core.probe_session('Antigravity', sub_agy) == ('', True)

        # Origin badges: only on rule/skill/mcp/hook, never on search/plan/cmd
        proj = d / 'myproj'
        (proj / '.agents' / 'skills' / 'proj-sk').mkdir(parents=True)
        sk_p = proj / '.agents' / 'skills' / 'proj-sk' / 'SKILL.md'
        sk_p.write_text('---\nname: proj-sk\ndescription: Project skill\n---\nbody', encoding='utf8')
        rows = [
            {'type': 'USER_INPUT', 'content': 'Тест'},
            {'type': 'PLANNER_RESPONSE', 'model': 'gemini-pro', 'input_tokens': 20000, 'tool_calls': [
                {'name': 'read_file', 'args': {'Path': str(sk_p)}},
                {'name': 'search_web', 'args': {'query': 'docs'}},
                {'name': 'update_steps', 'args': {'steps': '[]'}},
            ]},
        ]
        s = harness.agy_session(None, rows=rows)
        inv = dict(
            rules=[], plugins=[], mcp=[], hooks=[],
            skills=[harness.skill_file(sk_p, 'Проект · myproj', origin='project')]
        )
        assert inv['skills'][0]['descEn'] == 'Project skill'
        msgs = harness.annotate(inv, s, [], str(proj))
        sk_call, search_call, plan_call = msgs[0]['calls']
        assert sk_call.get('origin') == 'project' and sk_call.get('originLabel') == 'Из проекта'
        assert sk_call.get('descriptionEn') == 'Project skill'
        assert not search_call.get('origin') and not plan_call.get('origin')
        inst = harness.session_instructions('Antigravity', s, inv)
        assert any(x['kind'] == 'catalog' for x in inst) and any(x['kind'] == 'system' for x in inst)

        # Granular project root vs subfolder scopes (rules, skills, MCP)
        repo = d / 'myrepo'
        (repo / '.git').mkdir(parents=True)
        (repo / 'AGENTS.md').write_text('root rule', encoding='utf8')
        sub = repo / 'src' / 'api'
        (sub / '.agents' / 'skills' / 'api-sk').mkdir(parents=True)
        (sub / 'AGENTS.md').write_text('sub rule', encoding='utf8')
        (sub / '.agents' / 'skills' / 'api-sk' / 'SKILL.md').write_text(
            '---\nname: api-sk\ndescription: Subfolder skill\n---\nbody', encoding='utf8')
        (sub / '.agents' / 'mcp_config.json').write_text(
            json.dumps({'mcpServers': {'subsrv': {'command': 'python', 'args': ['srv.py']}}}), encoding='utf8')
        r_list, s_list, m_list = [], [], []
        harness.project(str(sub), ['AGENTS.md'], ['.agents'], r_list, s_list, mcp=m_list)
        by_sub = {x.get('projectSubpath', ''): x for x in r_list}
        assert '' in by_sub and by_sub['']['originLabel'] == 'Из проекта'
        assert 'src/api' in by_sub and by_sub['src/api']['originLabel'] == 'Проект · src/api'
        assert s_list[0]['projectSubpath'] == 'src/api' and s_list[0]['originLabel'] == 'Проект · src/api'
        assert m_list[0]['name'] == 'subsrv' and m_list[0]['projectSubpath'] == 'src/api'
        # Reading a subfolder rule while cwd is repo root still tags the subfolder
        pinfo = harness.project_scope_info(sub / 'AGENTS.md', str(repo))
        assert pinfo and pinfo['subpath'] == 'src/api' and pinfo['originLabel'] == 'Проект · src/api'
        # Dynamic multi-origin tags on catalog, schema, and system prompt for any machine
        mixed_inv = dict(
            rules=r_list, plugins=[], hooks=[],
            skills=[
                harness.item('skill', 'built', origin='builtin', tokens=20),
                harness.item('skill', 'glob', origin='global', tokens=20),
                s_list[0],
            ],
            mcp=[
                harness.item('mcp', 'g_srv', origin='global', tokens=30),
                m_list[0],
            ],
        )
        inst2 = harness.session_instructions('Antigravity', s, mixed_inv)
        cat_item = next(x for x in inst2 if x['kind'] == 'catalog')
        sch_item = next(x for x in inst2 if x['kind'] == 'schema')
        sys_item = next(x for x in inst2 if x['kind'] == 'system')
        assert [o['originLabel'] for o in cat_item['origins']] == ['Встроенный', 'Глобальный', 'Проект · src/api']
        assert [o['originLabel'] for o in sch_item['origins']] == ['Глобальный', 'Проект · src/api']
        assert sys_item['origin'] == 'builtin' and sys_item['originLabel'] == 'Встроенный'


def check_source_resolution():
    from unittest.mock import patch
    from parsers.common import add_call
    with tempfile.TemporaryDirectory() as td:
        home = Path(td)
        config, repo = home/'.codex', home/'repo'
        (repo/'.git').mkdir(parents=True)
        (repo/'.codex').mkdir()
        plugin = config/'plugins'/'cache'/'openai-bundled'/'desktop'/'1'
        (plugin/'.codex-plugin').mkdir(parents=True)
        (plugin/'.codex-plugin'/'plugin.json').write_text('{"mcpServers":"./.mcp.json"}')
        (plugin/'.mcp.json').write_text('{"mcpServers":{"inner":{"command":"local"}}}')
        (config/'config.toml').write_text(
            '[plugins."desktop@openai-bundled"]\nenabled=true\n'
            '[plugins."addon@not-bundled"]\nenabled=true\n'
            '[mcp_servers.outside]\ncommand="cua_node_copy"\n[mcp_servers.shared]\ncommand="global"\n')
        (repo/'.codex'/'config.toml').write_text(
            '[plugins."addon@not-bundled"]\nenabled=false\n'
            '[plugins."tools@openai-bundled"]\nenabled=true\n'
            '[mcp_servers.shared]\ncommand="project"\n'
            '[mcp_servers.packaged]\ncommand="C:/WindowsApps/OpenAI.Codex_1/app/resources/node.exe"\n')
        (config/'AGENTS.md').write_text('global text')
        (repo/'AGENTS.md').write_text('project text')
        instructions = '# AGENTS.md instructions\nglobal text\n# AGENTS.md instructions for '+str(repo)+'\nproject text'
        rows = [dict(type='response_item', payload=dict(type='message', role='user', content=instructions)),
                dict(type='response_item', payload=dict(type='message', role='developer', content=[
                    dict(type='input_text', text='## Memory\nMEMORY_SUMMARY BEGINS\nhel'),
                    dict(type='input_text', text='lo\nMEMORY_SUMMARY ENDS')]))]
        s = harness.codex_session(None, rows=rows)
        assert len(s['blocks']) == 3 and 'hello' in s['blocks']['Память Codex (memories)']['text']
        for server in ('inner', 'outside', 'unknown', 'shared'):
            ns = 'mcp__'+server
            s['namespaces'][ns] = ('Info', 'Body')
            s['blocks']['Инструменты: '+ns] = dict(kind='tools', text='Body')
            add_call(s, 'mcp', server+' · test')
        with patch.object(harness, 'H', home), patch.object(harness, 'C', config), \
             patch.object(harness, 'resolve_remote_icon', return_value=''):
            inv = harness.codex_inventory(str(repo), s)
            items = harness.session_instructions('Codex', s, inv, str(repo))
            calls = harness.annotate(inv, s, [], str(repo))[0]['calls']
        assert inv['plugins'][0]['servers'] == ['inner']
        shared = [x for x in inv['mcp'] if x['name'] == 'shared' and not x.get('logOnly')]
        assert [x['origin'] for x in shared] == ['global', 'project']
        assert all(not x.get('jump') and not x['here'] for x in shared)
        unmatched = next(x for x in inv['mcp'] if x['name'] == 'shared' and x.get('logOnly'))
        assert unmatched['here'] == 1 and unmatched['inContext'] and not unmatched.get('config')
        assert [x['origin'] for x in items if x['kind'] == 'rule'] == ['global', 'project']
        assert all(x['evidence'] == 'log' for x in items)
        schemas = [x for x in items if x['kind'] == 'schema']
        assert [x['origin'] for x in schemas] == ['builtin', 'global', 'unknown', 'unknown']
        assert schemas[0]['plugin'] == 'desktop' and not schemas[0]['fileKey']
        assert [x['origin'] for x in calls] == [x['origin'] for x in schemas]
        assert calls[0]['plugin'] == 'desktop'
        def axes(x):
            return x['provider'], x['appliesTo']
        assert [axes(x) for x in inv['plugins']] == [('builtin', 'global'), ('external', 'global'),
                                                     ('external', 'project'), ('builtin', 'project')]
        assert inv['plugins'][1]['state'] == 'on' and inv['plugins'][2]['state'] == 'off'
        assert inv['plugins'][1]['tomlKey'] and not inv['plugins'][2]['tomlKey']
        assert [axes(x) for x in shared] == [('external', 'global'), ('external', 'project')]
        assert axes(next(x for x in inv['mcp'] if x['name'] == 'packaged')) == ('builtin', 'project')
        assert [axes(x) for x in items if x['kind'] == 'rule'] == [('user', 'global'), ('user', 'project')]
        assert [axes(x) for x in schemas] == [('builtin', 'global'), ('external', 'global'),
                                              ('unknown', 'unknown'), ('external', 'unknown')]
        assert [axes(x) for x in calls] == [axes(x) for x in schemas]
        for kind in ('skill', 'hook', 'rule', 'plugin', 'mcp'):
            entry = harness.item(kind, 'tool', origin='project', plugin='addon', projectSubpath='src')
            assert axes(entry) == ('external', 'project')
        disk = harness.session_instructions('Codex', harness.blank(), inv, str(repo))
        assert disk and all(x['evidence'] == 'disk' for x in disk)
        assert axes(next(x for x in disk if x['kind'] == 'schema')) == ('mixed', 'mixed')


def check_inventory_views():
    from parsers.common import add_call, context_event
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        path = root/'AGENTS.md'
        path.write_text('review each change', encoding='utf8')
        previous = harness.blank()
        previous['usedSkills']['old'] = 6
        s = harness.blank()
        s['blocks']['AGENTS.md'] = dict(kind='rules', text='review each change')
        s['blocks']['Инструменты: functions'] = dict(kind='tools', text=json.dumps({
            'name': 'functions', 'tools': [{'name': 'wait'}, {'name': 'exec'}]}))
        inv = dict(
            rules=[harness.rule(path, 'Проект', origin='project')],
            skills=[harness.item('skill', 'old', origin='global', state='off'),
                    harness.item('skill', 'available', origin='builtin', listed=True, plugin='bundle'),
                    harness.item('skill', 'prompt', origin='global')],
            plugins=[harness.item('plugin', 'Bundle', id='bundle', origin='builtin')],
            mcp=[harness.item('mcp', 'db', origin='builtin', plugin='bundle')],
            hooks=[harness.item('hook', 'onSave', origin='project')])
        context_event(s, 'prompt', 'text', '', 'skill')
        add_call(s, 'mcp', 'db · find', ok=False)
        for kind in ('hook_started', 'hook_completed'):
            context_event(s, 'onSave', 'event', '', 'hook').update(tool=kind, hookId='h')
        add_call(s, 'tool', 'exec').update(tool='exec')
        add_call(s, 'mcp', 'removed · call')
        harness.session_instructions('Codex', s, inv, str(root))
        harness.annotate(inv, s, [previous], str(root))
        entries = [x for group in inv.values() for x in group]
        assert {x['name'] for x in entries if x['inContext']} == {
            'AGENTS.md', 'available', 'prompt', 'Bundle', 'wait', 'exec'}
        assert {x['name'] for x in entries if x['here']} == {'db', 'Bundle', 'onSave', 'exec', 'removed'}
        assert inv['skills'][0]['recent'] == 6 and not inv['skills'][0]['here']
        assert inv['hooks'][0]['here'] == 1 and inv['hooks'][0]['useJump'] == '0:2'
        assert inv['plugins'][0]['failed'] == 1 and inv['plugins'][0]['contextParts'] == ['available']
        assert inv['plugins'][0]['usedParts'] == ['db']
        assert inv['rules'][0]['instructionIndex'] == 0
        assert inv['mcp'][-1]['logOnly'] and inv['mcp'][-1]['appliesTo'] == 'unknown'
        disk = dict(rules=[harness.rule(path, 'Проект', origin='project')], plugins=[], skills=[], hooks=[], mcp=[])
        empty = harness.blank()
        harness.session_instructions('Antigravity', empty, disk, str(root))
        harness.annotate(disk, empty, [previous], str(root))
        assert not disk['rules'][0]['inContext'] and not disk['rules'][0]['here']
        with_call = harness.codex_session(None, rows=[
            dict(type='response_item', payload=dict(type='function_call', name='query', namespace='mcp__docs', arguments='{}'))])
        assert with_call['messages'][0]['calls'][0]['kind'] == 'mcp'


def check_source_labels():
    js = (ROOT / 'ui' / 'app.js').read_text(encoding='utf-8')
    snippet = js[js.index('const sources='):js.index('const lastHtml=')]
    script = """
        const assert=require('node:assert/strict')
        const isEn=()=>false,L=ru=>ru,esc=x=>x,ic=()=>''
    """ + snippet + """
        const both=['global','project'].map(appliesTo=>({kind:'mcp',name:'docs',provider:'external',appliesTo}))
        assert.equal(both.filter(x=>matchesAxes(x,'external','all')).length,2)
        assert.equal(both.filter(x=>matchesAxes(x,'builtin','all')).length,0)
        assert.deepEqual(both.filter(x=>matchesAxes(x,'external','project')),[both[1]])
        assert.deepEqual(both.filter(x=>matchesAxes(x,'all','global')),[both[0]])
        assert.match(originBadge(both[1]),/Внешний.*В проекте/)
        assert.equal(scopeOf({provider:'builtin'}),'unknown')
        assert.equal(sourceOf({appliesTo:'project'}),'unknown')
    """
    subprocess.run(['node'], input=script, text=True, encoding='utf-8', check=True)
    cfg = js[js.index('function isConfiguredItem('):js.index('function connectedData(')]
    subprocess.run(['node'], input=cfg + """
        const assert=require('node:assert/strict')
        assert.equal(isConfiguredItem({kind:'mcp', name:'context7', origin:'global'}), true)
        assert.equal(isConfiguredItem({kind:'mcp', name:'shared', logOnly:true}), false)
        assert.equal(isConfiguredItem({kind:'mcp', name:'artifact_session', scope:'В журнале модели', origin:'unknown'}), false)
        assert.equal(isConfiguredItem({kind:'tool', name:'exec', logOnly:true}), false)
    """, text=True, encoding='utf-8', check=True)


def check_cmd_brand_detection():
    app_js = (ROOT / 'ui' / 'app.js').read_text(encoding='utf-8')
    snippet = app_js[app_js.index('const BRAND_ALIASES='):app_js.index('function renderTile(')]
    avail = {p.stem: '<svg/>' for p in (ROOT / 'icons').glob('brand-*.svg')}
    script = (
        f'const ICONS = {json.dumps(avail)};\n'
        + snippet
        + '\nconst cases = ['
        '["python test.py","brand-python"],'
        '["cd \'C:/app\'; py -3 main.py","brand-python"],'
        '["Set-Location C:/app; & \'C:/Python312/python.exe\' run.py","brand-python"],'
        '["./script.py","brand-python"],'
        '["pytest -q","brand-python"],'
        '["cd repo && git status","brand-git"],'
        '["Get-ChildItem",""]'
        '];\n'
        'for (const [cmd, want] of cases) {'
        '  const got = brandFor({kind:"cmd", name:cmd, facts:{"Команда":cmd}});'
        '  if (got !== want) { console.error(cmd, "got:", got, "want:", want); process.exit(1); }'
        '}\n'
    )
    subprocess.run(['node'], input=script, text=True, encoding='utf-8', check=True)


def check_numbered_reads_and_schema_index():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        sk = root / 'demo-skill' / 'SKILL.md'
        sk.parent.mkdir()
        sk.write_text('---\nname: demo-skill\ndescription: Demo\n---\nbody', encoding='utf8')
        rl = root / 'AGENTS.md'
        rl.write_text('line one\nline two', encoding='utf8')
        # Antigravity numbered read_file output for skill and rule
        rows_agy = [
            dict(type='USER_INPUT', content='test'),
            dict(type='PLANNER_RESPONSE', input_tokens=5000, tool_calls=[
                dict(name='read_file', args={'Path': str(sk)}),
                dict(name='read_file', args={'Path': str(rl)}),
            ]),
            dict(type='GENERIC', content='Showing lines 1-5 of 5\n1: ---\n2: name: demo-skill\n3: description: Demo\n4: ---\n5: body'),
            dict(type='GENERIC', content='Showing lines 1-2 of 2\n1: line one\n2: line two'),
        ]
        s_agy = harness.agy_session(None, rows=rows_agy)
        inv_agy = dict(rules=[harness.rule(rl, 'Проект', origin='project')],
                       skills=[harness.skill_file(sk, 'Глобальный', origin='global')],
                       plugins=[], mcp=[], hooks=[])
        harness.annotate(inv_agy, s_agy, [], str(root))
        assert s_agy['messages'][0]['calls'][0]['returnedSkills'] == ['demo-skill']
        assert inv_agy['skills'][0]['returned'] is True and inv_agy['skills'][0]['inContext'] is True
        assert inv_agy['rules'][0]['returned'] is True and inv_agy['rules'][0]['inContext'] is True

        # Claude Code arrow-numbered Read output
        rows_cl = [
            dict(type='user', message={'content': 'test'}),
            dict(type='assistant', message={'content': [
                dict(type='tool_use', id='r1', name='Read', input={'file_path': str(sk)})]}),
            dict(type='user', message={'content': [
                dict(type='tool_result', tool_use_id='r1', content='     1→---\n     2→name: demo-skill\n     3→---\n')]}),
        ]
        s_cl = harness.claude_session(None, rows=rows_cl)
        assert s_cl['messages'][0]['calls'][0]['returnedSkills'] == ['demo-skill']

        # Codex direct MCP schema attaches schemaIndex on uniquely matched MCP item
        s_cx = harness.blank()
        s_cx['blocks']['Инструменты: mcp__cua_repl'] = dict(kind='tools', text='{"name":"mcp__cua_repl","tools":[]}')
        inv_cx = dict(rules=[], skills=[], plugins=[], hooks=[],
                      mcp=[harness.item('mcp', 'cua_repl', origin='builtin', listed=True)])
        inst = harness.session_instructions('Codex', s_cx, inv_cx, str(root))
        assert len(inst) == 1 and inv_cx['mcp'][0].get('schemaIndex') == 0


def check_context_model():
    js = (ROOT / 'ui' / 'app.js').read_text(encoding='utf-8')
    assert 'function buildContextModel(' in js and 'function filterContextGroups(' in js
    src_block = js[js.index('const sources='):js.index('// END_CONTEXT_MODEL')]
    script = """
        const assert=require('node:assert/strict')
        const isEn=()=>false,L=ru=>ru,esc=x=>x,ic=()=>'',trText=s=>String(s??'')
    """ + src_block + """
        // 1. Codex log session: rules, deferred external MCP, direct schema builtin MCP, unknown MCP,
        // agent tools, loaded vs catalog skills, hooks, system blocks, compaction archive, disabled excluded
        const codexRep={
            id:'s1', app:'Codex',
            instructions:[
                {kind:'rule', name:'AGENTS.md', evidence:'log', provider:'user', appliesTo:'global', filePath:'C:/u/.codex/AGENTS.md', tokens:300, historical:false},
                {kind:'rule', name:'AGENTS.md · repo', evidence:'log', provider:'user', appliesTo:'project', projectSubpath:'src', filePath:'D:/repo/src/AGENTS.md', tokens:500, historical:false},
                {kind:'schema', name:'Инструменты: functions', evidence:'log', provider:'builtin', appliesTo:'global', tokens:7000, historical:false},
                {kind:'schema', name:'Инструменты: mcp__cua_repl', evidence:'log', provider:'builtin', appliesTo:'global', tokens:2000, historical:false},
                {kind:'catalog', name:'Каталог скиллов', evidence:'log', provider:'mixed', appliesTo:'global', tokens:1500, historical:false},
                {kind:'catalog', name:'Каталог отложенных инструментов', evidence:'log', provider:'mixed', appliesTo:'mixed', tokens:800, historical:false},
                {kind:'developer', name:'Системные инструкции Codex', evidence:'log', provider:'builtin', appliesTo:'global', tokens:5000, historical:false},
                {kind:'memory', name:'Память Codex (memories)', evidence:'log', provider:'user', appliesTo:'global', tokens:1000, historical:false},
                {kind:'rule', name:'Old AGENTS.md', evidence:'log', provider:'user', appliesTo:'global', tokens:9000, historical:true},
            ],
            inv:{
                rules:[
                    {kind:'rule', name:'AGENTS.md', provider:'user', appliesTo:'global', path:'C:/u/.codex/AGENTS.md', inContext:true, inPrompt:true, instructionIndex:0, state:'on'},
                    {kind:'rule', name:'UNUSED.md', provider:'user', appliesTo:'project', path:'D:/repo/UNUSED.md', inContext:false, here:0, state:'off'},
                ],
                mcp:[
                    {kind:'mcp', name:'cua_repl', provider:'builtin', appliesTo:'global', inContext:true, listed:true, schemaIndex:3, tokens:2000, here:0, state:'on'},
                    {kind:'mcp', name:'context7', provider:'external', appliesTo:'project', projectSubpath:'api', inContext:true, listed:true, here:2, state:'on'},
                    {kind:'mcp', name:'artifact_session', provider:'unknown', appliesTo:'unknown', inContext:true, listed:true, logOnly:true, here:0, state:'on'},
                    {kind:'mcp', name:'disabled_srv', provider:'external', appliesTo:'global', inContext:false, listed:false, here:0, state:'off'},
                ],
                tools:[
                    {kind:'tool', name:'exec', provider:'builtin', appliesTo:'global', inContext:true, listed:true, here:5},
                    {kind:'tool', name:'wait', provider:'builtin', appliesTo:'global', inContext:true, listed:true, here:0},
                ],
                skills:[
                    {kind:'skill', name:'pdf:pdf', provider:'builtin', appliesTo:'global', inContext:true, listed:true, returned:true, here:1, state:'on'},
                    {kind:'skill', name:'ponytail', provider:'external', appliesTo:'global', plugin:'ponytail', inContext:true, listed:true, here:0, state:'on'},
                    ...Array.from({length:6}, (_,i)=>({kind:'skill', name:'usr-'+i, provider:'user', appliesTo:'global', inContext:true, listed:true, here:0, state:'on'})),
                    {kind:'skill', name:'off-skill', provider:'user', appliesTo:'global', inContext:false, listed:false, here:0, state:'off'},
                ],
                hooks:[
                    {kind:'hook', name:'guard', provider:'external', appliesTo:'project', inContext:false, here:1, state:'on'},
                    {kind:'hook', name:'idle-hook', provider:'user', appliesTo:'global', inContext:false, here:0, state:'on'},
                ],
                plugins:[]
            }
        }
        const m=buildContextModel(codexRep)
        assert.equal(m.hasLog, true)
        assert.equal(m.hasArchive, true)
        assert.equal(m.totalTokens, 300+500+7000+2000+1500+800+5000+1000)
        const byId=Object.fromEntries(m.groups.map(g=>[g.id, g]))
        assert.deepEqual(byId['rules-global'].items.map(x=>x.name), ['AGENTS.md'])
        assert.deepEqual(byId['rules-project'].items.map(x=>x.name), ['AGENTS.md · repo'])
        assert.deepEqual(byId['mcp-external'].items.map(x=>x.name), ['context7'])
        assert.equal(byId['mcp-external'].defaultCollapsed, false)
        assert.deepEqual(byId['mcp-builtin'].items.map(x=>x.name), ['cua_repl'])
        assert.equal(byId['mcp-builtin'].items[0].schemaIndex, 3)
        assert.equal(byId['mcp-unknown'].defaultCollapsed, true)
        assert.equal(byId['agent-tools'].defaultCollapsed, true)
        assert.deepEqual(byId['agent-tools'].rawIndices, [2])
        assert.deepEqual(byId['skills-loaded'].items.map(x=>x.name), ['pdf:pdf'])
        assert.equal(byId['skills-loaded'].defaultCollapsed, false)
        assert.equal(byId['skills-user'].items.length, 6)
        assert.equal(byId['skills-user'].defaultCollapsed, true)
        assert.equal(byId['skills-external'].defaultCollapsed, false)
        assert.equal(m.raw.skillCatalog, 4)
        assert.equal(m.raw.mcpCatalog, 5)
        assert.deepEqual(byId['hooks-external'].items.map(x=>x.name), ['guard'])
        assert.equal(byId['hooks-user'], undefined)
        assert.deepEqual(byId['system-context'].items.map(x=>x.name), ['Системные инструкции Codex', 'Память Codex (memories)'])
        assert.equal(byId['archive'].defaultCollapsed, true)
        assert.deepEqual(byId['archive'].items.map(x=>x.name), ['Old AGENTS.md'])

        // 2. Antigravity disk + estimate fallback
        const agyRep={
            id:'a1', app:'Antigravity',
            instructions:[
                {kind:'rule', name:'GEMINI.md', evidence:'disk', provider:'user', appliesTo:'global', filePath:'C:/g/GEMINI.md', tokens:100, historical:false},
                {kind:'catalog', name:'Каталог навыков (2)', evidence:'disk', provider:'mixed', appliesTo:'global', tokens:200, historical:false},
                {kind:'schema', name:'Схемы MCP-серверов (1)', evidence:'disk', provider:'external', appliesTo:'global', tokens:50, historical:false},
                {kind:'system', name:'Системный промпт и инструменты Antigravity', evidence:'estimate', provider:'builtin', appliesTo:'unknown', tokens:11000, historical:false},
            ],
            inv:{
                rules:[
                    {kind:'rule', name:'GEMINI.md', provider:'user', appliesTo:'global', path:'C:/g/GEMINI.md', state:'on'},
                    {kind:'rule', name:'OFF.md', provider:'external', appliesTo:'global', path:'C:/g/OFF.md', state:'off'},
                ],
                mcp:[
                    {kind:'mcp', name:'context7', provider:'external', appliesTo:'global', state:'on', here:0},
                    {kind:'mcp', name:'disabled', provider:'external', appliesTo:'global', state:'off', here:0},
                ],
                tools:[{kind:'tool', name:'read_file', provider:'builtin', appliesTo:'global', here:3}],
                skills:[
                    {kind:'skill', name:'brainstorming', provider:'external', appliesTo:'global', returned:true, inContext:true, here:1, state:'on'},
                    {kind:'skill', name:'karpathy', provider:'user', appliesTo:'global', state:'on', here:0},
                    {kind:'skill', name:'disabled-sk', provider:'user', appliesTo:'global', state:'off', here:0},
                ],
                hooks:[], plugins:[]
            }
        }
        const ma=buildContextModel(agyRep)
        assert.equal(ma.hasLog, false)
        const byA=Object.fromEntries(ma.groups.map(g=>[g.id, g]))
        assert.deepEqual(byA['rules-global'].items.map(x=>x.name), ['GEMINI.md'])
        assert.deepEqual(byA['mcp-external'].items.map(x=>x.name), ['context7'])
        assert.deepEqual(byA['skills-loaded'].items.map(x=>x.name), ['brainstorming'])
        assert.deepEqual(byA['skills-user'].items.map(x=>x.name), ['karpathy'])
        assert.deepEqual(byA['system-context'].items.map(x=>x.name), ['Системный промпт и инструменты Antigravity'])

        // 3. Filtering, used mode & autoExpand + empty session
        const f1=filterContextGroups(m, {cat:'mcp', source:'external', scope:'project', query:''})
        assert.equal(f1.autoExpand, true)
        assert.deepEqual(f1.groups.map(g=>g.id), ['mcp-external'])
        const f2=filterContextGroups(m, {cat:'all', source:'all', scope:'all', query:'usr-3'})
        assert.equal(f2.autoExpand, true)
        assert.deepEqual(f2.groups[0].items.map(x=>x.name), ['usr-3'])
        const f3=filterContextGroups(m, {cat:'archive', source:'all', scope:'all', query:''})
        assert.equal(f3.autoExpand, true)
        const fUsed=filterContextGroups(m, {mode:'used', cat:'all', source:'all', scope:'all', query:''})
        assert.equal(fUsed.autoExpand, true)
        assert.deepEqual(fUsed.groups.map(g=>g.id), ['mcp-external', 'agent-tools', 'skills-loaded', 'hooks-external'])
        assert.deepEqual(fUsed.groups.find(g=>g.id==='agent-tools').items.map(x=>x.name), ['exec'])
        assert.equal(m.usedItems, 4)
        const emptyM=buildContextModel({id:'', app:'Codex', instructions:[], inv:{rules:[],skills:[],plugins:[],mcp:[],hooks:[],tools:[]}})
        assert.equal(emptyM.totalItems, 0)
        assert.equal(emptyM.usedItems, 0)
        assert.deepEqual(emptyM.groups, [])

        // 4. Review fix regressions:
        // (a) Rule read evidence preserved during dedup (Codex instructionIndex & Antigravity path match)
        const readRuleRep={
            id:'r1', app:'Antigravity',
            instructions:[
                {kind:'rule', name:'AGENTS.md', evidence:'disk', provider:'user', appliesTo:'project', filePath:'D:/repo/AGENTS.md', tokens:120, historical:false},
                {kind:'hook', name:'hooks.json', evidence:'disk', provider:'user', appliesTo:'project', filePath:'D:/repo/.agents/hooks.json', tokens:0, historical:false},
            ],
            inv:{
                rules:[{kind:'rule', name:'AGENTS.md', provider:'user', appliesTo:'project', path:'D:/repo/AGENTS.md', state:'on', returned:true, here:2, failed:1, jump:'0:1', useJump:'0:1'}],
                hooks:[{kind:'hook', name:'hooks.json', provider:'external', appliesTo:'global', plugin:'p1', path:'C:/g/plugins/p1/hooks/hooks.json', state:'on'}],
                mcp:[], tools:[], skills:[], plugins:[]
            }
        }
        const mr=buildContextModel(readRuleRep)
        const byR=Object.fromEntries(mr.groups.map(g=>[g.id, g]))
        assert.equal(byR['rules-project'].items.length, 1)
        assert.equal(byR['rules-project'].items[0].returned, true)
        assert.equal(byR['rules-project'].items[0].here, 2)
        assert.equal(byR['rules-project'].items[0].failed, 1)
        assert.equal(byR['rules-project'].items[0].jump, '0:1')
        // (b) Distinct-path hooks sharing filename hooks.json both survive dedup
        assert.equal(byR['hooks-external'].items.length, 1)
        assert.equal(byR['hooks-user'].items.length, 1)

        // (c) Ambiguous Codex direct MCP schema merges schemaIndex, tokens, and 'schema' evidence onto logOnly MCP
        const ambigRep={
            id:'s2', app:'Codex',
            instructions:[
                {kind:'schema', name:'Инструменты: mcp__shared', evidence:'log', provider:'external', appliesTo:'unknown', tokens:220, historical:false},
            ],
            inv:{
                rules:[], skills:[], plugins:[], hooks:[], tools:[],
                mcp:[
                    {kind:'mcp', name:'shared', provider:'external', appliesTo:'global', inContext:false, here:0, state:'on'},
                    {kind:'mcp', name:'shared', provider:'external', appliesTo:'project', inContext:false, here:0, state:'on'},
                    {kind:'mcp', name:'shared', provider:'external', appliesTo:'unknown', inContext:true, listed:true, logOnly:true, tokens:0, here:1, state:'logged'},
                ]
            }
        }
        const mAmb=buildContextModel(ambigRep)
        const ambMcp=mAmb.groups.find(g=>g.id==='mcp-external').items
        assert.equal(ambMcp.length, 1)
        assert.equal(ambMcp[0].schemaIndex, 0)
        assert.equal(ambMcp[0].tokens, 220)
        assert.equal(ambMcp[0].evidence, 'schema')
    """
    subprocess.run(['node'], input=script, text=True, encoding='utf-8', check=True)
    # (d) Ctrl+K switches from both chat and context tabs to connected catalog search
    assert "if(tab==='chat'||tab==='context'){tab='connected';draw()}" in js


def check_instruction_links_and_reviews():
    from parsers import evidence
    from parsers.common import add_call
    import mcp_server
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        repo = root/'repo'
        (repo/'.git').mkdir(parents=True)
        config = root/'profile'
        external = config/'plugins'/'example'/'rules'/'AGENTS.md'
        nested = repo/'src'/'AGENTS.md'
        other = root/'other'/'AGENTS.md'
        for path in (nested, external, other):
            path.parent.mkdir(parents=True)
            path.write_text('rule', encoding='utf8')
        (config/'hooks.json').write_text('{"group":{"PreInvocation":[{}]}}')
        with patch.multiple(harness, G=config, A=root/'runtime', H=root):
            inv = harness.agy_inventory(str(repo))
            assert inv['hooks'][0]['provider'] == 'user'
            session = harness.blank()
            for path in (nested, other, nested):
                add_call(session, 'rule', 'AGENTS.md', path=str(path))
            harness.include_read_rules('Antigravity', session, inv, str(repo))
            assert len(inv['rules']) == 2
            assert inv['rules'][1]['projectSubpath'] == 'src'
            assert inv['rules'][1]['state'] == 'manual'
            inst = harness.session_instructions('Antigravity', session, inv, str(repo))
            msgs = harness.annotate(inv, session, [], str(repo))
            report = dict(id='test', app='Antigravity', cwd=str(repo), inv=inv,
                          instructions=inst, messages=msgs, ruleTargets=[], ctx={}, compactions=0)
            with patch.object(harness, 'report', return_value=report):
                rep = core.inspect_target({}, (dict(app='Antigravity', id='test', path='', cwd=str(repo)), 'pinned'))
            panel = mcp_server._panel_snapshot(rep, {})
            plugin, child = panel['inv']['rules'][:2]
            assert plugin['key'] == panel['instructions'][0]['fileKey'] and not plugin['manageable']
            assert child['manageable'] and child['key'] == panel['messages'][0]['calls'][0]['fileKey']
            assert not panel['messages'][0]['calls'][1].get('fileKey')
            (repo/'CLAUDE.local.md').write_text('personal')
            with patch.object(harness, 'L', config):
                assert harness.claude_inventory(str(repo))['rules'][0]['appliesTo'] == 'local'

    edit = dict(kind='file_edit')
    evidence.request(edit, dict(Edits=json.dumps([dict(Target='a\nb', Replacement='a\nc'),
                                                  dict(Target='x', Replacement='')])))
    assert edit['diff'] == ' a\n-b\n+c\n@@\n-x'
    write = dict(kind='file_edit')
    evidence.request(write, dict(Content='api_key=privatevalue\n'+'z'*18000))
    assert write['previewClipped'] and 'privatevalue' not in write['writePreview']
    partial = dict(kind='file_edit')
    evidence.request(partial, dict(Edits='[{"Target":"a\n<truncated 2663 bytes>'))
    evidence.response(partial, 'Applied 3 edits (+5/-3 lines).')
    assert partial['sourceClipped'] and partial['reportedChanges'] == ['5', '3'] and 'diff' not in partial
    delete = dict(kind='file_edit')
    evidence.request(delete, {}, patch='*** Begin Patch\n*** Delete File: old.py\n*** End Patch')
    assert 'old.py' in delete['diff']


def check_markdown_scopes():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        project = root / 'project'
        project.mkdir()
        (project/'.git').mkdir()
        child = project/'src'
        child.mkdir()
        config = root/'config'
        config.mkdir()
        with patch.multiple(core, C=config, G=config, L=config, APPDATA=root/'store'):
            for app, filename in [('Codex', 'AGENTS.md'), ('Antigravity', 'GEMINI.md'), ('Claude Code', 'CLAUDE.md')]:
                targets = core.instruction_targets(app, str(child))
                assert [t['path'] for t in targets] == [str(project/filename), str(config/filename)]
                state = dict(id='test', targets=targets, cwd=str(child), app=app)
                for target in targets:
                    data = core.manage_markdown(dict(op='create', id='test', scope=target['scope'], text='Правило'), state)
                    assert Path(data['path']).read_text('utf8') == 'Правило'
                with patch.multiple(harness, C=config, G=config, L=config):
                    rules = harness.INVENTORY[app](str(child), {})['rules']
                    assert {t['path'] for t in targets} <= {it['path'] for it in rules}
            (project/'AGENTS.override.md').write_text('override')
            assert core.instruction_targets('Codex', str(child))[0]['path'] == str(project/'AGENTS.override.md')


def check_mcp_server():
    import os, mcp_server
    # 1. Embedded HTML + JS syntax validation (both MCP bundle and IDE extension)
    subprocess.run(['node', '--check', str(ROOT / 'ide' / 'extension.js')], check=True)
    html = mcp_server.build_mcp_html()
    assert '#peek' not in html and 'window.pureEmbedded = true' in html
    m = re.search(r'<script>(.*)</script>', html, re.S)
    assert m, 'Expected inline script in MCP HTML'
    subprocess.run(['node', '--check', '-'], input=m.group(1).encode('utf-8'), check=True)

    # 2. Isolated filesystem test with real journals for Codex + Antigravity
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        chome = tmp / '.codex'
        ahome = tmp / '.gemini' / 'antigravity'
        sdir = chome / 'sessions' / '2026' / '12' / '28'
        sdir.mkdir(parents=True)
        tid1 = '11111111-1111-4111-8111-111111111111'
        tid2 = '22222222-2222-4222-8222-222222222222'
        agy_id = '33333333-3333-4333-8333-333333333333'
        project = tmp / 'work'
        project.mkdir()
        skill = chome / 'skills' / 'local-rule' / 'SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_bytes(b'---\nname: local-rule\ndescription: Check code\n---\nRead tests')
        builtin = chome / 'skills' / '.system' / 'managed' / 'SKILL.md'
        builtin.parent.mkdir(parents=True)
        builtin.write_bytes(skill.read_bytes())
        rule_path = chome / 'AGENTS.md'
        rule_path.write_bytes(b'old\r\n')
        for idx, tid in enumerate((tid1, tid2), 1):
            rows = [
                {'timestamp': '2026-12-28T09:00:00Z', 'type': 'session_meta', 'payload': {'id': tid, 'cwd': str(project), 'source': 'vscode'}},
                {'timestamp': '2026-12-28T09:00:01Z', 'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'content': f'SECRET_PROMPT_{idx}'}},
                {'timestamp': '2026-12-28T09:00:02Z', 'type': 'event_msg', 'payload': {'type': 'token_count', 'info': {'model_context_window': 100000, 'last_token_usage': {'input_tokens': idx * 15000}}}},
            ]
            (sdir / f'rollout-{tid}.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')
        agy_log = ahome / 'brain' / agy_id / '.system_generated' / 'logs'
        agy_log.mkdir(parents=True)
        (agy_log / 'transcript.jsonl').write_text(
            json.dumps({'type': 'USER_INPUT', 'content': '<USER_REQUEST>\nAGY_SECRET\n</USER_REQUEST>'}) + '\n',
            encoding='utf-8',
        )

        env = os.environ.copy()
        env.update({
            'HOME': str(tmp), 'USERPROFILE': str(tmp), 'LOCALAPPDATA': str(tmp / 'local'),
            'APPDATA': str(tmp / 'roaming'), 'CODEX_HOME': str(chome),
            'GEMINI_CONFIG_DIR': str(tmp / '.gemini' / 'config'),
            'CLAUDE_CONFIG_DIR': str(tmp / '.claude'),
        })
        proc = subprocess.Popen(
            [sys.executable, '-I', '-B', '-u', '-X', 'utf8', str(ROOT / 'mcp_server.py'), '--app', 'Codex'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        )

        def rpc_call(req_id, method, params=None):
            payload = {'jsonrpc': '2.0', 'id': req_id, 'method': method}
            if params is not None:
                payload['params'] = params
            proc.stdin.write((json.dumps(payload) + '\n').encode('utf-8'))
            proc.stdin.flush()
            line = proc.stdout.readline()
            assert line, proc.stderr.read().decode('utf-8', errors='replace')
            return json.loads(line.decode('utf-8'))

        try:
            init = rpc_call(1, 'initialize', {
                'protocolVersion': '2025-11-25',
                'capabilities': {'extensions': {'io.modelcontextprotocol/ui': {'mimeTypes': ['text/html;profile=mcp-app']}}},
                'clientInfo': {'name': 'codex-desktop', 'version': '1.0'},
            })['result']
            assert init['capabilities']['extensions']['io.modelcontextprotocol/ui']['mimeTypes'] == ['text/html;profile=mcp-app']

            tools = rpc_call(2, 'tools/list')['result']['tools']
            by_name = {t['name']: t for t in tools}
            assert set(by_name) == {'pure_inspector', 'pure_ui_rpc', 'pure_save_rule'}
            insp_meta = by_name['pure_inspector']['_meta']
            assert insp_meta['ui']['resourceUri'] == 'ui://pure/inspector.html'
            assert insp_meta['openai/ui']['entrypoints'] == [{'type': 'thread'}]
            assert insp_meta['com.google.antigravity/ui']['entrypoints'] == [{'type': 'aux_pane', 'title': 'Pure', 'tabKey': 'resourceUri'}]
            assert by_name['pure_ui_rpc']['_meta']['ui']['visibility'] == ['app']

            res_list = rpc_call(3, 'resources/list')['result']['resources']
            assert res_list[0]['uri'] == 'ui://pure/inspector.html' and res_list[0]['mimeType'] == 'text/html;profile=mcp-app'
            res_read = rpc_call(4, 'resources/read', {'uri': 'ui://pure/inspector.html'})['result']['contents'][0]
            assert res_read['mimeType'] == 'text/html;profile=mcp-app' and 'pureBridge' in res_read['text']

            # Unbound / anonymous session or foreign-app ID -> threadId == '', no fallback to latest journal
            for rid, bad_meta in [(5, {'openai/session': 'anon_xyz'}), (6, {'threadId': agy_id}), (7, {})]:
                unb = rpc_call(rid, 'tools/call', {'name': 'pure_inspector', 'arguments': {}, '_meta': bad_meta})['result']
                model_visible = json.dumps({'c': unb['content'], 's': unb.get('structuredContent')})
                assert 'SECRET_PROMPT' not in model_visible and 'token' not in model_visible and str(tmp) not in model_visible
                assert unb['_meta']['pure']['threadId'] == ''

            tok_unbound = unb['_meta']['pure']['token']
            lst_unbound = rpc_call(8, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': tok_unbound, 'op': 'list'}})['result']
            assert 'SECRET_PROMPT' not in json.dumps(lst_unbound['content'])
            sess_unbound = lst_unbound['_meta']['pure']['result']['sessions']
            assert {s['id'] for s in sess_unbound} == {tid1, tid2}
            assert all(s['app'] == 'Codex' and 'path' not in s for s in sess_unbound)

            empty_insp = rpc_call(9, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': tok_unbound, 'op': 'inspect', 'id': ''}})['result']
            assert empty_insp['_meta']['pure']['result']['id'] == ''
            assert empty_insp['_meta']['pure']['result']['messages'] == []

            # Foreign-app session ID rejected on inspect
            foreign = rpc_call(10, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': tok_unbound, 'op': 'inspect', 'id': agy_id}})['result']
            assert foreign.get('isError') is True

            # Two simultaneous open chats -> independent tokens & strict server-side thread pinning
            c1 = rpc_call(11, 'tools/call', {'name': 'pure_inspector', 'arguments': {}, '_meta': {'threadId': tid1}})['result']['_meta']['pure']
            c2 = rpc_call(12, 'tools/call', {'name': 'pure_inspector', 'arguments': {}, '_meta': {'threadId': tid2}})['result']['_meta']['pure']
            assert c1['threadId'] == tid1 and c2['threadId'] == tid2 and c1['token'] != c2['token']

            s1 = rpc_call(13, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': c1['token'], 'op': 'inspect', 'id': tid2}})['result']['_meta']['pure']['result']
            s2 = rpc_call(14, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': c2['token'], 'op': 'inspect', 'id': tid1}})['result']['_meta']['pure']['result']
            assert s1['id'] == tid1 and s1['ctx']['used'] == 15000
            assert s2['id'] == tid2 and s2['ctx']['used'] == 30000
            l1 = rpc_call(15, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': c1['token'], 'op': 'list'}})['result']['_meta']['pure']['result']['sessions']
            assert [x['id'] for x in l1] == [tid1]

            assert by_name['pure_save_rule']['_meta']['ui']['visibility'] == ['app']
            key = s1['inv']['rules'][0]['key']
            def panel(name='pure_ui_rpc', **args):
                return rpc_call(20, 'tools/call', {'name': name, 'arguments': {
                    'token': c1['token'], 'id': tid1, 'key': key, 'op': 'read', **args}})['result']
            assert panel(token=c2['token'], id=tid2).get('isError')
            assert panel(key=str(rule_path)).get('isError')
            version = panel()['_meta']['pure']['result']['version']
            assert not panel('pure_save_rule', version=version, text='new\n').get('isError')
            assert panel('pure_save_rule', version=version, text='lost').get('isError')
            assert rule_path.read_bytes() == b'new\r\n'
            # Previously unused user skills and host-owned entries have different permissions.
            skill_row = next(x for x in s1['inv']['skills'] if x.get('path') == str(skill))
            builtin_row = next(x for x in s1['inv']['skills'] if x.get('path') == str(builtin))
            assert not builtin_row.get('key') and not builtin_row.get('manageable')
            skey = skill_row['key']
            sk_version = panel(key=skey)['_meta']['pure']['result']['version']
            def mutate(action, **args):
                return panel('pure_save_rule', action=action, **args)
            assert mutate('create', scope='../', text='bad').get('isError')
            assert mutate('create', scope='global', text='no overwrite').get('isError')
            assert not mutate('create', scope='project', text='Test project').get('isError')
            assert (project/'AGENTS.md').read_bytes() == b'Test project'
            assert mutate('create', scope='project', text='again').get('isError')
            assert mutate('delete', key=skey, version='stale').get('isError')
            assert mutate('delete', key=skey, token=c2['token'], id=tid2, version=sk_version).get('isError')
            assert mutate('delete', key=str(builtin), version=sk_version).get('isError')
            deleted = mutate('delete', key=skey, version=sk_version)['_meta']['pure']['result']
            assert not skill.exists() and Path(deleted['backup']).read_bytes() == builtin.read_bytes()
            assert mutate('restore', key='invalid').get('isError')
            assert not mutate('restore', key=deleted['undo']).get('isError')
            assert skill.read_bytes() == builtin.read_bytes()
            assert mutate('restore', key=deleted['undo']).get('isError')
            assert panel(op='poll', token=tok_unbound, follow=True, activeId=tid2,
                         overview=True)['_meta']['pure']['result']['snapshot']['id'] == tid2
            logs = tmp / 'local/Packages/OpenAI.Codex_2p2nqsd0c76g0/LocalCache/Local/Codex/Logs'
            day = logs / core.datetime.date.today().strftime('%Y/%m/%d')
            day.mkdir(parents=True)
            route = day / 'codex-desktop-test-t0-test.log'
            for sid in (tid1, tid2, tid1):
                route.write_text('test IAB_LIFECYCLE received browser sidebar owner sync ownerRoutePath=/local/' + sid)
                result = panel(op='poll', follow=True, overview=True)['_meta']['pure']['result']
                assert result['snapshot']['id'] == sid
            assert panel().get('isError')  # Switching away revoked the earlier file handle.
            changed = rpc_call(21, 'tools/call', {'name': 'pure_ui_rpc', '_meta': {'threadId': tid2},
                'arguments': {'token': c1['token'], 'op': 'poll', 'follow': True, 'overview': True}})['result']
            assert changed['_meta']['pure']['result']['snapshot']['id'] == tid2
            assert panel().get('isError')
            # Invalid token & forbidden ops rejected
            assert rpc_call(16, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': 'forged', 'op': 'list'}})['result'].get('isError') is True
            for bad_op in ('read', 'save', 'toggle', 'reveal', 'set_limit', 'set_lang'):
                assert rpc_call(17, 'tools/call', {'name': 'pure_ui_rpc', 'arguments': {'token': c1['token'], 'op': bad_op}})['result'].get('isError') is True

            assert proc.stderr.read(0) == b''
        finally:
            proc.stdin.close()
            stderr_out = proc.stderr.read().decode('utf-8', errors='replace')
            proc.terminate()
            proc.wait(timeout=5)
            assert 'SECRET_PROMPT' not in stderr_out and str(tmp) not in stderr_out


if __name__ == '__main__':
    check_instruction_links_and_reviews()
    check_markdown_scopes()
    check_mcp_server()
    check_active_window()
    check_session_follow()
    check_numbered_reads_and_schema_index()
    check_context_model()
    check_inventory_views()
    check_source_resolution()
    check_source_labels()
    check_origins_and_subagent_filter()
    check_cmd_brand_detection()
    check_call_evidence()
    check_original_icons()
    check_evidence_and_incremental()
    check_other_appends()
    check_rules_and_redaction()
    check_icons_integrity()
    check_dynamic_local_icon_and_security()
    check_secret_redaction()
    check_readonly_no_escalation()
    check_js_syntax()
    check_rpc()
    check_parser_adversarial()
    check_toml_toggle()
    print('ALL CHECKS PASSED')
