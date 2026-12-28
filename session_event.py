"""Optional stdin hook. Never persist prompts, paths or tool arguments."""
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path


PROVIDERS = {'codex': 'Codex', 'claude': 'Claude Code', 'antigravity': 'Antigravity'}
ID = re.compile(r'[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}')


def publish(folder, provider, event):
    app = PROVIDERS[provider]
    key = (event.get('rootConversationId') or event.get('conversationId')) if provider == 'antigravity' else event.get('session_id')
    if not isinstance(key, str) or not ID.fullmatch(key):
        return
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder, delete=False, mode='w') as f:
        json.dump({'id': key, 'time': time.time()}, f)
    try:
        os.replace(f.name, folder / (app + '.event'))
    finally:
        Path(f.name).unlink(missing_ok=True)


def latest(folder, app):
    if app not in PROVIDERS.values():
        return ''
    try:
        with (folder / (app + '.event')).open('rb') as f:
            data = json.loads(f.read(256))
        if 0 <= time.time() - data['time'] <= 120 and ID.fullmatch(data['id']):
            return data['id']
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return ''


def config(provider):
    """Return a fragment to merge manually. Do not modify the agent's profile."""
    if provider not in PROVIDERS:
        raise ValueError('Expected codex, claude or antigravity')
    exe = Path(sys.executable).as_posix()
    script = Path(__file__).resolve().as_posix()
    if re.search(r'[^a-zA-Z0-9_./: -]', exe + script):
        raise ValueError('Use a simple installation path for shell hooks')
    command = f'"{exe}" -I -B "{script}" {provider}'
    handler = {'type': 'command', 'command': command, 'timeout': 5}
    if provider == 'antigravity':
        return {'pure-session': {'PreInvocation': [handler]}}
    return {'hooks': {'UserPromptSubmit': [{'hooks': [handler]}]}}


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--config':
        print(json.dumps(config(sys.argv[2]), indent=2))
        sys.exit(0)
    try:
        publish(Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'PrismInspector',
                sys.argv[1], json.loads(sys.stdin.buffer.read(1024 * 1024)))
        if sys.argv[1] == 'antigravity':
            print('{}')
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError):
        pass  # An invalid event must never interrupt the agent.
