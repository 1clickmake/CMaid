import ctypes
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
DEFAULT_DIARY = BASE_DIR / "memory" / "diary.md"
DEFAULT_ICON = BASE_DIR / "cmaid_icon.png"
EDGE_PATH = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
PORT = 38420

VOICE_PRESETS = {
    "en_f_aria": ("en-US-AriaNeural", "+0Hz", "+2%"),
    "en_f_jenny": ("en-US-JennyNeural", "+0Hz", "+0%"),
    "en_m_andrew": ("en-US-AndrewNeural", "+0Hz", "+0%"),
    "en_m_guy": ("en-US-GuyNeural", "+0Hz", "+0%"),
    "ko_f_sweet": ("ko-KR-SunHiNeural", "+6Hz", "+5%"),
    "ko_f_cute": ("ko-KR-SunHiNeural", "+14Hz", "+10%"),
    "ko_f_calm": ("ko-KR-SunHiNeural", "+0Hz", "+0%"),
    "ko_f_whisper": ("ko-KR-SunHiNeural", "-4Hz", "-6%"),
    "ko_m_warm": ("ko-KR-InJoonNeural", "+0Hz", "+0%"),
    "ko_m_multi": ("ko-KR-HyunsuMultilingualNeural", "+0Hz", "+0%"),
    "ja_f_nanami": ("ja-JP-NanamiNeural", "+4Hz", "+2%"),
    "ja_m_keita": ("ja-JP-KeitaNeural", "+0Hz", "+0%"),
    "zh_f_xiaoxiao": ("zh-CN-XiaoxiaoNeural", "+0Hz", "+0%"),
    "zh_m_yunxi": ("zh-CN-YunxiNeural", "+0Hz", "+0%"),
}

LANG_NAMES = {
    "en": "English",
    "ko": "Korean (한국어)",
    "ja": "Japanese (日本語)",
    "zh": "Chinese (中文)",
}

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
DOC_EXTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".hwp", ".hwpx", ".txt", ".md", ".csv"}
ARCHIVE_EXTS = {".zip", ".7z", ".rar", ".exe", ".msi"}
SHORTCUT_EXTS = {".lnk", ".url"}

APP_SEARCH = {
    "notepad": ["notepad.exe"],
    "메모장": ["notepad.exe"],
    "calc": ["calc.exe"],
    "계산기": ["calc.exe"],
    "paint": ["mspaint.exe"],
    "그림판": ["mspaint.exe"],
    "explorer": ["explorer.exe"],
    "탐색기": ["explorer.exe"],
    "kakaotalk": [
        r"C:\Program Files (x86)\Kakao\KakaoTalk\KakaoTalk.exe",
        r"C:\Program Files\Kakao\KakaoTalk\KakaoTalk.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Kakao\KakaoTalk\KakaoTalk.exe"),
    ],
    "카카오톡": [
        r"C:\Program Files (x86)\Kakao\KakaoTalk\KakaoTalk.exe",
        r"C:\Program Files\Kakao\KakaoTalk\KakaoTalk.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Kakao\KakaoTalk\KakaoTalk.exe"),
    ],
    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ],
    "크롬": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ],
    "edge": [str(EDGE_PATH)],
    "엣지": [str(EDGE_PATH)],
}

SEARCH_ROOTS = [
    Path.home() / "Desktop",
    Path.home() / "OneDrive" / "Desktop",
    Path.home() / "Documents",
    Path.home() / "Downloads",
]


def default_config() -> dict:
    return {
        "language": "en",
        "ai_provider": "gemini",
        "gemini_api_key": "",
        "ai_base_url": "https://api.groq.com/openai/v1",
        "ai_model": "gemini-2.5-flash",
        "ai_api_key": "",
        "assistant_name": "CMaid",
        "persona_prompt": "You are CMaid, a helpful, concise, and friendly desktop AI assistant.",
        "greeting_text": "",
        "input_placeholder": "",
        "diary_path": str(DEFAULT_DIARY),
        "voice_preset": "en_f_aria",
        "avatar_image_path": "",
        "icon_image_path": "",
        "auto_start": False,
        "mcp_enabled": False,
        "mcp_url": "",
        "mcp_token": "",
    }


