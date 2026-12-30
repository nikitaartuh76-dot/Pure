$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    @'
import json, shutil, zipfile
from pathlib import Path

root = Path('.').resolve()
dist = root / 'dist'
dist.mkdir(parents=True, exist_ok=True)
version = '0.3.4'

runtime_files = [
    'mcp_server.py', 'core.py', 'harness.py', 'session_event.py', 'ru_desc.py', 'icon_resolver.py',
    'LICENSE', 'THIRD_PARTY_NOTICES.md',
]

def copy_runtime(dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    for rel in runtime_files:
        src = root / rel
        if not src.is_file():
            raise FileNotFoundError(f'Missing required file: {rel}')
        shutil.copy2(src, dest / rel)
    for folder, pat in [('parsers', '*.py'), ('ui', '*'), ('icons', '*.svg'), ('licenses', '*')]:
        sub = dest / folder
        sub.mkdir(parents=True, exist_ok=True)
        for f in sorted((root / folder).glob(pat)):
            if f.is_file():
                shutil.copy2(f, sub / f.name)
    docs_sub = dest / 'docs'
    docs_sub.mkdir(parents=True, exist_ok=True)
    for asset in ('pure.svg', 'pure.png'):
        shutil.copy2(root / 'docs' / asset, docs_sub / asset)

def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def zip_dir(src_dir: Path, out_file: Path):
    if out_file.exists():
        out_file.unlink()
    with zipfile.ZipFile(out_file, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(src_dir.rglob('*')):
            if f.is_file():
                zf.write(f, f.relative_to(src_dir).as_posix())

# 1. Codex Marketplace + Plugin package
codex_stage = dist / 'codex-marketplace'
if codex_stage.exists():
    shutil.rmtree(codex_stage)
codex_plugin = codex_stage / 'plugins' / 'pure'
copy_runtime(codex_plugin)
write_json(codex_stage / '.agents' / 'plugins' / 'marketplace.json', {
    'name': 'pure-local',
    'interface': {'displayName': 'Pure'},
    'plugins': [{
        'name': 'pure',
        'source': {'source': 'local', 'path': './plugins/pure'},
        'policy': {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'},
        'category': 'Developer Tools',
    }],
})
write_json(codex_plugin / '.codex-plugin' / 'plugin.json', {
    'name': 'pure',
    'version': version,
    'description': 'Local session and context inspector for Codex.',
    'author': {'name': 'Pure'},
    'license': 'MIT',
    'mcpServers': './.mcp.json',
    'interface': {
        'displayName': 'Pure',
        'shortDescription': 'Inspect session timeline, context window, and connected tools',
        'longDescription': 'Local session inspector and instruction editor inside Codex conversations with Timeline, Context, Connected, and Chats tabs.',
        'developerName': 'Pure',
        'category': 'Developer Tools',
        'capabilities': ['Interactive', 'Read'],
        'composerIcon': './docs/pure.svg',
        'logo': './docs/pure.svg',
        'logoDark': './docs/pure.svg',
        'defaultPrompt': ['@Pure open the session inspector.'],
    },
})
write_json(codex_plugin / '.mcp.json', {
    'mcpServers': {
        'pure': {
            'command': 'python',
            'args': ['-I', '-B', '-u', '-X', 'utf8', './mcp_server.py', '--app', 'Codex'],
            'cwd': '.',
            'env_vars': ['USERPROFILE', 'HOME', 'LOCALAPPDATA', 'APPDATA', 'CODEX_HOME', 'SYSTEMROOT', 'PATH'],
        }
    }
})
zip_dir(codex_stage, dist / 'Pure-Codex-Plugin.zip')

# 2. Antigravity App Plugin package
agy_stage = dist / 'antigravity-stage'
if agy_stage.exists():
    shutil.rmtree(agy_stage)
agy_plugin = agy_stage / 'pure'
copy_runtime(agy_plugin)
(agy_plugin / 'assets').mkdir(parents=True, exist_ok=True)
shutil.copy2(root / 'docs' / 'pure.svg', agy_plugin / 'assets' / 'logo.svg')
write_json(agy_plugin / 'plugin.json', {
    'name': 'pure',
    'displayName': 'Pure',
    'version': version,
    'description': 'Local session and context inspector for Antigravity (Timeline, Context, Connected, Chats).',
    'logo': 'assets/logo.svg',
    'category': 'Developer Tools',
    'author': {'name': 'Pure'},
    'license': 'MIT',
    'suggestedPrompts': ['Open Pure inspector in the side pane'],
})
write_json(agy_plugin / 'mcp_config.json', {
    'mcpServers': {
        'inspector': {
            'command': 'python',
            'args': ['-I', '-B', '-u', '-X', 'utf8', '${PLUGIN_ROOT}/mcp_server.py', '--app', 'Antigravity'],
        }
    }
})
zip_dir(agy_stage, dist / 'Pure-Antigravity-Plugin.zip')
shutil.rmtree(agy_stage)

# 3. Claude Desktop MCPB bundle (.mcpb)
mcpb_stage = dist / 'mcpb-stage'
if mcpb_stage.exists():
    shutil.rmtree(mcpb_stage)
copy_runtime(mcpb_stage)
write_json(mcpb_stage / 'manifest.json', {
    'manifest_version': '0.3',
    'name': 'pure',
    'display_name': 'Pure',
    'version': version,
    'description': 'Local session and context inspector for Claude Code (Timeline, Context, Connected, Chats).',
    'author': {'name': 'Pure'},
    'license': 'MIT',
    'icon': 'docs/pure.png',
    'server': {
        'type': 'python',
        'entry_point': 'mcp_server.py',
        'mcp_config': {
            'command': 'python',
            'args': ['-I', '-B', '-u', '-X', 'utf8', '${__dirname}/mcp_server.py', '--app', 'Claude Code'],
        },
    },
    'tools': [{
        'name': 'pure_inspector',
        'description': 'Open the Pure session and context inspector panel.',
    }],
    'compatibility': {
        'platforms': ['win32'],
        'runtimes': {'python': '>=3.11'},
    },
})
zip_dir(mcpb_stage, dist / 'Pure.mcpb')
shutil.rmtree(mcpb_stage)
print('Built Pure-Codex-Plugin.zip, Pure-Antigravity-Plugin.zip, Pure.mcpb')
'@ | python -B -X utf8 -
    if ($LASTEXITCODE -ne 0) { throw "MCP packaging failed" }
} finally {
    Pop-Location
}
