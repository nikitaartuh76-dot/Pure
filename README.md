<img src="docs/pure.png" alt="" width="76">

# Pure

[Русский](README.ru.md) · [Releases](../../releases) · [License](LICENSE)

Pure is a Windows desktop inspector for Codex, Antigravity and Claude Code. Pick a conversation to see which tools ran after each request, inspect the recorded output and compare the session with the files on disk. The UI supports **English and Russian** (auto-detected from Windows locale, switchable anytime via the **EN / RU** button). The screenshots below use fictional data.

<img src="docs/chat.png" width="420" alt="Conversation and context usage in dark mode"> <img src="docs/connected.png" width="420" alt="Connected tools in light mode">

Pure is independent of the agent vendors.

## Run on Windows

1. Install Python 3.11 or newer on PATH and the [WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). Use Windows 10 or 11 x64.
2. When a release is available, download **Pure-win-x64.zip** and its **.sha256** file from Releases. Compare the digest with `Get-FileHash .\Pure-win-x64.zip -Algorithm SHA256`.
3. Extract the entire archive. Run **Pure.exe** directly or use **Install.cmd** for shortcuts and an uninstall entry. Close Pure before updating. An unsigned build may trigger a Windows warning.

## Inspect a session

Use **Ctrl+Alt+I** to show or hide Pure. Select a provider and open **Chats** (**Чаты**) to choose a conversation. **Ctrl+F** searches the current tab (including saved output previews in Timeline). Enter and Shift+Enter move between matches. **Ctrl+K** opens Connected catalog search. **F5** refreshes the report.

- **Timeline** (**Лента чата**) groups events by the preceding user message. Select a row for its source and recorded output. For linked files the journal and the current file are separate views.
- [**Context**](docs/instructions.png) (**In session / Used**) shows everything available to the agent and picked up specifically in the current session — global and project rules, external/built-in/user MCP servers and agent tools, loaded vs cataloged skills, hooks, system/memory/environment blocks, and pre-compaction archive, with raw catalog/schema previews. **Used** filters to items that were actually called, read, or triggered in this session (including failures). Disk files and estimates are marked when initial instructions are missing from the log.
- **Connected** shows everything configured in the app overall (profile and open project settings, including disabled rules, MCP servers, plugins, skills, and hooks), recent cross-session usage, and Codex enable/disable toggles.
- **Origin** distinguishes built-in components, external servers and plugins, and user-defined files. **Scope** shows where a component is configured, globally in the profile or in a project folder. Choose **Context → Used → MCP**, **External** and **Project** to see calls to external servers configured in that project. Ambiguous calls appear separately.
- A catalog entry indicates availability. A call records a request. A matching skill header in the result indicates returned text. An explicit skill message is separate evidence of prompt content. None proves the model followed the instructions.
- Use **Jump to call** (**К событию**) to jump to the first matched skill or MCP call. A name match can be ambiguous. A missing event can mean the provider omitted it.

| Source | Last reported input | Tool evidence | Instructions |
|---|---|---|---|
| Codex | Token usage and window when logged | Call IDs, recognized shell reads | Recorded message blocks and tool definitions |
| Antigravity | Input plus cache reads when available | Planner calls, results associated by order | Recorded system events and local files |
| Claude Code | Input plus cache reads and writes | Tool use and result IDs | Recorded metadata and local files |

**≈** marks estimates. **—** means unknown. Counts reflect the last reported request. The instruction share uses a character heuristic. Tool sizes use logged arguments and output or, for Antigravity, a proportional share of input growth. They cannot be added to reconstruct a bill. After compaction the split is hidden. Missing model limits use editable defaults. Search and previews can be truncated. Recent usage loads gradually for up to 15 sessions.

## Action cards and the window

Click a category below a message to filter records and recalculate estimated tokens. Errors also belong to the original action category. Expand a card for recorded fields, then open its journal preview. The app extracts evidence locally without a language model. Proposed edits describe the request. Time to response can include waiting. Tool availability and output vary by provider.

Drag the grip at the left of the header to move Pure. Drag a border or the bottom right corner to resize it. The free window remembers its bounds.

Select **Auto-dock** and focus Codex, Antigravity or Claude Code. Pure remembers this mode and follows the active agent window. Click the mini indicator near the lower right to open the full inspector panel directly, and **−** to collapse it again. **Undock** restores the previous window position. Dragging, resizing or switching to wide mode also releases the window. Docking follows the application window. Use **Chats** to select the corresponding session if needed.

## Privacy and editing

Pure reads local logs and configuration in the user profile. Remote icon downloads are off by default. Setting `PRISM_REMOTE_ICONS=1` permits requests to Simple Icons and Google that can disclose brand names and server domains. The SDK download during builds is separate.

Masking is best effort. Raw files, backups, logs and screenshots can contain credentials. Review everything before sharing. Saves validate JSON and TOML, check for external edits and keep the original under `%LOCALAPPDATA%\PrismInspector\Backups`. Settings, WebView data and backups may remain after uninstall. Editing a file changes the disk copy and does not rewrite previous prompts.

