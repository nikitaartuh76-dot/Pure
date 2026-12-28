# Release checklist

1. Check public author names and emails in the entire history. Check tracked files and earlier commits for personal paths, logs and credentials. Use only synthetic data in screenshots.
2. Align the version in `install.ps1`, `Pure.cs`, `ide/package.json`, `mcp_server.py`, and `build-mcp.ps1` with the intended tag. Update the notices and the SDK checksum when changing dependencies.
3. Build from a clean checkout with Windows PowerShell, Python 3.11+ and Node.js. Run `.\package.ps1`, `.\build-mcp.ps1`, and `.\build-ide.ps1`, and verify SHA-256 digests. Test extraction, launch, update and uninstall on a disposable Windows profile. Check Ctrl+Alt+I and saving a temporary file.
4. Review all archive manifests (`Pure-win-x64.zip`, `Pure-Codex-Plugin.zip`, `Pure-Antigravity-Plugin.zip`, `Pure.mcpb`, `Pure-IDE.vsix`). Exclude user settings, local notes (`HANDOFF.md`), caches and logs. Verify that docs, ui, parsers and licenses are present.
5. After approval, push `main` and verify the `Build & Release` workflow passes.
6. Only when ready to publish, push a version tag such as `v0.3.0`. The tag workflow creates a public release with all packages and checksums. Verify links and downloads.

## v0.3.0

- Переименование проекта Prism → **Pure**, обновлённый логотип и иконки, поддержка тёмной темы и закрепления выбранной сессии.
- Добавлен локальный read-only **MCP Apps** сервер (`mcp_server.py`, `ui://pure/inspector.html`, `text/html;profile=mcp-app`) с изоляцией данных через `_meta` и серверной проверкой токенов сессии:
  - **Codex (`Pure-Codex-Plugin.zip`)** — вкладка беседы (`_meta["openai/ui"].entrypoints = [{"type": "thread"}]`) с автоматической привязкой к проверенному `_meta.threadId` и безопасным открытием выбора чата без подстановки чужой сессии.
  - **Antigravity App (`Pure-Antigravity-Plugin.zip`)** — плагин с точкой входа `aux_pane` в боковой панели.
  - **Claude Desktop (`Pure.mcpb`)** — пакет расширения по спецификации MCPB `0.3` для просмотра локальных сессий Claude Code.
- Обновлено расширение **Antigravity IDE / VS Code (`Pure-IDE.vsix`)** и десктопное приложение (`Pure-win-x64.zip`): убрано промежуточное окно сводки (`peek`), панель сразу открывает четыре вкладки («Лента», «Контекст», «Подключено», «Чаты»), адаптирована вёрстка для узких панелей (от 330px).
- Добавлены опциональные легковесные хуки событий сессии (`integrations.py`, `session_event.py`, `Connect-Claude.cmd`).

## v0.1.1

Исправлены ошибки с масштабированием и привязкой окна, переработана структура отображения инструкций и контекста:
- «Контекст» вынесен в отдельную вкладку с режимами **В сессии** и **Использовано**, с разбивкой правил, MCP-серверов, инструментов, навыков, хуков и системных блоков по категориям, источнику (встроенные / внешние / пользовательские) и области (глобально / в проекте).
- Вкладка **Подключено** теперь показывает только общую конфигурацию приложения без дублирования сессионных режимов.
- Исправлено распознавание нумерованных ответов при чтении `SKILL.md` и правил в Antigravity и Claude Code.

## v0.1.0

First Windows preview with a Russian interface. Explore Codex, Antigravity and Claude Code timelines, inspect recorded instructions and edit local configuration with backups. Context breakdowns and per-tool token counts are estimates. Claude Code support is experimental. Requires Python 3.11+ and WebView2. The Windows build is unsigned.