def load_config() -> dict:
    base = default_config()
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            base.update(saved)
        except Exception:
            pass
    return base


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def set_autostart(enable: bool) -> bool:
    import winreg
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    vbs_path = BASE_DIR / "Start_CMaid.vbs"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            if enable:
                winreg.SetValueEx(key, "CMaid", 0, winreg.REG_SZ, f'wscript.exe "{vbs_path}"')
            else:
                try:
                    winreg.DeleteValue(key, "CMaid")
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def launch_app(name: str) -> tuple[bool, str]:
    key = name.strip().lower()
    candidates = APP_SEARCH.get(key)
    if not candidates:
        for k, v in APP_SEARCH.items():
            if k in key or key in k:
                candidates = v
                break
    for target in candidates if candidates else []:
        if target.endswith(".exe") and ("\\" not in target or Path(target).exists()):
            try:
                subprocess.Popen([target], shell=False)
                return True, f"'{name}' 바로 실행했어요!"
            except Exception as e:
                return False, f"실행 중 오류가 났어요: {e}"

    alias_map = {
        "오페라": "opera",
        "비주얼스튜디오코드": "visual studio code",
        "vscode": "visual studio code",
        "파워포인트": "powerpoint",
        "엑셀": "excel",
        "한글": "hwp",
        "텔레그램": "telegram",
        "디스코드": "discord",
    }
    search_terms = [key]
    for k_kor, k_eng in alias_map.items():
        if k_kor in key:
            search_terms.append(k_eng)

    start_dirs = [
        Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs")),
        Path(os.path.expandvars(r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs")),
    ]
    for sdir in start_dirs:
        if not sdir.exists():
            continue
        for root, _, files in os.walk(sdir):
            for fn in files:
                low_fn = fn.lower()
                if low_fn.endswith(".lnk") and any(t in low_fn for t in search_terms):
                    try:
                        os.startfile(str(Path(root) / fn))
                        return True, f"시작 메뉴에서 '{fn[:-4]}' 찾아서 실행했어요!"
                    except Exception as e:
                        return False, f"실행 중 오류가 났어요: {e}"
    return False, f"PC에서 '{name}' 프로그램을 찾지 못했어요."


def find_files(query: str, limit: int = 8) -> list[dict]:
    q = query.strip().lower()
    if not q:
        return []
    results, seen = [], set()
    for root in SEARCH_ROOTS:
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "target", "__pycache__")]
            for fn in filenames:
                if q in fn.lower():
                    full = str(Path(dirpath) / fn)
                    if full not in seen:
                        seen.add(full)
                        results.append({"name": fn, "path": full})
                        if len(results) >= limit:
                            return results
    return results


def scan_desktop_files(target: str) -> list[dict]:
    t = target.strip().lower()
    for stop in ("폴더", "파일", "바탕화면", "디렉토리", "directory", "folder", "file"):
        t = t.replace(stop, "")
    t = t.strip()
    desktops = [Path.home() / "Desktop", Path.home() / "OneDrive" / "Desktop"]
    results, seen = [], set()
    for d in desktops:
        if not d.exists():
            continue
        for p in d.iterdir():
            ext = p.suffix.lower() if p.is_file() else ""
            if ext in (".lnk", ".ini", ".url") or p.name.lower() == "desktop.ini":
                continue
            match = False
            if t in ("images", "image", "이미지", "사진", "그림"):
                match = p.is_file() and ext in IMAGE_EXTS
            elif t.startswith("."):
                match = p.is_file() and ext == t
            elif t:
                match = t in p.name.lower()
            if match:
                full = str(p)
                if full not in seen:
                    seen.add(full)
                    label = f"[폴더] {p.name}" if p.is_dir() else p.name
                    results.append({"name": label, "path": full})
    return results


