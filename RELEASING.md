# Release checklist

1. Check public author names and emails in the entire history. Check tracked files and earlier commits for personal paths, logs and credentials. Use only synthetic data in screenshots.
2. Align the version in install.ps1 and Prism.cs with the intended tag. Update the notices and the SDK checksum when changing dependencies.
3. Build from a clean checkout with Windows PowerShell, Python 3.11+ and Node.js. Run package.ps1 and verify the SHA-256 digest. Test extraction, launch, update and uninstall on a disposable Windows profile. Check Ctrl+Alt+I and saving a temporary file.
4. Review the ZIP manifest. Exclude user settings, caches and logs. Verify that docs, ui, parsers and licenses are present.
5. After approval, create an empty GitHub repository and push main. Run Build & Release manually to verify artifacts without publishing. Review the draft release text below.
6. Only when ready to publish, push a version tag such as v0.1.0. The tag workflow creates a public release with the ZIP and checksum. Verify links and downloads.

## v0.1.1

Исправлены ошибки с масштабированием и привязкой окна, переработана структура отображения инструкций и контекста:
- «Контекст» вынесен в отдельную вкладку с режимами **В сессии** и **Использовано**, с разбивкой правил, MCP-серверов, инструментов, навыков, хуков и системных блоков по категориям, источнику (встроенные / внешние / пользовательские) и области (глобально / в проекте).
- Вкладка **Подключено** теперь показывает только общую конфигурацию приложения без дублирования сессионных режимов.
- Исправлено распознавание нумерованных ответов при чтении `SKILL.md` и правил в Antigravity и Claude Code.

## v0.1.0

First Windows preview with a Russian interface. Explore Codex, Antigravity and Claude Code timelines, inspect recorded instructions and edit local configuration with backups. Context breakdowns and per-tool token counts are estimates. Claude Code support is experimental. Requires Python 3.11+ and WebView2. The Windows build is unsigned.
