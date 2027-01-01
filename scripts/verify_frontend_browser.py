"""Browser E2E against a running Vite UI with synthetic, intercepted API responses.
No real key, local model, cloud provider, or user database is used.
"""
import argparse
import json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

IDENTIFIER = "02b66802-4d64-4cee-a9f1-de7559c8c453"
KEY = "synthetic-browser-test-key"
REPLY = "# Network\n\n**TCP** and UDP\n\n- reliable\n- datagrams\n\n```python\nprint(1)\n```\n\n<img src=x onerror=window.__xss=1> [link](javascript:alert(1))"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:5173")
    parser.add_argument("--browser", default=None, help="Existing Chromium/Chrome executable")
    args = parser.parse_args()
    origin = urlparse(args.url)
    assert origin.scheme == "http" and origin.hostname in ("localhost", "127.0.0.1"), "Loopback URL required"
    history = []
    catalog = {"title": "Conversation test", "pinned": False}
    state = {"hold": False, "fail": False, "requests": 0}
    waiting = []

    def route_request(route):
        request = route.request
        path = urlparse(request.url).path
        if path == "/health":
            return route.fulfill(json={"status": "ok"})
        if request.headers.get("authorization") != "Bearer " + KEY:
            return route.fulfill(status=401, json={"detail": "Unauthorized"})
        if path == "/api/v1/knowledge/stats":
            return route.fulfill(json={"documents": 0})
        if (path == "/api/v1/conversations" and request.method == "GET") or path == "/api/v1/conversations/search":
            items = [{"conversation_id": IDENTIFIER, **catalog, "created_at":"2026-12-30T10:00:00Z", "updated_at":"2026-12-30T11:00:00Z"}] if history else []
            if path.endswith("/search") and request.post_data_json["query"] not in catalog["title"]:
                items = []
            return route.fulfill(json={"items":items,"has_more":False,"last_conversation_id":IDENTIFIER if history else None})
        if path == "/api/v1/conversations/" + IDENTIFIER and request.method == "PATCH":
            catalog.update(request.post_data_json)
            return route.fulfill(json={"conversation_id":IDENTIFIER,**catalog,"created_at":"2026-12-30T10:00:00Z","updated_at":"2026-12-30T11:00:00Z"})
        if path == "/api/v1/conversations/" + IDENTIFIER and request.method == "DELETE":
            assert request.post_data_json == {"confirmed":True}
            history.clear()
            return route.fulfill(json={"deleted":True})
        if path == "/api/v1/conversations/" + IDENTIFIER + "/open":
            return route.fulfill(json={"conversation_id":IDENTIFIER,"messages":history})
        if path == "/api/v1/conversations" and request.method == "POST":
            history.clear()
            return route.fulfill(status=201, json={"conversation_id": IDENTIFIER, "messages": []})
        if path == "/api/v1/conversations/" + IDENTIFIER:
            return route.fulfill(json={"conversation_id": IDENTIFIER, "messages": history})
        if path == "/api/v1/chat/stream":
            payload = request.post_data_json
            assert payload["mode"] == "local" and payload["allow_cloud"] is False
            assert payload["conversation_id"] == IDENTIFIER
            state["requests"] += 1
            if state["hold"]:
                waiting.append(route)
                return
            if state["fail"]:
                return route.fulfill(status=503, json={"detail": "Provider unavailable"})
            history.extend([{"role": "user", "content": payload["message"]}, {"role": "assistant", "content": REPLY}])
            data = "event: delta\ndata: " + json.dumps({"text": REPLY}) + "\n\nevent: done\ndata: " + json.dumps({"conversation_id": IDENTIFIER}) + "\n\n"
            return route.fulfill(status=200, headers={"content-type": "text/event-stream", "x-aql-provider": "echo"}, body=data)
        return route.fulfill(status=404, json={"detail": "not found"})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser, headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.grant_permissions(["clipboard-read", "clipboard-write"])
        page = context.new_page()
        runtime_errors = []
        page.on("pageerror", lambda error: runtime_errors.append(str(error)))
        page.route("**/api/v1/**", route_request)
        page.route("**/health", route_request)
        page.goto(args.url)
        input_box = page.get_by_role("textbox", name="Message", exact=True)
        expect(input_box).to_be_visible()
        page.get_by_role("button", name="Collapse sidebar").click()
        expect(page.locator(".app-layout")).to_have_class("app-layout sidebar-collapsed")
        expect(page.get_by_role("button", name="Settings", exact=True)).to_be_visible()
        page.get_by_role("button", name="Expand sidebar").click()
        expect(page.locator(".app-layout")).to_have_class("app-layout")
        page.get_by_role("button", name="Explain DNS in three points.").click()
        expect(input_box).to_have_value("Explain DNS in three points.")
        assert state["requests"] == 0
        input_box.fill("DNS هو نظام أسماء النطاقات على الإنترنت")
        expect(input_box).to_have_attribute("dir", "rtl")
        print("PASS sidebar, suggestion draft, mixed-language direction")
        input_box.fill("hello")
        page.get_by_role("button", name="Send", exact=True).click()
        expect(page.get_by_role("alert")).to_contain_text("Enter the API key")
        print("PASS missing key")
        page.get_by_role("button", name="Settings", exact=True).click()
        field = page.locator("#backend-key")
        field.fill("wrong")
        page.get_by_role("button", name="Verify key").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("Invalid API key")
        field.fill(KEY)
        page.get_by_role("button", name="Health check").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("Backend connected")
        page.get_by_role("button", name="Verify key").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("API key verified")
        print("PASS connection, wrong and correct key")
        page.get_by_role("button", name="Chat", exact=True).click()
        expect(input_box).to_have_value("hello")
        input_box.press("Shift+Enter")
        input_box.press_sequentially("world")
        expect(input_box).to_have_value("hello\nworld")
        input_box.press("Enter")
        expect(page.locator(".chat-message.assistant")).to_have_count(1)
        expect(page.locator(".message-content strong")).to_have_text("TCP")
        expect(page.locator(".code-block pre")).to_have_text("print(1)")
        expect(page.locator(".message-content img, .message-content a, .message-content script")).to_have_count(0)
        assert page.evaluate("window.__xss === undefined")
        assert state["requests"] == 1
        page.get_by_role("button", name="Copy code").click()
        expect(page.get_by_role("button", name="Copied")).to_be_visible()
        assert page.evaluate("navigator.clipboard.readText()") == "print(1)"
        print("PASS keyboard, Markdown, inert HTML, clipboard, single send")
        expect(page.get_by_role("button", name="Conversation test", exact=True)).to_be_visible()
        page.get_by_role("button", name="Rename: Conversation test").click()
        page.get_by_role("textbox", name="Conversation title").fill("Renamed")
        page.get_by_role("button", name="Save", exact=True).click()
        expect(page.get_by_role("button", name="Renamed", exact=True)).to_be_visible()
        page.get_by_role("button", name="Pin: Renamed").click()
        expect(page.get_by_role("button", name="Unpin: Renamed")).to_be_visible()
        page.get_by_role("textbox", name="Search conversations").fill("missing")
        page.get_by_role("button", name="Search", exact=True).click()
        expect(page.get_by_text("No matches")).to_be_visible()
        page.get_by_role("button", name="Clear search").click()
        expect(page.get_by_role("button", name="Renamed", exact=True)).to_be_visible()
        page.get_by_role("button", name="Delete: Renamed").click()
        page.get_by_role("button", name="Cancel", exact=True).click()
        expect(page.get_by_role("button", name="Renamed", exact=True)).to_be_visible()
        print("PASS catalog rename, pin, search, cancellation")

        # Stop before the synthetic server replies.
        state["hold"] = True
        input_box.fill("long task")
        input_box.press("Enter")
        expect(page.get_by_role("button", name="Stop", exact=True)).to_be_visible()
        page.get_by_role("button", name="Stop", exact=True).click()
        expect(page.get_by_text("Streaming stopped in the browser.")).to_be_visible()
        expect(input_box).to_have_value("long task")
        expect(page.get_by_role("button", name="Send", exact=True)).to_be_disabled()
        for held in waiting:
            try:
                held.abort()
            except Exception:
                pass
        state["hold"] = False
        page.get_by_role("button", name="Reload history").click()
        expect(page.get_by_role("button", name="Send", exact=True)).to_be_enabled()
        print("PASS abort, preserve draft, reconcile")
        state["fail"] = True
        page.get_by_role("button", name="Send", exact=True).click()
        expect(page.get_by_text("AI provider unavailable.")).to_be_visible()
        expect(input_box).to_have_value("long task")
        page.get_by_role("button", name="Reload history").click()
        expect(page.get_by_role("button", name="Send", exact=True)).to_be_enabled()
        state["fail"] = False
        print("PASS HTTP failure and draft recovery")
        input_box.fill("")
        if not page.locator("#history-panel").is_visible():
            page.get_by_role("button", name="History", exact=True).click()
        expect(page.locator(".conversation-info code")).to_have_text(IDENTIFIER)
        page.get_by_role("button", name="History", exact=True).click()
        page.get_by_role("button", name="العربية", exact=True).click()
        expect(page.locator("html")).to_have_attribute("dir", "rtl")
        page.get_by_role("button", name="تغيير المظهر").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        for width, height in ((1920, 900), (1440, 900), (390, 844), (320, 568), (844, 390)):
            page.set_viewport_size({"width":width,"height":height})
            assert page.evaluate("""() => {const c=document.querySelector('.chat-composer').getBoundingClientRect();const m=document.querySelector('.chat-messages');return c.bottom <= innerHeight+1 && c.top >= 0 && m.clientHeight > 0 && document.documentElement.scrollWidth <= innerWidth+1}"""), (width, height)
        page.set_viewport_size({"width":390,"height":844})
        page.reload()
        expect(page.locator("html")).to_have_attribute("dir", "rtl")
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        assert page.evaluate("Object.keys(localStorage).every(k => ['aql-ui-locale','aql-ui-theme'].includes(k))")
        assert page.evaluate("!JSON.stringify(localStorage).includes('synthetic-browser-test-key')")
        page.get_by_role("button", name="English", exact=True).click()
        page.get_by_role("button", name="Open navigation", exact=True).click()
        page.get_by_role("button", name="Settings", exact=True).click()
        expect(page.locator("#backend-key")).to_have_value("")
        page.locator("#backend-key").fill(KEY)
        page.get_by_role("button", name="Verify key").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("API key verified")
        page.get_by_role("button", name="Open navigation", exact=True).click()
        page.get_by_role("button", name="Chat", exact=True).click()
        expect(page.locator(".chat-message.assistant")).to_have_count(1)
        page.get_by_role("button", name="History", exact=True).click()
        page.get_by_role("textbox", name="Conversation ID").fill(IDENTIFIER)
        page.get_by_role("button", name="Restore", exact=True).click()
        expect(page.locator(".chat-message.assistant")).to_have_count(1)
        print("PASS RTL/theme preferences, mobile layout, key not persisted, restore")
        page.get_by_role("button", name="Open navigation", exact=True).click()
        page.get_by_role("button", name="Delete: Renamed").click()
        page.get_by_role("button", name="Delete permanently").click()
        expect(page.get_by_text("No conversations yet")).to_be_visible()
        expect(page.locator(".chat-message.assistant")).to_have_count(0)
        print("PASS explicit deletion")
        assert not runtime_errors, runtime_errors
        browser.close()
    print("FRONTEND BROWSER E2E: PASSED (9 groups)")

if __name__ == "__main__":
    main()
