"""Optional Playwright browser regression with intercepted synthetic API, no real database mutations."""
import argparse
import json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

KEY = "synthetic-browser-memory-key"
ID = "02b66802-4d64-4cee-a9f1-de7559c8c453"
MID = "12b66802-4d64-4cee-a9f1-de7559c8c453"
STAMP = "2026-12-31T10:00:00Z"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:5173")
    parser.add_argument("--browser", default=None)
    args = parser.parse_args()
    assert urlparse(args.url).hostname in ("127.0.0.1", "localhost")
    state = {"row": None, "writes": 0, "streams": 0}

    def intercept(route):
        request = route.request
        parsed = urlparse(request.url)
        path = parsed.path
        if request.headers.get("authorization") != "Bearer " + KEY:
            return route.fulfill(status=401, json={"detail": "Unauthorized"})
        if path == "/api/v1/knowledge/stats":
            return route.fulfill(json={"documents": 0, "chunks": 0, "embeddings": 0})
        if path == "/api/v1/memories" and request.method == "GET":
            return route.fulfill(json=[state["row"]] if state["row"] else [])
        if path == "/api/v1/memories" and request.method == "POST":
            payload = request.post_data_json
            assert payload["confirmed"] is True and payload["kind"] == "preference"
            state["writes"] += 1
            state["row"] = {"memory_id": MID, "content": payload["content"], "kind": payload["kind"],
                            "created_at": STAMP, "updated_at": STAMP, "source_conversation_id": None}
            return route.fulfill(status=201, json=state["row"])
        if path == "/api/v1/memories/search":
            assert request.post_data_json["query"] == "Python"
            return route.fulfill(json=[{"memory":state["row"],"score":1}] if state["row"] else [])
        if path == "/api/v1/memories/" + MID and request.method == "PATCH":
            payload = request.post_data_json
            assert payload["confirmed"] is True
            state["writes"] += 1
            state["row"].update(content=payload["content"],kind=payload["kind"])
            return route.fulfill(json=state["row"])
        if path == "/api/v1/memories/" + MID and request.method == "DELETE":
            assert request.post_data_json == {"confirmed":True}
            state["writes"] += 1
            state["row"] = None
            return route.fulfill(status=204)
        if path == "/api/v1/conversations":
            if request.method == "GET":
                return route.fulfill(json={"items":[],"has_more":False,"last_conversation_id":None})
            return route.fulfill(status=201,json={"conversation_id":ID,"messages":[]})
        if path == "/api/v1/chat/stream":
            payload = request.post_data_json
            assert payload["use_memory"] is True and payload["use_rag"] is False
            assert payload["mode"] == "local" and payload["allow_cloud"] is False
            state["streams"] += 1
            body = "event: delta\ndata: "+json.dumps({"text":"You prefer Python."})+"\n\n"
            body += "event: done\ndata: "+json.dumps({"conversation_id":ID})+"\n\n"
            return route.fulfill(status=200,headers={"content-type":"text/event-stream"},body=body)
        return route.fulfill(status=404,json={"detail":"Not found"})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser, headless=True)
        page = browser.new_page(viewport={"width":1440,"height":900})
        errors = []
        page.on("pageerror",lambda error: errors.append(str(error)))
        page.route("**/api/v1/**",intercept)
        page.goto(args.url)
        nav = page.locator("#workspace-sidebar")
        nav.get_by_role("button",name="Settings",exact=True).click()
        page.locator("#backend-key").fill(KEY)
        page.get_by_role("button",name="Verify key").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("API key verified")
        nav.get_by_role("button",name="Memory",exact=True).click()
        expect(page.get_by_text("No memories found.")).to_be_visible()
        page.get_by_label("Type",exact=True).select_option("preference")
        page.get_by_label("Content",exact=True).fill("I prefer Python.")
        save = page.get_by_role("button",name="Save memory",exact=True)
        expect(save).to_be_disabled()
        confirm = page.get_by_role("checkbox")
        confirm.check()
        page.get_by_label("Content",exact=True).fill("I prefer Python for networking.")
        expect(save).to_be_disabled()
        assert state["writes"] == 0
        confirm.check()
        save.click()
        expect(page.locator(".memory-record > p")).to_have_text("I prefer Python for networking.")
        page.get_by_role("button",name="Edit",exact=True).click()
        page.get_by_label("Content",exact=True).fill("I prefer Python for automation.")
        expect(page.get_by_role("button",name="Save changes")).to_be_disabled()
        confirm.check()
        page.get_by_role("button",name="Save changes").click()
        expect(page.locator(".memory-record > p")).to_have_text("I prefer Python for automation.")
        page.get_by_label("Search query").fill("Python")
        page.get_by_role("button",name="Search",exact=True).click()
        expect(page.get_by_role("heading",name="Search results (1)")).to_be_visible()
        page.get_by_role("button",name="Ask with memory").click()
        memory = page.get_by_role("button",name="Use local memory",exact=True)
        rag = page.get_by_role("button",name="Use local knowledge",exact=True)
        expect(memory).to_have_attribute("aria-pressed","true")
        rag.click()
        expect(memory).to_have_attribute("aria-pressed","false")
        memory.click()
        expect(rag).to_have_attribute("aria-pressed","false")
        page.get_by_role("button",name="Send",exact=True).click()
        expect(page.locator(".chat-message.assistant")).to_contain_text("You prefer Python.")
        assert state["streams"]==1
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        page.get_by_role("button",name="Open navigation",exact=True).click()
        nav.get_by_role("button",name="Memory",exact=True).click()
        page.get_by_role("button",name="Delete",exact=True).click()
        page.get_by_role("button",name="Cancel",exact=True).click()
        assert state["writes"]==2
        page.get_by_role("button",name="Delete",exact=True).click()
        page.get_by_role("button",name="Confirm deletion",exact=True).click()
        expect(page.get_by_text("No memories found.")).to_be_visible()
        assert state["writes"]==3
        assert not errors,errors
        browser.close()
    print("MEMORY BROWSER CHECKS PASSED")


if __name__ == "__main__":
    main()
