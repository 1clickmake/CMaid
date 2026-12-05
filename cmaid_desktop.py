import ctypes
import json
import math
import random
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from PySide6.QtCore import Qt, QPoint, QThread, QTimer, Signal, QUrl
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSystemTrayIcon,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import cmaid_agent

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_FULLBODY = BASE_DIR / "cmaid_robot.png"
DEFAULT_ICON = BASE_DIR / "cmaid_icon.png"
PORT = cmaid_agent.PORT  # Updated dynamically at startup by start_embedded_backend()

class VoiceWaveWidget(QWidget):
    """Neon glowing audio waveform visualizer active while CMaid speaks."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(44)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.speaking = False
        self.phase = 0.0
        self.amp = 0.08
        self.bits = [(random.uniform(0.25, 0.75), random.uniform(0.15, 0.65), random.choice(["0", "1"])) for _ in range(18)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(30)

    def set_speaking(self, state: bool):
        self.speaking = state

    def tick(self):
        target_amp = 1.0 if self.speaking else 0.06
        self.amp += (target_amp - self.amp) * 0.18
        self.phase += 0.24 if self.speaking else 0.05
        if self.speaking and random.random() < 0.35:
            idx = random.randrange(len(self.bits))
            self.bits[idx] = (random.uniform(0.24, 0.76), random.uniform(0.08, 0.65), random.choice(["0", "1"]))
        self.update()

    def paintEvent(self, event):
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return
        mid = h * 0.56
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        # Subtle floating binary sparks when speaking
        if self.amp > 0.22:
            p.setFont(QFont("Consolas", 8, QFont.Bold))
            alpha = int(min(180, (self.amp - 0.15) * 210))
            p.setPen(QColor(56, 189, 248, alpha))
            for bx, by, ch in self.bits:
                p.drawText(int(bx * w), int(by * (h * 0.55)), ch)

        path = QPainterPath()
        steps = 110
        for i in range(steps + 1):
            t = i / steps
            x = t * w
            # Bell-shaped Gaussian envelope: tall in center, flat at edges
            norm = (t - 0.5) * 2.0
            env = math.exp(-5.2 * norm * norm)
            wave = (
                math.sin(t * 22.0 - self.phase * 1.4) * 0.55
                + math.sin(t * 37.0 + self.phase * 2.1) * 0.30
                + math.cos(t * 13.0 - self.phase * 0.8) * 0.20
            )
            y = mid + wave * env * (h * 0.40) * self.amp
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        # Outer cyan glow + inner crisp white core
        for width_px, alpha in ((7.0, 45), (3.6, 110)):
            pen = QPen(QColor(34, 211, 238, alpha), width_px, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            p.drawPath(path)

        core_pen = QPen(QColor(240, 249, 255, 235), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(core_pen)
        p.drawPath(path)


VOICE_CHOICES = [
    ("en_f_aria", "English · Female (Aria - Bright)"),
    ("en_f_jenny", "English · Female (Jenny - Friendly)"),
    ("en_m_andrew", "English · Male (Andrew - Jarvis Style)"),
    ("en_m_guy", "English · Male (Guy - Energetic)"),
    ("ko_f_sweet", "한국어 · 여성 (상큼하고 다정한 톤)"),
    ("ko_f_cute", "한국어 · 여성 (귀엽고 발랄한 톤)"),
    ("ko_f_calm", "한국어 · 여성 (차분한 아나운서 톤)"),
    ("ko_f_whisper", "한국어 · 여성 (나긋나긋 속삭임 톤)"),
    ("ko_m_warm", "한국어 · 남성 (신뢰감 있는 톤)"),
    ("ko_m_multi", "한국어 · 남성 (다국어 스마트 톤)"),
    ("ja_f_nanami", "日本語 · 女性 (Nanami)"),
    ("ja_m_keita", "日本語 · 男性 (Keita)"),
    ("zh_f_xiaoxiao", "中文 · 女声 (Xiaoxiao)"),
    ("zh_m_yunxi", "中文 · 男声 (Yunxi)"),
]

I18N = {
    "en": {
        "win_title": "CMaid Settings",
        "tab_general": "Assistant & Memory",
        "tab_ai": "AI Model",
        "tab_mcp": "MCP Integration",
        "lang": "Language",
        "name": "Assistant Name",
        "persona": "Persona & Tone",
        "greet": "Greeting Message (use \\n for newline)",
        "ph": "Input Placeholder",
        "diary": "Diary / Memory File",
        "avatar": "Full-Body Image",
        "icon": "Taskbar & Tray Icon",
        "voice": "Voice Style",
        "autostart": "Launch automatically at Windows startup",
        "preview": "Preview",
        "select": "Browse",
        "change": "Change",
        "reset": "Default",
        "close": "Close",
        "save": "Save",
        "send": "Send",
        "default_greet": "Hello! I'm CMaid, your desktop AI assistant.\nOpen Settings (⚙️) to add your API key and get started!",
        "default_ph": "Type a command... (e.g. Check PC specs, Clean desktop)",
        "saved_msg": "Settings saved! Updated immediately.",
        "tray_toggle": "Show / Hide CMaid",
        "tray_cfg": "Settings",
        "tray_quit": "Quit",
        "ai_svc": "AI Provider",
        "base_url": "API Base URL",
        "model": "Model Name",
        "api_key": "API Key",
        "mcp_enable": "Enable external MCP server (e.g. CHost /mcp)",
        "mcp_test": "Test Connection",
        "mcp_status": "Status",
        "mcp_idle": "Not tested",
    },
    "ko": {
        "win_title": "CMaid 상세 설정",
        "tab_general": "비서 · 다이어리",
        "tab_ai": "AI 모델",
        "tab_mcp": "MCP 연동",
        "lang": "언어 (Language)",
        "name": "비서 이름",
        "persona": "성격 · 말투 규칙",
        "greet": "첫 인사말 (줄바꿈은 \\n)",
        "ph": "채팅 입력창 안내 문구",
        "diary": "다이어리 파일 경로",
        "avatar": "전신 이미지",
        "icon": "작업표시줄 · 트레이 아이콘",
        "voice": "목소리 스타일 (남/여)",
        "autostart": "PC 켤 때 우측 하단에 자동 실행",
        "preview": "미리듣기",
        "select": "선택",
        "change": "변경",
        "reset": "기본",
        "close": "닫기",
        "save": "저장하기",
        "send": "보내기",
        "default_greet": "안녕하세요! 데스크탑 AI 비서 CMaid입니다 🤖\n설정(⚙️)에서 API 키를 등록하고 무엇이든 시켜보세요!",
        "default_ph": "명령을 입력하세요... (예: 내 PC 사양 확인, 바탕화면 정리)",
        "saved_msg": "설정 저장 완료! 새 설정으로 바로 반영했어요 ✨",
        "tray_toggle": "보이기 / 숨기기",
        "tray_cfg": "설정",
        "tray_quit": "완전 종료",
        "ai_svc": "AI 서비스",
        "base_url": "API Base URL",
        "model": "모델 이름",
        "api_key": "API Key",
        "mcp_enable": "외부 MCP 서버 연동 활성화 (예: CHost /mcp)",
        "mcp_test": "연결 테스트",
        "mcp_status": "연결 상태",
        "mcp_idle": "연결 전",
    },
    "ja": {
        "win_title": "CMaid 設定",
        "tab_general": "アシスタント・記録",
        "tab_ai": "AIモデル",
        "tab_mcp": "MCP連携",
        "lang": "言語 (Language)",
        "name": "アシスタント名",
        "persona": "性格・口調",
        "greet": "初期メッセージ (改行は \\n)",
        "ph": "入力欄プレースホルダー",
        "diary": "メモリファイル",
        "avatar": "全身画像",
        "icon": "タスクバー・トレイアイコン",
        "voice": "音声スタイル",
        "autostart": "Windows起動時に自動実行",
        "preview": "試聴",
        "select": "選択",
        "change": "変更",
        "reset": "初期",
        "close": "閉じる",
        "save": "保存",
        "send": "送信",
        "default_greet": "こんにちは！デスクトップAIアシスタント CMaid です 🤖\n設定(⚙️)からAPIキーを登録してお使いください！",
        "default_ph": "コマンドを入力... (例: PCスペック確認)",
        "saved_msg": "設定を保存しました！",
        "tray_toggle": "表示 / 非表示",
        "tray_cfg": "設定",
        "tray_quit": "終了",
        "ai_svc": "AIサービス",
        "base_url": "API Base URL",
        "model": "モデル名",
        "api_key": "API Key",
        "mcp_enable": "外部MCPサーバー連携を有効化 (例: CHost /mcp)",
        "mcp_test": "接続テスト",
        "mcp_status": "接続状態",
        "mcp_idle": "未接続",
    },
    "zh": {
        "win_title": "CMaid 设置",
        "tab_general": "助手与记忆",
        "tab_ai": "AI 模型",
        "tab_mcp": "MCP 集成",
        "lang": "语言 (Language)",
        "name": "助手名称",
        "persona": "性格与语气",
        "greet": "欢迎语 (换行用 \\n)",
        "ph": "输入框提示文本",
        "diary": "记忆文件路径",
        "avatar": "全身形象图片",
        "icon": "任务栏与托盘图标",
        "voice": "语音风格 (男/女)",
        "autostart": "开机自动启动",
        "preview": "试听",
        "select": "选择",
        "change": "更改",
        "reset": "默认",
        "close": "关闭",
        "save": "保存",
        "send": "发送",
        "default_greet": "你好！我是桌面 AI 助手 CMaid 🤖\n请在设置(⚙️)中添加 API 密钥开始使用！",
        "default_ph": "输入指令... (例如：查看电脑配置)",
        "saved_msg": "设置已保存并立即生效！",
        "tray_toggle": "显示 / 隐藏",
        "tray_cfg": "设置",
        "tray_quit": "退出",
        "ai_svc": "AI 服务商",
        "base_url": "API Base URL",
        "model": "模型名称",
        "api_key": "API Key",
        "mcp_enable": "启用外部 MCP 服务器 (例如 CHost /mcp)",
        "mcp_test": "测试连接",
        "mcp_status": "状态",
        "mcp_idle": "未测试",
    },
}


def tr(cfg: dict, key: str) -> str:
    lang = cfg.get("language", "en")
    return I18N.get(lang, I18N["en"]).get(key, I18N["en"].get(key, key))

PROVIDER_DEFAULTS = {
    "gemini": ("", "gemini-2.5-flash"),
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "openrouter": ("https://openrouter.ai/api/v1", "google/gemini-2.0-flash-exp:free"),
    "ollama": ("http://127.0.0.1:11434/v1", "qwen2.5:7b"),
}


class ChatWorker(QThread):
    finished = Signal(str, list, list, list, object)

    def __init__(self, msg: str):
        super().__init__()
        self.msg = msg

    def run(self):
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{PORT}/api/chat",
                data=json.dumps({"message": self.msg}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                data = json.loads(r.read().decode("utf-8"))
            self.finished.emit(
                data.get("reply", ""),
                data.get("files", []),
                data.get("trash_candidates", []),
                data.get("organize_plan", []),
                data.get("pc_task"),
            )
        except Exception:
            self.finished.emit("잠깐 연결이 흔들렸어요! 다시 말씀해 주세요.", [], [], [], None)


class TTSWorker(QThread):
    ready = Signal(str)

    def __init__(self, text: str, preset: str | None = None):
        super().__init__()
        self.text = text
        self.preset = preset

    def run(self):
        try:
            payload = {"text": self.text}
            if self.preset:
                payload["preset"] = self.preset
            req = urllib.request.Request(
                f"http://127.0.0.1:{PORT}/api/tts",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                audio_bytes = r.read()
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
            tmp.write(audio_bytes)
            tmp.close()
            self.ready.emit(tmp.name)
        except Exception:
            pass


class SettingsDialog(QDialog):
    def __init__(self, parent=None, preview_fn=None):
        super().__init__(parent)
        self.preview_fn = preview_fn
        self.setWindowTitle("CMaid 상세 설정 ⚙️")
        self.setMinimumSize(600, 690)
        self.resize(640, 720)
        self.setStyleSheet("""
            QDialog { background: #140f21; color: #fdf4ff; font-family: 'Malgun Gothic'; }
            QTabWidget::pane { border: 1px solid #3b2763; border-radius: 12px; padding: 14px; background: #1a132b; }
            QTabBar::tab { background: #221938; color: #cbbad6; padding: 9px 18px; border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 6px; font-weight: bold; font-size: 12.5px; }
            QTabBar::tab:selected { background: #ec4899; color: #fff; }
            QLabel { color: #e9d5ff; font-size: 12.5px; font-weight: bold; }
            QLineEdit, QComboBox {
                background: #0d0917; color: #fff; border: 1px solid #4c1d95;
                border-radius: 8px; padding: 6px 10px; font-size: 12.5px; min-height: 22px;
            }
            QTextEdit {
                background: #0d0917; color: #fff; border: 1px solid #4c1d95;
                border-radius: 8px; padding: 8px 10px; font-size: 12.5px; min-height: 84px;
            }
            QComboBox QAbstractItemView { background: #171126; color: #fff; selection-background-color: #ec4899; }
            QCheckBox { color: #fdf4ff; font-size: 13px; padding: 4px 0; }
            QPushButton { background: #ec4899; color: #fff; border: none; border-radius: 8px; padding: 8px 14px; font-weight: bold; font-size: 12.5px; min-height: 20px; }
            QPushButton:hover { background: #f472b6; }
        """)
        cfg = cmaid_agent.load_config()
        self.setWindowTitle(tr(cfg, "win_title") + " ⚙️")
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(14)
        tabs = QTabWidget()

        def add_field(parent_layout, label_text, widget_or_layout):
            box = QVBoxLayout()
            box.setSpacing(5)
            box.addWidget(QLabel(label_text))
            if isinstance(widget_or_layout, QWidget):
                box.addWidget(widget_or_layout)
            else:
                box.addLayout(widget_or_layout)
            parent_layout.addLayout(box)

        tab1_scroll = QScrollArea()
        tab1_scroll.setWidgetResizable(True)
        tab1_scroll.setFrameShape(QScrollArea.NoFrame)
        tab1 = QWidget()
        f1 = QVBoxLayout(tab1)
        f1.setContentsMargins(10, 10, 10, 10)
        f1.setSpacing(11)

        self.lang_combo = QComboBox()
        for idx, (lc, llbl) in enumerate([("en", "English"), ("ko", "한국어 (Korean)"), ("ja", "日本語 (Japanese)"), ("zh", "中文 (Chinese)")]):
            self.lang_combo.addItem(llbl, lc)
            if lc == cfg.get("language", "en"):
                self.lang_combo.setCurrentIndex(idx)
        add_field(f1, tr(cfg, "lang"), self.lang_combo)

        self.name_edit = QLineEdit(cfg.get("assistant_name", "CMaid"))
        add_field(f1, tr(cfg, "name"), self.name_edit)

        self.persona_edit = QTextEdit(cfg.get("persona_prompt", ""))
        self.persona_edit.setMinimumHeight(88)
        self.persona_edit.setFixedHeight(88)
        add_field(f1, tr(cfg, "persona"), self.persona_edit)

        self.greet_edit = QLineEdit(cfg.get("greeting_text", "").replace("\n", "\\n"))
        add_field(f1, tr(cfg, "greet"), self.greet_edit)

        self.ph_edit = QLineEdit(cfg.get("input_placeholder", ""))
        add_field(f1, tr(cfg, "ph"), self.ph_edit)

        diary_row = QHBoxLayout()
        diary_row.setSpacing(8)
        self.diary_edit = QLineEdit(cfg.get("diary_path", ""))
        diary_row.addWidget(self.diary_edit, 1)
        d_btn = QPushButton("📖 " + tr(cfg, "select"))
        d_btn.setStyleSheet("background: #6366f1;")
        d_btn.clicked.connect(lambda: self.pick_file(self.diary_edit, "Select Diary", "Text/Markdown (*.md *.txt)"))
        diary_row.addWidget(d_btn)
        add_field(f1, tr(cfg, "diary"), diary_row)

        img_row = QHBoxLayout()
        img_row.setSpacing(8)
        self.img_edit = QLineEdit(cfg.get("avatar_image_path", ""))
        self.img_edit.setPlaceholderText("Default CMaid Robot")
        img_row.addWidget(self.img_edit, 1)
        pick_btn = QPushButton("🖼️ " + tr(cfg, "change"))
        pick_btn.setStyleSheet("background: #8b5cf6;")
        pick_btn.clicked.connect(lambda: self.pick_file(self.img_edit, "Select Image", "Images (*.png *.jpg *.jpeg *.webp)"))
        reset_btn = QPushButton(tr(cfg, "reset"))
        reset_btn.setStyleSheet("background: #475569;")
        reset_btn.clicked.connect(lambda: self.img_edit.setText(""))
        img_row.addWidget(pick_btn)
        img_row.addWidget(reset_btn)
        add_field(f1, tr(cfg, "avatar"), img_row)

        ico_row = QHBoxLayout()
        ico_row.setSpacing(8)
        self.ico_edit = QLineEdit(cfg.get("icon_image_path", ""))
        self.ico_edit.setPlaceholderText("Default CMaid Icon")
        ico_row.addWidget(self.ico_edit, 1)
        ico_btn = QPushButton("✨ " + tr(cfg, "change"))
        ico_btn.setStyleSheet("background: #0ea5e9;")
        ico_btn.clicked.connect(lambda: self.pick_file(self.ico_edit, "Select Icon", "Icons/Images (*.png *.ico *.jpg *.jpeg)"))
        ico_rst = QPushButton(tr(cfg, "reset"))
        ico_rst.setStyleSheet("background: #475569;")
        ico_rst.clicked.connect(lambda: self.ico_edit.setText(""))
        ico_row.addWidget(ico_btn)
        ico_row.addWidget(ico_rst)
        add_field(f1, tr(cfg, "icon"), ico_row)

        voice_row = QHBoxLayout()
        voice_row.setSpacing(8)
        self.voice_combo = QComboBox()
        cur_voice = cfg.get("voice_preset", "en_f_aria")
        for idx, (k, label) in enumerate(VOICE_CHOICES):
            self.voice_combo.addItem(label, k)
            if k == cur_voice:
                self.voice_combo.setCurrentIndex(idx)
        voice_row.addWidget(self.voice_combo, 1)
        pre_btn = QPushButton("🔊 " + tr(cfg, "preview"))
        pre_btn.setStyleSheet("background: #3b82f6;")
        pre_btn.clicked.connect(self.preview_voice)
        voice_row.addWidget(pre_btn)
        add_field(f1, tr(cfg, "voice"), voice_row)

        self.auto_chk = QCheckBox(tr(cfg, "autostart"))
        self.auto_chk.setChecked(bool(cfg.get("auto_start", False)))
        f1.addWidget(self.auto_chk)
        f1.addStretch()
        tab1_scroll.setWidget(tab1)
        tabs.addTab(tab1_scroll, "👤 " + tr(cfg, "tab_general"))

        tab2 = QWidget()
        f2 = QVBoxLayout(tab2)
        f2.setContentsMargins(10, 12, 10, 12)
        f2.setSpacing(14)

        self.prov_combo = QComboBox()
        providers = [
            ("gemini", "Google Gemini (기본 · 무료 티어)"),
            ("groq", "Groq Cloud (초고속 무료 티어)"),
            ("openai", "OpenAI (ChatGPT API)"),
            ("openrouter", "OpenRouter (다양한 무료/유료 모델)"),
            ("ollama", "Ollama (내 PC 로컬 모델)"),
        ]
        cur_prov = cfg.get("ai_provider", "gemini")
        for idx, (k, lbl) in enumerate(providers):
            self.prov_combo.addItem(lbl, k)
            if k == cur_prov:
                self.prov_combo.setCurrentIndex(idx)
        self.prov_combo.currentIndexChanged.connect(self.on_provider_changed)
        add_field(f2, "AI 서비스", self.prov_combo)

        self.base_url_edit = QLineEdit(cfg.get("ai_base_url", ""))
        self.base_url_edit.setPlaceholderText("Gemini는 비워두셔도 돼요")
        add_field(f2, "API Base URL", self.base_url_edit)

        self.model_edit = QLineEdit(cfg.get("ai_model", "gemini-2.5-flash"))
        add_field(f2, "모델 이름", self.model_edit)

        cur_key = cfg.get("gemini_api_key", "") if cur_prov == "gemini" else cfg.get("ai_api_key", "")
        self.api_key_edit = QLineEdit(cur_key)
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("Ollama 로컬은 비워두셔도 돼요")
        add_field(f2, "API Key", self.api_key_edit)

        hint_lbl = QLabel("💡 Groq / OpenRouter / OpenAI / Ollama는 모두 OpenAI 호환 API로 즉시 전환됩니다.")
        hint_lbl.setWordWrap(True)
        hint_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: normal;")
        f2.addWidget(hint_lbl)
        f2.addStretch()
        tabs.addTab(tab2, "🧠 " + tr(cfg, "tab_ai"))

        tab3 = QWidget()
        f3 = QVBoxLayout(tab3)
        f3.setContentsMargins(10, 12, 10, 12)
        f3.setSpacing(14)

        self.mcp_chk = QCheckBox("외부 MCP 서버 연동 활성화 (예: CHost /mcp)")
        self.mcp_chk.setChecked(bool(cfg.get("mcp_enabled", False)))
        f3.addWidget(self.mcp_chk)

        self.mcp_url_edit = QLineEdit(cfg.get("mcp_url", ""))
        self.mcp_url_edit.setPlaceholderText("https://your-chost-domain.com/mcp")
        add_field(f3, "MCP Server URL", self.mcp_url_edit)

        self.mcp_tok_edit = QLineEdit(cfg.get("mcp_token", ""))
        self.mcp_tok_edit.setEchoMode(QLineEdit.Password)
        self.mcp_tok_edit.setPlaceholderText("Bearer 토큰 입력")
        add_field(f3, "Bearer Token", self.mcp_tok_edit)

        test_row = QHBoxLayout()
        test_row.setSpacing(10)
        mcp_test_btn = QPushButton("🔌 연결 테스트")
        mcp_test_btn.setStyleSheet("background: #10b981;")
        mcp_test_btn.clicked.connect(self.test_mcp)
        self.mcp_status = QLabel("연결 전")
        self.mcp_status.setWordWrap(True)
        self.mcp_status.setStyleSheet("color: #cbd5e1; font-weight: normal;")
        test_row.addWidget(mcp_test_btn)
        test_row.addWidget(self.mcp_status, 1)
        add_field(f3, "연결 상태", test_row)
        f3.addStretch()
        tabs.addTab(tab3, "🔌 " + tr(cfg, "tab_mcp"))

        main_layout.addWidget(tabs)

        btn_row = QHBoxLayout()
        close_btn = QPushButton(tr(cfg, "close"))
        close_btn.setStyleSheet("background: #334155;")
        close_btn.clicked.connect(self.reject)
        save_btn = QPushButton(tr(cfg, "save"))
        save_btn.clicked.connect(self.save)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        btn_row.addWidget(save_btn)
        main_layout.addLayout(btn_row)

    def pick_file(self, target_edit: QLineEdit, title: str, filt: str):
        path, _ = QFileDialog.getOpenFileName(self, title, str(BASE_DIR), filt)
        if path:
            target_edit.setText(path)

    def on_provider_changed(self):
        prov = self.prov_combo.currentData()
        url, model = PROVIDER_DEFAULTS.get(prov, ("", ""))
        self.base_url_edit.setText(url)
        self.model_edit.setText(model)

    def test_mcp(self):
        cfg = {
            "mcp_enabled": True,
            "mcp_url": self.mcp_url_edit.text().strip(),
            "mcp_token": self.mcp_tok_edit.text().strip(),
        }
        tools = cmaid_agent.list_mcp_tools(cfg)
        if tools:
            names = ", ".join(t["name"] for t in tools[:5])
            self.mcp_status.setText(f"✅ 연결 성공! ({len(tools)}개: {names})")
        else:
            self.mcp_status.setText("❌ 연결 실패 (URL/토큰 확인 필요)")

    def preview_voice(self):
        if self.preview_fn:
            preset = self.voice_combo.currentData() or "en_f_aria"
            if preset.startswith("ko_"):
                sample = "안녕하세요! 이 목소리는 어떠세요? 마음에 드셨으면 좋겠어요!"
            elif preset.startswith("ja_"):
                sample = "こんにちは、この声はいかがですか？"
            elif preset.startswith("zh_"):
                sample = "你好！你觉得这个声音怎么样？"
            else:
                sample = "Hello! I am CMaid, your desktop AI assistant. How does this voice sound?"
            self.preview_fn(sample, preset)

    def save(self):
        cfg = cmaid_agent.load_config()
        cfg["language"] = self.lang_combo.currentData()
        cfg["assistant_name"] = self.name_edit.text().strip() or "CMaid"
        cfg["persona_prompt"] = self.persona_edit.toPlainText().strip()
        cfg["greeting_text"] = self.greet_edit.text().replace("\\n", "\n")
        cfg["input_placeholder"] = self.ph_edit.text().strip()
        cfg["diary_path"] = self.diary_edit.text().strip()
        cfg["avatar_image_path"] = self.img_edit.text().strip()
        cfg["icon_image_path"] = self.ico_edit.text().strip()
        cfg["voice_preset"] = self.voice_combo.currentData()
        auto = self.auto_chk.isChecked()
        cfg["auto_start"] = auto

        prov = self.prov_combo.currentData()
        cfg["ai_provider"] = prov
        cfg["ai_base_url"] = self.base_url_edit.text().strip()
        cfg["ai_model"] = self.model_edit.text().strip()
        key_val = self.api_key_edit.text().strip()
        if prov == "gemini":
            cfg["gemini_api_key"] = key_val
        else:
            cfg["ai_api_key"] = key_val

        cfg["mcp_enabled"] = self.mcp_chk.isChecked()
        cfg["mcp_url"] = self.mcp_url_edit.text().strip()
        cfg["mcp_token"] = self.mcp_tok_edit.text().strip()

        cmaid_agent.save_config(cfg)
        cmaid_agent.set_autostart(auto)
        self.accept()


class CMaidDesktop(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.drag_pos: QPoint | None = None
        self.tts_on = True
        self.workers = []
        self.bubble_widgets = []

        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_out)
        self.audio_out.setVolume(0.95)
        self.player.playbackStateChanged.connect(self.on_playback_changed)

        self.init_ui()
        self.init_tray()
        self.apply_custom_icon()
        self.place_bottom_right()

        cfg = cmaid_agent.load_config()
        greet = cfg.get("greeting_text") or tr(cfg, "default_greet")
        self.add_bubble("ai", greet)

    def resolve_icon(self) -> QIcon:
        cfg = cmaid_agent.load_config()
        custom = cfg.get("icon_image_path", "").strip()
        if custom:
            p = Path(custom)
            if p.exists():
                return QIcon(str(p))
            if (BASE_DIR / p.name).exists():
                return QIcon(str(BASE_DIR / p.name))
        if DEFAULT_ICON.exists():
            return QIcon(str(DEFAULT_ICON))
        return QIcon(str(DEFAULT_FULLBODY))

    def apply_custom_icon(self):
        ic = self.resolve_icon()
        QApplication.instance().setWindowIcon(ic)
        self.setWindowIcon(ic)
        if hasattr(self, "tray"):
            self.tray.setIcon(ic)

    def init_ui(self):
        self.resize(620, 460)
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)

        self.avatar_lbl = QLabel()
        self.avatar_lbl.setAlignment(Qt.AlignBottom | Qt.AlignHCenter)
        self.avatar_lbl.setFixedWidth(230)
        self.avatar_lbl.setToolTip("드래그해서 위치를 옮길 수 있어요")
        self.load_avatar_image()
        top.addWidget(self.avatar_lbl, alignment=Qt.AlignBottom)

        right_col = QVBoxLayout()
        right_col.setSpacing(6)

        top_ctrl = QHBoxLayout()
        top_ctrl.addStretch()
        close_btn = QPushButton("×")
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setToolTip("트레이로 숨기기")
        close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(18, 13, 31, 210); color: #fdf4ff;
                border: 1px solid rgba(255,255,255,55); border-radius: 14px;
                font-size: 16px; font-weight: bold;
            }
            QPushButton:hover { background: rgba(236, 72, 153, 230); }
        """)
        close_btn.clicked.connect(self.hide_to_tray)
        top_ctrl.addWidget(close_btn)
        right_col.addLayout(top_ctrl)

        self.chat_container = QWidget()
        self.chat_container.setStyleSheet("background: transparent;")
        self.chat_vbox = QVBoxLayout(self.chat_container)
        self.chat_vbox.setContentsMargins(2, 2, 4, 2)
        self.chat_vbox.setSpacing(8)
        self.chat_vbox.addStretch()
        right_col.addWidget(self.chat_container, 1)

        top.addLayout(right_col, 1)
        root.addLayout(top, 1)

        self.wave = VoiceWaveWidget(self)
        root.addWidget(self.wave)

        bar = QWidget()
        bar.setFixedHeight(52)
        bar.setStyleSheet("""
            QWidget {
                background: rgba(18, 13, 31, 225);
                border: 1px solid rgba(255, 255, 255, 48);
                border-radius: 26px;
            }
        """)
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(16, 6, 8, 6)
        bar_layout.setSpacing(6)

        cfg = cmaid_agent.load_config()
        self.inp = QLineEdit()
        self.inp.setPlaceholderText(cfg.get("input_placeholder") or tr(cfg, "default_ph"))
        self.inp.setStyleSheet("""
            QLineEdit {
                background: transparent; border: none; color: #ffffff;
                font-size: 13px; font-family: 'Malgun Gothic';
            }
        """)
        self.inp.returnPressed.connect(self.on_send)
        bar_layout.addWidget(self.inp, 1)

        self.send_btn = QPushButton(tr(cfg, "send"))
        self.send_btn.setFixedHeight(36)
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #06b6d4, stop:1 #6366f1);
                color: #fff; border: none; border-radius: 18px;
                padding: 0 16px; font-weight: bold; font-size: 12.5px; font-family: 'Malgun Gothic';
            }
            QPushButton:hover { background: #22d3ee; }
        """)
        self.send_btn.clicked.connect(self.on_send)
        bar_layout.addWidget(self.send_btn)

        self.tts_btn = QPushButton("🔊")
        self.tts_btn.setFixedSize(36, 36)
        self.tts_btn.setCursor(Qt.PointingHandCursor)
        self.tts_btn.setToolTip("목소리 켜기/끄기")
        self.tts_btn.setStyleSheet("QPushButton { background: rgba(52,211,153,55); color:#fff; border:1px solid rgba(52,211,153,140); border-radius:18px; font-size:14px; }")
        self.tts_btn.clicked.connect(self.toggle_tts)
        bar_layout.addWidget(self.tts_btn)

        cfg_btn = QPushButton("⚙️")
        cfg_btn.setFixedSize(36, 36)
        cfg_btn.setCursor(Qt.PointingHandCursor)
        cfg_btn.setToolTip("상세 설정")
        cfg_btn.setStyleSheet("QPushButton { background: rgba(255,255,255,20); color:#fff; border:1px solid rgba(255,255,255,50); border-radius:18px; font-size:14px; }")
        cfg_btn.clicked.connect(self.open_settings)
        bar_layout.addWidget(cfg_btn)

        root.addWidget(bar)

    def init_tray(self):
        self.tray = QSystemTrayIcon(self.resolve_icon(), self)
        self.tray.setToolTip("CMaid AI 비서 (클릭해서 열기)")
        menu = QMenu()
        act_toggle = QAction("🤖 보이기 / 숨기기", self)
        act_toggle.triggered.connect(self.toggle_visibility)
        act_cfg = QAction("⚙️ 설정", self)
        act_cfg.triggered.connect(self.open_settings)
        act_quit = QAction("🚪 완전 종료", self)
        act_quit.triggered.connect(self.quit_app)
        menu.addAction(act_toggle)
        menu.addAction(act_cfg)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()

    def on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.toggle_visibility()

    def toggle_visibility(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.activateWindow()
            self.raise_()

    def hide_to_tray(self):
        self.hide()
        if hasattr(self, "tray"):
            self.tray.showMessage("CMaid 대기 중", "트레이 아이콘을 누르면 다시 나타나요!", QSystemTrayIcon.Information, 1800)

    def quit_app(self):
        self.player.stop()
        if hasattr(self, "tray"):
            self.tray.hide()
        QApplication.instance().quit()

    def load_avatar_image(self):
        cfg = cmaid_agent.load_config()
        custom = cfg.get("avatar_image_path", "").strip()
        target = DEFAULT_FULLBODY
        if custom:
            p = Path(custom)
            if p.exists():
                target = p
            elif (BASE_DIR / p.name).exists():
                target = BASE_DIR / p.name
        if target.exists():
            pm = QPixmap(str(target)).scaled(220, 355, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.avatar_lbl.setPixmap(pm)

    def place_bottom_right(self):
        geo = QApplication.primaryScreen().availableGeometry()
        self.move(geo.right() - self.width() - 14, geo.bottom() - self.height() - 10)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.activateWindow()
            child = self.childAt(event.position().toPoint())
            if child is None or child is self.avatar_lbl:
                self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_pos)

    def mouseReleaseEvent(self, event):
        self.drag_pos = None

    def refresh_bubble_fades(self):
        while len(self.bubble_widgets) > 4:
            old = self.bubble_widgets.pop(0)
            self.chat_vbox.removeWidget(old)
            old.deleteLater()
        opacities = [0.22, 0.48, 0.76, 1.0]
        count = len(self.bubble_widgets)
        for idx, w in enumerate(self.bubble_widgets):
            eff = QGraphicsOpacityEffect(w)
            eff.setOpacity(opacities[4 - count + idx])
            w.setGraphicsEffect(eff)

    def add_bubble(self, who: str, text: str, files=None, trash_candidates=None, organize_plan=None, pc_task=None):
        wrap = QWidget()
        wrap.setStyleSheet("background: transparent;")
        vbox = QVBoxLayout(wrap)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(5)

        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if who == "ai":
            lbl.setStyleSheet("QLabel { background: rgba(15,23,42,225); color:#f8fafc; border:1px solid rgba(56,189,248,145); border-radius:14px; padding:10px 13px; font-size:13px; font-family:'Malgun Gothic'; }")
        else:
            lbl.setStyleSheet("QLabel { background: rgba(79,70,229,220); color:#ffffff; border:1px solid rgba(129,140,248,150); border-radius:14px; padding:9px 13px; font-size:13px; font-family:'Malgun Gothic'; }")
        vbox.addWidget(lbl)

        if files:
            for f in files:
                fb = QPushButton("📄 " + f["name"])
                fb.setCursor(Qt.PointingHandCursor)
                fb.setStyleSheet("QPushButton { background:rgba(15,23,42,230); color:#93c5fd; border:1px solid rgba(96,165,250,130); border-radius:10px; padding:6px 10px; text-align:left; font-size:12px; }")
                fb.clicked.connect(lambda _=False, p=f["path"]: self.open_file(p))
                vbox.addWidget(fb)

        if trash_candidates:
            preview = ", ".join(x["name"] for x in trash_candidates[:3])
            if len(trash_candidates) > 3:
                preview += f" 외 {len(trash_candidates) - 3}개"
            tb = QPushButton(f"🗑️ {len(trash_candidates)}개 휴지통에 버리기 ({preview})")
            tb.setCursor(Qt.PointingHandCursor)
            tb.setStyleSheet("QPushButton { background:rgba(225,29,72,225); color:#fff; border:1px solid rgba(251,113,133,180); border-radius:10px; padding:7px 12px; text-align:left; font-weight:bold; font-size:12px; }")
            paths = [x["path"] for x in trash_candidates]
            tb.clicked.connect(lambda _=False, ps=paths, btn=tb: self.confirm_trash(ps, btn))
            vbox.addWidget(tb)

        if organize_plan:
            folders = sorted(set(x["folder"] for x in organize_plan))
            ob = QPushButton(f"📁 {len(organize_plan)}개 항목 종류별 폴더로 정리 ({', '.join(folders)})")
            ob.setCursor(Qt.PointingHandCursor)
            ob.setStyleSheet("QPushButton { background:rgba(16,185,129,225); color:#fff; border:1px solid rgba(52,211,153,180); border-radius:10px; padding:7px 12px; text-align:left; font-weight:bold; font-size:12px; }")
            ob.clicked.connect(lambda _=False, pl=organize_plan, btn=ob: self.confirm_organize(pl, btn))
            vbox.addWidget(ob)

        if pc_task and pc_task.get("ps_cmd"):
            pb = QPushButton(f"⚡ 실행 승인: {pc_task.get('summary', 'PC 작업')}")
            pb.setCursor(Qt.PointingHandCursor)
            pb.setStyleSheet("QPushButton { background:rgba(245,158,11,225); color:#0f172a; border:1px solid rgba(251,191,36,200); border-radius:10px; padding:7px 12px; text-align:left; font-weight:bold; font-size:12px; }")
            pb.clicked.connect(lambda _=False, cmd=pc_task["ps_cmd"], btn=pb: self.confirm_ps(cmd, btn))
            vbox.addWidget(pb)

        self.chat_vbox.addWidget(wrap)
        self.bubble_widgets.append(wrap)
        self.refresh_bubble_fades()

        if who == "ai" and self.tts_on:
            self.play_tts(text)

    def confirm_trash(self, paths: list, btn: QPushButton):
        btn.setEnabled(False)
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{PORT}/api/trash",
                data=json.dumps({"paths": paths}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                cnt = json.loads(r.read().decode("utf-8")).get("deleted", 0)
            btn.setText(f"✅ {cnt}개 휴지통 이동 완료")
            self.add_bubble("ai", f"바탕화면 파일 {cnt}개를 휴지통으로 깔끔하게 보냈어요!")
        except Exception:
            btn.setText("❌ 정리 실패")

    def confirm_organize(self, plan: list, btn: QPushButton):
        btn.setEnabled(False)
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{PORT}/api/organize",
                data=json.dumps({"plan": plan}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                cnt = json.loads(r.read().decode("utf-8")).get("moved", 0)
            btn.setText(f"✅ {cnt}개 폴더 정리 완료")
            self.add_bubble("ai", f"바탕화면 {cnt}개 항목을 종류별 폴더로 정리했어요!")
        except Exception:
            btn.setText("❌ 정리 실패")

    def confirm_ps(self, ps_cmd: str, btn: QPushButton):
        btn.setEnabled(False)
        btn.setText("실행 중...")
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{PORT}/api/run_ps",
                data=json.dumps({"ps_cmd": ps_cmd}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8"))
            btn.setText("✅ 실행 완료" if data.get("ok") else "⚠️ 실행 확인")
            self.add_bubble("ai", data.get("output") or "작업 완료했어요!")
        except Exception as e:
            btn.setText("❌ 실행 실패")
            self.add_bubble("ai", f"실행 중 오류가 났어요: {e}")

    def open_file(self, path: str):
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{PORT}/api/open_file",
                data=json.dumps({"path": path}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            pass

    def play_tts(self, text: str, preset: str | None = None):
        w = TTSWorker(text, preset)
        w.ready.connect(self.on_tts_ready)
        self.workers.append(w)
        w.start()

    def on_playback_changed(self, state):
        if hasattr(self, "wave"):
            self.wave.set_speaking(state == QMediaPlayer.PlayingState)

    def on_tts_ready(self, mp3_path: str):
        self.player.setSource(QUrl.fromLocalFile(mp3_path))
        self.player.play()

    def toggle_tts(self):
        self.tts_on = not self.tts_on
        if self.tts_on:
            self.tts_btn.setText("🔊")
            self.tts_btn.setStyleSheet("QPushButton { background: rgba(52,211,153,55); color:#fff; border:1px solid rgba(52,211,153,140); border-radius:18px; font-size:14px; }")
        else:
            self.tts_btn.setText("🔇")
            self.tts_btn.setStyleSheet("QPushButton { background: rgba(255,255,255,20); color:#fff; border:1px solid rgba(255,255,255,50); border-radius:18px; font-size:14px; }")
            self.player.stop()

    def open_settings(self):
        dlg = SettingsDialog(self, preview_fn=self.play_tts)
        if dlg.exec():
            cfg = cmaid_agent.load_config()
            self.inp.setPlaceholderText(cfg.get("input_placeholder") or tr(cfg, "default_ph"))
            self.send_btn.setText(tr(cfg, "send"))
            self.load_avatar_image()
            self.apply_custom_icon()
            self.add_bubble("ai", tr(cfg, "saved_msg"))

    def on_send(self):
        txt = self.inp.text().strip()
        if not txt:
            return
        self.inp.clear()
        self.add_bubble("user", txt)
        w = ChatWorker(txt)
        w.finished.connect(self.on_reply)
        self.workers.append(w)
        w.start()

    def on_reply(self, reply: str, files: list, trash_candidates: list, organize_plan: list, pc_task=None):
        self.add_bubble("ai", reply, files, trash_candidates, organize_plan, pc_task)


def start_embedded_backend():
    global PORT
    server = ThreadingHTTPServer(("127.0.0.1", 0), cmaid_agent.Handler)
    PORT = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()


if __name__ == "__main__":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("cmake.cmaid.desktop.1")
    except Exception:
        pass
    start_embedded_backend()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    win = CMaidDesktop()
    win.show()
    sys.exit(app.exec())
