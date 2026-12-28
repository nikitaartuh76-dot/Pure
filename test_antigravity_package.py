"""Run after build-mcp.ps1. Test the shipped plugin, outside the source tree."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET


def check():
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='Pure тест ') as tmp:
        home = Path(tmp)
        with zipfile.ZipFile(root/'dist/Pure-Antigravity-Plugin.zip') as archive:
            archive.extractall(home)
        plugin = home/'pure'
        manifest = json.loads((plugin/'plugin.json').read_bytes())
        ET.parse(plugin/manifest['logo'])
        config = json.loads((plugin/'mcp_config.json').read_bytes())['mcpServers']['inspector']
        args = [a.replace('${PLUGIN_ROOT}', str(plugin)) for a in config['args']]
        assert str(plugin) + '/mcp_server.py' in args
        env = dict(os.environ, HOME=tmp, USERPROFILE=tmp, LOCALAPPDATA=tmp, APPDATA=tmp,
                   GEMINI_CONFIG_DIR=str(home/'.gemini/config'), CODEX_HOME=str(home/'.codex'),
                   CLAUDE_CONFIG_DIR=str(home/'.claude'), PURE_SYNTHETIC='0')
        calls = [
            ('initialize', {'capabilities': {'extensions': {'io.modelcontextprotocol/ui': {}}}}),
            ('tools/list', {}), ('tools/call', {'name': 'pure_inspector', 'arguments': {}}),
            ('resources/read', {'uri': 'ui://pure/inspector.html'}),
        ]
        payload = ''.join(json.dumps(dict(jsonrpc='2.0', id=i, method=m, params=p))+'\n'
                          for i, (m, p) in enumerate(calls, 1))
        run = subprocess.run([config['command'], *args], input=payload, cwd=home, env=env,
                             capture_output=True, encoding='utf8', timeout=20, check=True)
        init, tools, opened, resource = [json.loads(line)['result'] for line in run.stdout.splitlines()]
        assert init['serverInfo']['icons']
        tool = next(t for t in tools['tools'] if t['name'] == 'pure_inspector')
        assert tool['icons'] and tool['_meta']['com.google.antigravity/ui']['entrypoints'][0]['type'] == 'aux_pane'
        assert opened['_meta']['pure']['app'] == 'Antigravity'
        ui = resource['contents'][0]
        assert ui['uri'] == tool['_meta']['ui']['resourceUri']
        assert 'id="navSeg"' in ui['text'] and 'ui/initialize' in ui['text']
        icons = list((root/'icons').glob('*.svg'))
        assert icons
        for icon in icons:
            packaged = plugin/'icons'/icon.name
            assert packaged.read_bytes() == icon.read_bytes()
            ET.parse(packaged)
        print(f'Antigravity plugin OK, {len(icons)} icons')


if __name__ == '__main__':
    check()