def scan_desktop_organize(scope: str = "all") -> list[dict]:
    desktops = [Path.home() / "Desktop", Path.home() / "OneDrive" / "Desktop"]
    plan, seen = [], set()
    s = scope.lower()
    for d in desktops:
        if not d.exists():
            continue
        for p in d.iterdir():
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext == ".ini" or p.name.lower() == "desktop.ini":
                continue
            folder = None
            if ext in SHORTCUT_EXTS and s in ("all", "programs", "프로그램", "바로가기", ""):
                folder = "프로그램_바로가기"
            elif ext in IMAGE_EXTS and s in ("all", "images", "이미지", ""):
                folder = "이미지_모음"
            elif ext in DOC_EXTS and s in ("all", "docs", "문서", ""):
                folder = "문서_모음"
            elif ext in ARCHIVE_EXTS and s in ("all", "archives", "압축", "설치", ""):
                folder = "설치_압축파일"
            if folder:
                full = str(p)
                if full not in seen:
                    seen.add(full)
                    plan.append({"name": p.name, "src": full, "dest_dir": str(d / folder), "folder": folder})
    return plan


def execute_organize_plan(plan: list[dict]) -> int:
    moved = 0
    for item in plan:
        src = Path(item["src"])
        dest_dir = Path(item["dest_dir"])
        if not src.exists():
            continue
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            dst = dest_dir / src.name
            if dst.exists():
                dst = dest_dir / f"{src.stem}_1{src.suffix}"
            shutil.move(str(src), str(dst))
            moved += 1
        except Exception:
            pass
    return moved


def send_to_recycle_bin(paths: list[str]) -> int:
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", ctypes.c_uint),
            ("pFrom", ctypes.c_wchar_p),
            ("pTo", ctypes.c_wchar_p),
            ("fFlags", ctypes.c_uint16),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", ctypes.c_wchar_p),
        ]

    valid = [p for p in paths if p and Path(p).exists()]
    if not valid:
        return 0
    p_from = "\0".join(valid) + "\0\0"
    op = SHFILEOPSTRUCTW()
    op.wFunc = 3
    op.pFrom = p_from
    op.fFlags = 0x0040 | 0x0010 | 0x0004
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return len(valid) if res == 0 else 0


def empty_recycle_bin() -> str:
    res = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7)
    if res in (0, -2147418113):
        return "🗑️ 휴지통을 깔끔하게 비웠어요! ✨"
    return f"휴지통 비우기 완료 (코드: {res})"


def get_pc_doctor_report() -> str:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    mem = MEMORYSTATUSEX()
    mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
    total_gb = mem.ullTotalPhys / (1024 ** 3)
    avail_gb = mem.ullAvailPhys / (1024 ** 3)
    used_gb = total_gb - avail_gb

    total_d, _, free_d = shutil.disk_usage("C:\\")
    free_d_gb = free_d / (1024 ** 3)
    total_d_gb = total_d / (1024 ** 3)

    ps_info = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
        "$cpu=(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name).Trim(); "
        "$gpu=(Get-CimInstance Win32_VideoController | Select-Object -First 1 -ExpandProperty Name); "
        "$top=(Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 3 | ForEach-Object { \"$($_.ProcessName)($([math]::Round($_.WorkingSet64/1MB))MB)\" }) -join ', '; "
        "Write-Output \"$cpu|$gpu|$top\""
    )
    cpu, gpu, top_procs = "확인 중", "내장 그래픽", ""
    try:
        p = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_info],
            capture_output=True, text=True, timeout=6, encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        parts = p.stdout.strip().split("|")
        if len(parts) >= 3:
            cpu, gpu, top_procs = parts[0].strip(), parts[1].strip(), parts[2].strip()
    except Exception:
        pass

    return (
        f"🩺 PC 건강 진단 결과:\n"
        f"• CPU: {cpu}\n"
        f"• GPU: {gpu}\n"
        f"• 메모리(RAM): {used_gb:.1f}GB / {total_gb:.1f}GB 사용 ({mem.dwMemoryLoad}%, 여유 {avail_gb:.1f}GB)\n"
        f"• C드라이브: 여유 {free_d_gb:.1f}GB / {total_d_gb:.0f}GB\n"
        f"• 메모리 TOP 3: {top_procs}"
    )


