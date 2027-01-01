"""Chromium geometry checks using a static fixture of the chat layout, not a React E2E test."""
from pathlib import Path
import argparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / "frontend"

def fixture(locale, theme, history=False, error=False):
    css = (ROOT / "src/styles/tokens.css").read_text() + (ROOT / "src/index.css").read_text().split("\n", 1)[1] + (ROOT / "src/App.css").read_text()
    rtl = locale == "ar"
    message = "شرح بروتوكولات الشبكات. " if rtl else "Networking fundamentals and packet delivery. "
    history_html = '<div class="history-panel"><div class="conversation-info"><span>ID</span><code dir="ltr">02b66802-4d64-4cee-a9f1-de7559c8c453</code><button class="quiet-button">Copy</button><button class="control-button">Reload history</button></div><form class="restore-form"><input class="field-input" placeholder="Conversation ID"><button class="control-button">Restore</button></form></div>' if history else ""
    error_html = '<div class="chat-notices"><div class="chat-error">Request stopped. Restore history.</div><div class="chat-error">Check whether the message was saved before retrying.</div></div>' if error else ""
    messages = "".join(f'<article class="chat-message assistant"><div class="message-meta"><strong>AQL AI</strong><button class="quiet-button">Copy</button></div><div class="message-content"><p>{message*12}</p><div class="code-block" dir="ltr"><div class="code-toolbar"><span>python</span><button class="quiet-button">Copy code</button></div><pre><code>{"x"*250}</code></pre></div></div></article>' for _ in range(4))
    return f'''<!doctype html><html dir="{'rtl' if rtl else 'ltr'}" lang="{locale}" data-theme="{theme}"><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>{css}</style></head><body><div id="root"><div class="app-layout"><header class="app-header"><div class="brand-group"><button class="icon-control sidebar-toggle"><span class="panel-icon"></span></button><div class="brand-mark">AQL</div><span class="brand-name">AQL AI</span></div><div class="header-actions"><button class="control-button">العربية</button><button class="control-button">☀</button></div></header><aside class="sidebar"><nav class="navigation">{"".join(f'<button class="nav-item"><span class="nav-icon">◇</span><span class="nav-label">{label}</span></button>' for label in (["المحادثة","الذاكرة","المعرفة","الوكلاء","الأمان","الإعدادات"] if rtl else ["Chat","Memory","Knowledge","Agents","Security","Settings"]))}</nav></aside><main class="app-main chat-main"><section class="page-heading chat-heading"><h1>AI Chat</h1></section><section class="chat-workspace"><div class="chat-top"><div class="chat-toolbar"><span class="local-label"><span class="route-dot"></span>Local only<span class="provider-name">qwen-local</span></span><div class="toolbar-actions"><button class="control-button toolbar-button"><span class="action-symbol">↺</span><span class="toolbar-label">History</span></button><button class="control-button toolbar-button new-chat-button"><span class="action-symbol">+</span><span class="toolbar-label">New chat</span></button></div></div>{history_html}</div><div class="message-area"><div class="chat-messages">{messages}</div><button class="jump-latest control-button">↓ Latest</button></div>{error_html}<form class="chat-composer"><textarea rows="1" placeholder="Write your message..."></textarea><div class="composer-footer"><span class="character-count">0/4000 · Shift+Enter for new line</span><button class="send-button composer-action">↑</button></div></form></section></main></div></div></body></html>'''

def assert_geometry(page, width, height):
    result = page.evaluate("""() => {
      const box = s => document.querySelector(s).getBoundingClientRect();
      const transcript = document.querySelector('.chat-messages');
      return { viewport: [innerWidth,innerHeight], page: [document.documentElement.scrollWidth, document.documentElement.scrollHeight], composer: box('.chat-composer').toJSON(), send: box('.send-button').toJSON(), transcript: [transcript.clientHeight, transcript.scrollHeight], header: box('.app-header').toJSON(), sidebar: box('.sidebar').toJSON(), main: box('.chat-main').toJSON() };
    }""")
    assert result["page"][0] <= width + 1, result
    assert result["page"][1] <= height + 1, result
    assert result["composer"]["bottom"] <= height + 1, result
    assert result["send"]["bottom"] <= height + 1 and result["send"]["top"] >= 0, result
    assert result["transcript"][0] > 0 and result["transcript"][1] > result["transcript"][0], result
    assert result["header"]["top"] >= 0, result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--browser", default=None)
    p.add_argument("--screenshot", default=None)
    args = p.parse_args()
    matrix = [(1440,900,"en","dark",False,False),(1920,900,"en","dark",True,False),(1024,768,"ar","light",False,False),(768,1024,"en","light",True,False),(390,844,"ar","dark",False,False),(320,568,"en","dark",True,True),(393,700,"ar","light",True,True),(844,390,"en","dark",False,False)]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser, headless=True, args=["--no-sandbox"])
        for width,height,locale,theme,history,error in matrix:
            page = browser.new_page(viewport={"width":width,"height":height})
            page.set_content(fixture(locale,theme,history,error))
            assert_geometry(page,width,height)
            if args.screenshot and width==1440:
                page.screenshot(path=args.screenshot)
            print(f"PASS {width}x{height} {locale} {theme} history={history} error={error}")
            page.close()
        browser.close()
    print(f"Chromium static layout checks: {len(matrix)}/{len(matrix)} PASSED")
if __name__ == "__main__":
    main()
