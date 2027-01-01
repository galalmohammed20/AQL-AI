"""Real React browser checks, using only synthetic API responses."""
import argparse
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect
from scripts.verify_system_agents_browser import KEY, ID, CALL, STATUS, sse

NETWORK = {"network":"192.0.2.0/24","version":4,"network_address":"192.0.2.0",
           "prefix_length":24,"netmask":"255.255.255.0","total_addresses":256}
RESULT = {"call_id":CALL,"tool_name":"network_info","status":"success","output":NETWORK,"error":None}


def main():
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:5173")
    parser.add_argument("--browser", default=None)
    args = parser.parse_args()
    origin = urlparse(args.url)
    assert origin.scheme == "http" and origin.hostname in ("localhost", "127.0.0.1")
    def respond(route):
        req = route.request
        path = urlparse(req.url).path
        if path == "/health":
            return route.fulfill(json={"status":"ok"})
        if path == "/ready":
            return route.fulfill(json={"status":"ready"})
        if req.headers.get("authorization") != "Bearer "+KEY:
            return route.fulfill(status=401,json={"detail":"Unauthorized"})
        if path == "/api/v1/knowledge/stats":
            return route.fulfill(json={"documents":0,"chunks":0,"embeddings":0})
        if path == "/api/v1/system/status":
            return route.fulfill(json=STATUS)
        if path == "/api/v1/conversations":
            return route.fulfill(json={"items":[],"has_more":False,"last_conversation_id":None})
        if path == "/api/v1/agents/run/stream":
            assert req.post_data_json["required_tool"] == "network_info"
            done = {"request_id":ID,"status":"completed","steps":2,"tool_results":[RESULT],
                    "answer":json.dumps(NETWORK),"error":None}
            return route.fulfill(headers={"content-type":"text/event-stream"},
                                 body=sse([("started",{"request_id":ID}),("tool_result",RESULT),("done",done)]))
        return route.fulfill(status=404,json={"detail":"Not found"})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser,headless=True)
        page = browser.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("**/api/v1/**",respond)
        page.route("**/health",respond)
        page.route("**/ready",respond)
        page.goto(args.url)
        toggle=page.get_by_role("button",name="Open navigation",exact=True)
        sidebar=page.locator("#workspace-sidebar")
        expect(sidebar).to_be_hidden()
        page.keyboard.press("Tab")
        expect(page.get_by_role("link",name="Skip to content")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#workspace-main")).to_be_focused()
        toggle.click()
        dialog=page.get_by_role("dialog",name="Navigation menu")
        expect(dialog).to_be_visible()
        close=dialog.get_by_role("button",name="Close navigation")
        expect(close).to_be_focused()
        assert page.locator("#workspace-main").evaluate("(el)=>el.inert")
        page.keyboard.press("Shift+Tab")
        assert dialog.evaluate("(el)=>el.contains(document.activeElement)")
        page.keyboard.press("Tab")
        expect(close).to_be_focused()
        page.keyboard.press("Escape")
        expect(sidebar).to_be_hidden()
        expect(toggle).to_be_focused()
        print("PASS keyboard, skip link, modal focus containment and Escape")
        toggle.click()
        sidebar.get_by_role("button",name="Settings",exact=True).click()
        expect(sidebar).to_be_hidden()
        page.locator("#backend-key").fill(KEY)
        page.get_by_role("button",name="Verify key").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("API key verified")
        toggle.click()
        sidebar.get_by_role("button",name="Agents",exact=True).click()
        expect(page.locator("#workspace-main")).to_have_js_property("scrollTop",0)
        page.get_by_role("button",name="CIDR analysis",exact=False).click()
        page.once("dialog",lambda d:d.accept())
        page.get_by_role("button",name="Run agent",exact=True).click()
        expect(page.locator(".agent-result-fields dd")).to_have_count(6)
        expect(page.locator(".agent-result-fields dd").last).to_have_text("256")
        expect(page.locator(".agent-answer")).to_contain_text("Tool completed successfully.")
        expect(page.locator(".agent-result pre")).to_be_hidden()
        page.get_by_text("Raw JSON",exact=True).click()
        expect(page.locator(".agent-result pre")).to_contain_text('"total_addresses": "256"')
        print("PASS validated CIDR result, exact count and optional raw data")
        toggle.click()
        sidebar.get_by_role("button",name="Chat",exact=True).click()
        expect(page.locator(".chat-heading")).to_be_visible()
        for locale in ("en","ar"):
            if locale=="ar":
                page.get_by_role("button",name="العربية",exact=True).click()
                page.get_by_role("button",name="تغيير المظهر").click()
                expect(page.locator("html")).to_have_attribute("dir","rtl")
                expect(page.locator("html")).to_have_attribute("data-theme","light")
            for width,height in ((320,640),(390,844),(768,1024),(1440,900),(844,390)):
                page.set_viewport_size({"width":width,"height":height})
                if width<=768:
                    expect(sidebar).to_be_hidden()
                else:
                    expect(sidebar).to_be_visible()
                assert page.evaluate("""() => {
                  const c=document.querySelector('.chat-composer').getBoundingClientRect();
                  return c.bottom<=innerHeight+1 && c.top>=0 &&
                    document.querySelector('.chat-messages').clientHeight>0 &&
                    document.documentElement.scrollWidth<=innerWidth+1;
                }"""), (locale,width,height)
        assert not errors,errors
        browser.close()
    print("RESPONSIVE AND ACCESSIBILITY BROWSER CHECKS PASSED (10 viewports, 2 workflows)")

if __name__=="__main__":
    main()