def run_pc_doctor_clean() -> str:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    before = MEMORYSTATUSEX()
    before.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(before))

    ps_trim = (
        "$sig='[DllImport(\"psapi.dll\")] public static extern bool EmptyWorkingSet(IntPtr h);'; "
        "$t=Add-Type -MemberDefinition $sig -Name 'MemTrim' -Namespace 'Win32' -PassThru; "
        "Get-Process | ForEach-Object { try { $t::EmptyWorkingSet($_.Handle) | Out-Null } catch {} }"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_trim],
            capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except Exception:
        pass

    temp_dir = Path(os.environ.get("TEMP", ""))
    freed_mb = 0.0
    if temp_dir.exists():
        for item in temp_dir.iterdir():
            try:
                if item.is_file():
                    sz = item.stat().st_size
                    item.unlink()
                    freed_mb += sz / (1024 * 1024)
            except Exception:
                pass

    after = MEMORYSTATUSEX()
    after.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(after))

    gain_mb = max(0.0, (after.ullAvailPhys - before.ullAvailPhys) / (1024 * 1024))
    avail_gb = after.ullAvailPhys / (1024 ** 3)
    return f"✨ PC 닥터 최적화 완료!\n• 확보된 메모리: 약 {gain_mb:.0f}MB (현재 여유 {avail_gb:.1f}GB, 사용률 {after.dwMemoryLoad}%)\n• 임시파일 정리: {freed_mb:.1f}MB 비움"


