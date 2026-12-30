# Release checklist

1. Check public author names and emails in the entire history. Check tracked files and earlier commits for personal paths, logs and credentials. Use only synthetic data in screenshots.
2. Align the version in `install.ps1`, `Pure.cs`, `ide/package.json`, `mcp_server.py`, and `build-mcp.ps1` with the intended tag. Update the notices and the SDK checksum when changing dependencies.
3. Build from a clean checkout with Windows PowerShell, Python 3.11+ and Node.js. Run `.\package.ps1`, `.\build-mcp.ps1`, and `.\build-ide.ps1`, run `python -B -X utf8 test_antigravity_package.py` and verify SHA-256 digests. Test extraction, launch, update and uninstall on a disposable Windows profile. Check Ctrl+Alt+I and saving a temporary file.
4. Review all archive manifests (`Pure-win-x64.zip`, `Pure-Codex-Plugin.zip`, `Pure-Antigravity-Plugin.zip`, `Pure.mcpb`, `Pure-IDE.vsix`). Exclude user settings, local notes (`HANDOFF.md`), caches and logs. Verify that docs, ui, parsers and licenses are present.
5. After approval, push `main` and verify the `Build & Release` workflow passes.
6. Only when ready to publish, push a version tag such as `v0.3.4`. The tag workflow creates a public release with all packages and checksums. Verify links and downloads.
