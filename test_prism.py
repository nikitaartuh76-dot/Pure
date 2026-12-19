"""Regression & security self-check for Prism."""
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
            assert rep['app'] == app and set(rep['inv']) == {'rules', 'skills', 'plugins', 'mcp', 'hooks'}
            assert 'messages' in rep and 'instructions' in rep and 'advice' not in rep
            if rep['inv']['rules']:
                k = rep['inv']['rules'][0]['key']
                fd = rpc(10 + i, 'read', key=k)
                assert fd['text'] and fd['version']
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
        inv = dict(skills=[harness.item('skill', n)
                   for n in ('foo', 'bar')], plugins=[], mcp=[], rules=[], hooks=[])
        harness.annotate(inv, s, [])
        foo, bar = inv['skills']
        assert foo['returned'] and foo['jump'] == '0:1' and not foo.get('inPrompt')
        assert bar['inPrompt'] and not bar.get('returned')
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


if __name__ == '__main__':
    check_origins_and_subagent_filter()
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
