from pathlib import Path


def test_web_frontend_files_are_present() -> None:
    root = Path(__file__).resolve().parents[1]
    html = (root / "web" / "index.html").read_text(encoding="utf-8")
    css = (root / "web" / "styles.css").read_text(encoding="utf-8")
    javascript = (root / "web" / "app.js").read_text(encoding="utf-8")

    assert "Mental Health Navigator" in html
    assert "/api/ask" in javascript
    assert "/api/action" in javascript
    assert "sessionStorage" in javascript
    assert "clarifications_asked" in javascript
    assert "newChat" in javascript
    assert 'chat.clarificationsAsked = 0' in javascript
    assert "What this chat remembers" in html
    assert 'id="feedbackReasonForm"' in html
    assert "saved in a local file" in html
    assert "app.js?v=chat-bottom-20261206" in html
    assert 'id="chatPanel"' in html
    assert 'class="chat-composer"' in html
    assert "history: historyMessages" in javascript
    assert "@keyframes feedback-open" in css
    assert "prefers-reduced-motion" in css
    assert 'id="readingModeToggle" checked' in html
    assert "groq" in html.lower()
    assert 'text.dir = "auto"' in javascript
    assert "body.reading-mode .chat-message.assistant" in css
    assert "@media" in css


def test_app_launcher_is_not_streamlit() -> None:
    root = Path(__file__).resolve().parents[1]
    launcher = (root / "app.py").read_text(encoding="utf-8")

    assert "uvicorn" in launcher
    assert "streamlit" not in launcher.lower()