def mcp_rpc(url: str, token: str, method: str, params: dict | None = None) -> dict:
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CMaid/1.0",
    }
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}" if not token.strip().lower().startswith("bearer ") else token.strip()
    req = urllib.request.Request(url.strip(), data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def list_mcp_tools(cfg: dict) -> list[dict]:
    if not cfg.get("mcp_enabled") or not cfg.get("mcp_url", "").strip():
        return []
    try:
        res = mcp_rpc(cfg["mcp_url"], cfg.get("mcp_token", ""), "tools/list", {})
        return res.get("result", {}).get("tools", [])
    except Exception:
        return []


def call_mcp_tool(cfg: dict, tool_name: str, args: dict | None = None) -> str:
    try:
        res = mcp_rpc(cfg["mcp_url"], cfg.get("mcp_token", ""), "tools/call", {"name": tool_name, "arguments": args or {}})
        if "error" in res:
            return f"MCP 오류: {res['error'].get('message', res['error'])}"
        content = res.get("result", {}).get("content", [])
        texts = [c.get("text", "") for c in content if isinstance(c, dict)]
        return "\n".join(texts).strip() or json.dumps(res.get("result", {}), ensure_ascii=False)
    except Exception as e:
        return f"MCP 호출 실패: {e}"


def load_recent_diary(cfg: dict, max_lines: int = 60) -> str:
    dp = Path(cfg.get("diary_path") or str(DEFAULT_DIARY))
    if not dp.exists():
        return ""
    try:
        lines = dp.read_text(encoding="utf-8", errors="ignore").splitlines()
        return "\n".join(lines[-max_lines:])[-3200:]
    except Exception:
        return ""


def build_system_prompt(cfg: dict, mcp_tools: list[dict]) -> str:
    name = cfg.get("assistant_name", "CMaid")
    persona = cfg.get("persona_prompt", "")
    lang_code = cfg.get("language", "en")
    lang_label = LANG_NAMES.get(lang_code, "English")
    diary_ctx = load_recent_diary(cfg)
    mcp_desc = ""
    if mcp_tools:
        tool_lines = [f"  * {t['name']}: {t.get('description', '')}" for t in mcp_tools]
        mcp_desc = (
            '\n- "mcp": 연결된 외부 MCP 서버 도구 실행 (target에 도구명, mcp_args에 인자 JSON 객체).\n'
            "  사용 가능한 MCP 도구:\n" + "\n".join(tool_lines)
        )
    return (
        f"Your name is '{name}'. {persona}\n"
        f"ALWAYS reply in {lang_label} unless the user explicitly asks for another language.\n"
        f"[Recent Memory]\n{diary_ctx}\n\n"
        "가능한 action 목록:\n"
        '- "launch": 프로그램 실행 (target은 프로그램 이름만)\n'
        '- "find": 파일 단순 찾기/열기 (삭제 요청이 아닐 때만 사용, target은 파일명 키워드)\n'
        '- "trash_scan": 바탕화면 파일/폴더 삭제·지우기·버리기·휴지통 정리 (이미지 전체면 target="images", 특정 파일/폴더면 이름 그대로 target에 입력)\n'
        '- "organize_scan": 바탕화면 파일/프로그램을 종류별 폴더로 분류 정리 (target="all")\n'
        '- "pc_doctor": 내 PC 사양, CPU, GPU, RAM 메모리/디스크 상태 확인 또는 메모리 확보·최적화 요청 (사양/상태 확인이면 target="specs", 메모리 확보/정리면 target="clean")\n'
        '- "pc_task": 위 액션으로 해결 안 되는 모든 PC 작업(폴더 검색/삭제, 파일 생성/수정, 설치된 앱 제거, 용량/프로세스 확인 등). target에 1줄 설명, ps_cmd에 빠른 Windows PowerShell 명령어 작성 (절대 $env:USERPROFILE 전체 -Recurse 금지! 바탕화면이 OneDrive\\Desktop일 수 있으므로 파일/폴더 작업 시 반드시 "$env:USERPROFILE\\Desktop","$env:USERPROFILE\\OneDrive\\Desktop","$env:USERPROFILE\\Downloads" 를 Get-ChildItem -Depth 2로 먼저 찾아 처리할 것. 설치된 앱 제거 시 winget uninstall 또는 Remove-AppxPackage 사용)\n'
        f'- "none": 일반 대화{mcp_desc}\n'
        "반드시 아래 JSON 형식으로만 응답해:\n"
        '{"reply": "할 말", "action": "launch|find|trash_scan|organize_scan|pc_doctor|pc_task|mcp|none", "target": "대상", "ps_cmd": "", "mcp_args": {}}'
    )


def call_ai(cfg: dict, user_msg: str, mcp_tools: list[dict]) -> dict:
    provider = cfg.get("ai_provider", "gemini")
    sys_prompt = build_system_prompt(cfg, mcp_tools)

    if provider == "gemini":
        api_key = (cfg.get("gemini_api_key") or cfg.get("ai_api_key") or "").strip()
        model = (cfg.get("ai_model") or "gemini-2.5-flash").strip()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": f"{sys_prompt}\n\n사용자: {user_msg}"}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7},
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])

    base_url = (cfg.get("ai_base_url") or "https://api.groq.com/openai/v1").strip().rstrip("/")
    if base_url.endswith("/chat/completions"):
        base_url = base_url[: -len("/chat/completions")]
    model = (cfg.get("ai_model") or "llama-3.3-70b-versatile").strip()
    api_key = (cfg.get("ai_api_key") or cfg.get("gemini_api_key") or "").strip()
    url = f"{base_url}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CMaid/1.0",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_msg},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return json.loads(data["choices"][0]["message"]["content"])


