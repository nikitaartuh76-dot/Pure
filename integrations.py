"""Install or detach only the local Pure hook. No trust settings are modified."""
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_event


def target(provider):
    home = Path.home()
    return {
        'codex': Path(os.environ.get('CODEX_HOME') or home/'.codex')/'hooks.json',
        'antigravity': Path(os.environ.get('GEMINI_CONFIG_DIR') or home/'.gemini'/'config')/'hooks.json',
        'claude': Path(os.environ.get('CLAUDE_CONFIG_DIR') or home/'.claude')/'settings.json',
    }[provider]


def update(provider, enable):
    path = target(provider)
    if path.is_symlink():
        raise ValueError(f'Refusing to overwrite a link: {path}')
    original = path.read_bytes() if path.exists() else None
    data = json.loads(original.decode('utf-8-sig')) if original is not None else {}
    section, spec = next(iter(session_event.config(provider).items()))
    event, entries = next(iter(spec.items()))
    if not isinstance(data, dict) or not isinstance(data.get(section, {}), dict):
        raise ValueError(f'Unexpected format in {path}')
    hooks = data.get(section, {})
    group = hooks.get(event, [])
    if not isinstance(group, list):
        raise ValueError(f'Unexpected event format in {path}')
    item = entries[0]
    # Match the exact wrapped handler installed by earlier Pure releases too.
    owned = [item]
    if provider == 'antigravity':
        owned.append({'hooks': [item]})
    if enable and item in group and not any(entry in group for entry in owned[1:]):
        return
    updated = [entry for entry in group if entry not in owned]
    if enable:
        updated.append(item)
    if updated == group:
        return
    if updated:
        hooks[event] = updated
        data[section] = hooks
    else:
        del hooks[event]
        if not hooks:
            del data[section]
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode='w', encoding='utf8') as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write('\n')
    try:
        if (path.read_bytes() if path.exists() else None) != original:
            raise RuntimeError(f'Concurrent modification of {path}')
        os.replace(out.name, path)
    finally:
        Path(out.name).unlink(missing_ok=True)
    print(('Enabled ' if enable else 'Detached ') + provider + ' · ' + str(path))


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('enable','disable'):
        raise SystemExit('integrations.py enable|disable codex|antigravity|claude [...]')
    for name in sys.argv[2:]:
        update(name, sys.argv[1] == 'enable')