## Build and test

From a source checkout on Windows, with Node.js available for the JavaScript syntax check, run the following in PowerShell.

```powershell
.\build.ps1
python test_prism.py
.\Pure.exe
```

The build uses the Windows .NET Framework compiler and retrieves a pinned WebView2 SDK from NuGet when required. No pip dependencies are needed. Close Pure and run `.\package.ps1` to rebuild, test and create `Pure-win-x64.zip` and its SHA-256 file under `dist`. Run `.\build-mcp.ps1` to build the MCP Apps bundles (`Pure-Codex-Plugin.zip`, `Pure-Antigravity-Plugin.zip`, `Pure.mcpb`) and `.\build-ide.ps1` to package `Pure-IDE.vsix`. See [release checks](RELEASING.md).

Pure code uses the [MIT license](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md).

## Native MCP Apps, IDE, and desktop integrations

Pure ships a local **MCP Apps** server (`mcp_server.py`, `ui://pure/inspector.html`, `text/html;profile=mcp-app`) that embeds the four inspector tabs (**Timeline**, **Context**, **Connected**, **Chats**) directly inside agent clients over `stdio` without window overlays or exposing raw logs/paths to the model context:

- **Codex Desktop (`Pure-Codex-Plugin.zip`):** Extract the archive to a permanent folder (for example `%LOCALAPPDATA%\Programs\Pure\codex-marketplace`), then register and install via the Codex CLI:
  ```powershell
  codex plugin marketplace add "$env:LOCALAPPDATA\Programs\Pure\codex-marketplace"
  codex plugin add pure@pure-local
  ```
  Reload or reopen Codex Desktop if it was already running. Inside any conversation, open the side panel **`+`** tab menu and choose **Pure** (`_meta["openai/ui"].entrypoints = [{"type": "thread"}]`). Pure opens the timeline when it can identify a conversation. The host chooses which panel opens by default.

Pure uses the host thread ID when available. Unbound panels check the local Codex sidebar route or a unique Antigravity or Claude window title match. These signals depend on client versions. Pure then checks hook events and, for Codex and Antigravity, journal activity. “By activity” can select a background task. Use the footer to pin a chat or resume following.

**Context → Rules → Add instruction** offers project and global scopes and shows the destination before saving. Existing files open at the end for appending. Pure uses `AGENTS.md` for Codex (respecting nonempty `AGENTS.override.md`), `GEMINI.md` for Antigravity and `CLAUDE.md` for Claude Code. The session log stays intact. The agent sees changes on the next read, which may require starting a new session.

Open a rule in Context, Connected, or a linked read event. External plugin updates may replace edited rules. Built-in rules are read-only. Ambiguous log references never select a file by name. Scope also distinguishes personal project settings in Claude Code and session-specific instructions. Nested rules show their subfolder.

Expand edits in Timeline to review proposed changes per file. Full writes show the requested contents when no prior version is logged. The call and response remain available below the review.

**Context → Skills** opens user-owned `SKILL.md` files even before the first invocation. Select **Edit file**, press **Ctrl+S** and review the changes. Deletion affects only the selected file. Use **Restore** in Context immediately after deletion. Backups and original paths remain in `%LOCALAPPDATA%\PrismInspector\Deleted`. The footer shows the UI version.

- **Antigravity App (`Pure-Antigravity-Plugin.zip`):** Extract the `pure` folder into `%USERPROFILE%\.gemini\config\plugins\pure` (`~/.gemini/config/plugins/pure`), enable **Pure** on the **Plugins** page if prompted, and open **Pure** from the side pane **`+`** menu (`aux_pane` entrypoint) or by asking the agent to run `pure_inspector`.
- **Antigravity IDE / VS Code (`Pure-IDE.vsix`):** Install `Pure-IDE.vsix` via **Extensions: Install from VSIX…** (or build from source with `.\build-ide.ps1`). Open Pure from the Activity Bar leaf icon or the status bar item (which displays context usage `%` after the panel loads).
- **Claude Desktop (`Pure.mcpb`):** Packaged according to the MCPB `0.3` specification (`manifest.json` + Python MCP Apps server for `Claude Code` transcripts under `~/.claude/projects`). Install via **Settings → Extensions → Install Extension…** when using Claude Desktop with Python 3.11+ in `PATH`. Note: interactive MCP Apps render inside Chat/Cowork surfaces that support MCP Apps (`io.modelcontextprotocol/ui`), while inspected transcripts come from local Claude Code sessions; `Pure.mcpb` is protocol-tested without requiring a local Claude Desktop installation.

For standalone Windows desktop mode (`Pure.exe`), select **Auto-dock** to follow the active agent window. From the installed folder, you can optionally attach lightweight session-ID hooks with `python -I -B integrations.py enable codex antigravity` (review with `/hooks` in Codex) or `Connect-Claude.cmd` for local Claude Code sessions, and detach with `python -I -B integrations.py disable codex antigravity claude`.
