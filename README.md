# CMaid — Transparent Desktop AI & MCP Assistant

**CMaid** is a lightweight, transparent desktop AI assistant for Windows built with Python (`PySide6`), Neural TTS (`edge-tts`), and multi-provider LLM + **MCP (Model Context Protocol)** support.

Control your PC, clean up your desktop, check system health, and manage remote servers via **[CHost MCP](https://chost.cmake.work)** — right from the bottom-right corner of your screen.

---

## Quick Install (Windows PowerShell — 1 Command)

Open **Windows PowerShell** and run:

```powershell
irm https://raw.githubusercontent.com/1clickmake/CMaid/main/install.ps1 | iex
```

The installer automatically:
1. Downloads `CMaid` into `%LOCALAPPDATA%\CMaid` (preserves your `config.json` on updates)
2. Sets up an isolated Python 3.11 environment via `uv` (without polluting your global Python)
3. Installs `PySide6`, `edge-tts`, and `Pillow`
4. Creates a Desktop shortcut (`CMaid`) and launches the assistant

### Custom Folder Installation (`git clone`)

If you prefer installing into a specific folder (e.g. `C:\Work\CMaid`):

```powershell
git clone https://github.com/1clickmake/CMaid.git
cd CMaid
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
wscript.exe .\Start_CMaid.vbs
```

---

## Key Features

- **Neon Voice Waveform Visualizer**: Real-time glowing cyan audio sine wave with digital bit sparks reacting dynamically as CMaid speaks.
- **4-Language UI & AI (`en` · `ko` · `ja` · `zh`) + 14 Neural Voices**: Switch interface and AI response language anytime, with 14 male & female voices across English, Korean, Japanese, and Chinese.

- **True Transparent Overlay**: Frameless, always-on-top character with transparent background (`WA_TranslucentBackground`), draggable anywhere on screen, and auto-fading recent chat bubbles (no scrollbar clutter).
- **Multi-Provider AI Brain**: Switch freely between **Google Gemini**, **Groq**, **OpenAI**, **OpenRouter**, or local **Ollama** in Settings (`⚙️`).
- **CHost & MCP Integration**: Connect any HTTP JSON-RPC 2.0 MCP server (such as [CHost](https://chost.cmake.work) `/mcp`) to check server stats, reload web servers, and issue SSL certificates with your voice or text.
- **PC Doctor & Desktop Cleanup**:
  - Real-time CPU / GPU / RAM / Disk diagnostics & safe memory working-set trim + `%TEMP%` cleanup
  - Categorize messy desktop files into organized folders (`프로그램_바로가기`, `이미지_모음`, `문서_모음`, `설치_압축파일`)
  - Safe Recycle Bin cleanup & instant Recycle Bin empty (`SHEmptyRecycleBinW`)
  - Universal PowerShell task runner (`pc_task`) with mandatory **1-click user approval** before execution
- **Full Customization**: Change assistant name, persona prompt, greeting, input placeholder, custom full-body character image, taskbar/tray icon, diary memory file (`memory/diary.md`), and 5 Neural TTS voice presets.
- **System Tray Ready**: Click `×` to hide silently to the Windows system tray; click the tray icon anytime to bring CMaid back.

---

## CMAKE Ecosystem

- **[CHost](https://chost.cmake.work)** — Lightweight Rust Linux Server Panel with built-in MCP Server & AI Task Alerts
- **[CRust](https://crust.cmake.work)** — 15MB Rust + Axum + SQLite FTS5 High-Performance Community Engine
- **[CNeuron](https://forum.cmake.work/page/cneuron)** — Multi-LLM AI Agent Playground, RAG Debugger & Approval Hub
- **[CMAKE Forum](https://forum.cmake.work)** — Official Community & Support

## License

MIT License