def local_fallback(user_msg: str) -> dict:
    msg = user_msg.strip()
    low = msg.lower()
    if any(w in msg for w in ("사양", "메모리", "닥터", "램", "용량")):
        if any(w in msg for w in ("확보", "정리", "최적화", "비워")):
            return {"reply": "메모리와 임시파일을 정리할게요!", "action": "pc_doctor", "target": "clean"}
        return {"reply": "PC 건강 상태를 확인해 드릴게요!", "action": "pc_doctor", "target": "specs"}
    if "정리" in msg and any(w in msg for w in ("바탕화면", "프로그램", "종류")):
        return {"reply": "바탕화면 파일들을 종류별로 분류해 볼게요!", "action": "organize_scan", "target": "all"}
    if any(w in msg for w in ("휴지통", "버려", "삭제")) and "바탕화면" in msg:
        return {"reply": "바탕화면 정리할 파일을 찾아볼게요!", "action": "trash_scan", "target": "images"}
    for app_key in APP_SEARCH:
        if app_key in low and any(w in low for w in ("켜", "열", "실행", "띄워", "run", "open")):
            return {"reply": f"바로 {app_key} 실행해 드릴게요!", "action": "launch", "target": app_key}
    if any(w in low for w in ("찾아", "검색", "어디")):
        cleaned = msg
        for stop in ("파일", "좀", "찾아줘", "찾아", "검색해줘", "검색", "어디있어", "어디", "줘"):
            cleaned = cleaned.replace(stop, "")
        if cleaned.strip():
            return {"reply": f"'{cleaned.strip()}' 파일 찾아볼게요!", "action": "find", "target": cleaned.strip()}
    return {"reply": "우측 하단 설정(⚙️)에서 무료 Gemini 또는 Groq API 키를 등록해 주세요!", "action": "none", "target": ""}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _json(self, code: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/settings":
            self._json(200, load_config())
        elif self.path == "/api/mcp/test":
            cfg = load_config()
            tools = list_mcp_tools(cfg)
            self._json(200, {"ok": len(tools) > 0, "tools": [t["name"] for t in tools]})
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            body = json.loads(raw)
        except Exception:
            body = {}

        if self.path == "/api/chat":
            msg = body.get("message", "")
            cfg = load_config()
            mcp_tools = list_mcp_tools(cfg)
            has_key = bool((cfg.get("gemini_api_key") or cfg.get("ai_api_key") or "").strip()) or cfg.get("ai_provider") == "ollama"
            if has_key:
                try:
                    res = call_ai(cfg, msg, mcp_tools)
                except Exception:
                    res = local_fallback(msg)
            else:
                res = local_fallback(msg)

            action = res.get("action", "none")
            target = res.get("target", "")
            reply = res.get("reply", "")
            files, trash_candidates, organize_plan, pc_task = [], [], [], None

            if action == "find" and any(w in msg for w in ("삭제", "지워", "버려", "휴지통")):
                action = "trash_scan"

            if "휴지통" in msg and any(w in msg for w in ("비워", "비우", "청소", "정리")):
                pc_task = {"summary": "🗑️ Windows 휴지통 완전히 비우기", "ps_cmd": "__EMPTY_RECYCLE_BIN__"}
                reply = "휴지통을 바로 비울 준비가 됐어요! 아래 승인 버튼을 눌러주세요 🗑️✨"
                action = "_handled"

            if action == "launch" and target:
                ok, info = launch_app(target)
                if not ok:
                    reply = info
            elif action == "find" and target:
                files = find_files(target)
                reply = f"'{target}' 파일 {len(files)}개를 찾았어요! 아래에서 누르면 바로 열려요" if files else f"'{target}' 파일을 못 찾았어요"
            elif action == "trash_scan":
                trash_candidates = scan_desktop_files(target or "images")
                if trash_candidates:
                    reply = f"정리할 항목 {len(trash_candidates)}개를 찾았어요! 아래 버튼 누르시면 휴지통으로 보낼게요 🗑️"
                else:
                    ps = (
                        f"$items = Get-ChildItem -Path \"$env:USERPROFILE\\Desktop\",\"$env:USERPROFILE\\OneDrive\\Desktop\",\"$env:USERPROFILE\\Downloads\" -Filter '*{target}*' -ErrorAction SilentlyContinue; "
                        f"if ($items) {{ Add-Type -AssemblyName Microsoft.VisualBasic; foreach ($i in $items) {{ if ($i.PSIsContainer) {{ [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($i.FullName,'OnlyErrorDialogs','SendToRecycleBin') }} else {{ [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($i.FullName,'OnlyErrorDialogs','SendToRecycleBin') }}; Write-Output \"휴지통 이동: $($i.FullName)\" }} }} else {{ Write-Output '대상을 찾지 못했습니다.' }}"
                    )
                    pc_task = {"summary": f"PC에서 '{target}' 찾아 휴지통으로 이동", "ps_cmd": ps}
                    reply = "바탕화면 바로 아래엔 없어서 다운로드까지 찾아서 휴지통으로 보낼 준비를 했어요! 아래 승인 버튼을 눌러주세요 🔍🗑️"
            elif action == "organize_scan":
                organize_plan = scan_desktop_organize(target or "all")
                reply = f"바탕화면 {len(organize_plan)}개 항목을 종류별 폴더로 정리할 수 있어요! 아래 버튼으로 실행해 주세요 📁" if organize_plan else "바탕화면이 이미 깔끔하게 정리되어 있어요! ✨"
            elif action == "pc_doctor":
                if (target or "").lower() == "clean":
                    reply = run_pc_doctor_clean()
                else:
                    reply = get_pc_doctor_report()
                    pc_task = {"summary": "🩺 메모리 확보 & 임시파일 정리 실행", "ps_cmd": "__PC_DOCTOR_CLEAN__"}
            elif action == "pc_task" and res.get("ps_cmd"):
                pc_task = {"summary": target or "PC 작업 실행", "ps_cmd": res.get("ps_cmd")}
                reply = reply or "아래 실행 승인 버튼을 누르시면 바로 처리할게요! ⚡"
            elif action == "mcp" and target:
                mcp_res = call_mcp_tool(cfg, target, res.get("mcp_args") or {})
                reply = f"[{target}] 실행 결과:\n{mcp_res[:350]}"

            self._json(200, {
                "reply": reply,
                "files": files,
                "trash_candidates": trash_candidates,
                "organize_plan": organize_plan,
                "pc_task": pc_task,
            })

        elif self.path == "/api/trash":
            count = send_to_recycle_bin(body.get("paths", []))
            self._json(200, {"deleted": count})

        elif self.path == "/api/organize":
            count = execute_organize_plan(body.get("plan", []))
            self._json(200, {"moved": count})

        elif self.path == "/api/run_ps":
            cmd = body.get("ps_cmd", "").strip()
            if cmd == "__EMPTY_RECYCLE_BIN__":
                self._json(200, {"ok": True, "output": empty_recycle_bin()})
                return
            if cmd == "__PC_DOCTOR_CLEAN__":
                self._json(200, {"ok": True, "output": run_pc_doctor_clean()})
                return
            if not cmd:
                self._json(400, {"ok": False, "output": "명령어가 비어 있어요."})
                return
            try:
                utf8_cmd = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; " + cmd
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", utf8_cmd],
                    capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                out = (proc.stdout or proc.stderr or "완료되었습니다.").strip()
                self._json(200, {"ok": proc.returncode == 0, "output": out[:450]})
            except Exception as e:
                self._json(500, {"ok": False, "output": str(e)})

        elif self.path == "/api/tts":
            txt = body.get("text", "").strip()
            txt = re.sub(r"[^\uAC00-\uD7A3\u3040-\u30ff\u4e00-\u9fafa-zA-Z0-9\s.,?!~]", "", txt)
            txt = re.sub(r"\s+", " ", txt).strip()
            if not txt:
                self.send_error(204)
                return
            try:
                import asyncio
                import edge_tts
                cfg = load_config()
                preset_key = body.get("preset") or cfg.get("voice_preset", "en_f_aria")
                voice, pitch, rate = VOICE_PRESETS.get(preset_key, VOICE_PRESETS["en_f_aria"])
                async def synth():
                    comm = edge_tts.Communicate(txt, voice, rate=rate, pitch=pitch)
                    buf = bytearray()
                    async for chunk in comm.stream():
                        if chunk["type"] == "audio":
                            buf.extend(chunk["data"])
                    return bytes(buf)
                audio_bytes = asyncio.run(synth())
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(audio_bytes)))
                self.end_headers()
                self.wfile.write(audio_bytes)
            except Exception:
                self.send_error(500)

        elif self.path == "/api/open_file":
            p = body.get("path", "")
            if p and Path(p).exists():
                os.startfile(p)
                self._json(200, {"ok": True})
            else:
                self._json(404, {"ok": False})
        else:
            self.send_error(404)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
