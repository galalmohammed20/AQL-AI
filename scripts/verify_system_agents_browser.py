"""Optional isolated browser checks using synthetic API responses; no real cloud or DB writes."""
import argparse
import json
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect

KEY = "synthetic-agent-browser-key"
ID = "02b66802-4d64-4cee-a9f1-de7559c8c453"
CALL = "12b66802-4d64-4cee-a9f1-de7559c8c453"
MODEL = {"model_id":"echo-dev","provider":"echo","model_name":"echo","location":"local","enabled":True,
         "context_window":2048,"max_output_tokens":256,"capabilities":["text_generation","streaming"],
         "health":"unknown","requests":0,"known_input_tokens":0,"known_output_tokens":0,"unknown_usage_requests":0}
STATUS = {"models":[MODEL,{**MODEL,"model_id":"cloud-test","provider":"mock","model_name":"synthetic cloud","location":"cloud"}],
          "connectivity":"online","memory_available":True,"knowledge_available":True,
          "agent_isolation":"process","cloud_streaming":False}
RESULT = {"call_id":CALL,"tool_name":"add_numbers","status":"success","output":{"result":43},"error":None}
DONE = {"request_id":ID,"status":"completed","steps":2,"tool_results":[RESULT],"answer":"Result: 43","error":None}


def sse(events):
    return "".join("event: "+name+"\ndata: "+json.dumps(data)+"\n\n" for name,data in events)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:5173")
    parser.add_argument("--browser",default=None)
    args=parser.parse_args()
    assert urlparse(args.url).hostname in ("127.0.0.1","localhost")
    counts={"agent":0,"cloud":0}

    def route_request(route):
        request=route.request
        path=urlparse(request.url).path
        if path=="/health":
            assert "authorization" not in request.headers
            return route.fulfill(json={"status":"ok"})
        if path=="/ready":
            assert "authorization" not in request.headers
            return route.fulfill(json={"status":"ready"})
        if request.headers.get("authorization")!="Bearer "+KEY:
            return route.fulfill(status=401,json={"detail":"Unauthorized"})
        if path=="/api/v1/knowledge/stats":
            return route.fulfill(json={"documents":0,"chunks":0,"embeddings":0})
        if path=="/api/v1/system/status":
            return route.fulfill(json=STATUS)
        if path=="/api/v1/conversations":
            return route.fulfill(json={"items":[],"has_more":False,"last_conversation_id":None})
        if path=="/api/v1/agents/run/stream":
            counts["agent"]+=1
            payload=request.post_data_json
            assert payload["required_tool"]=="add_numbers" and not payload["use_memory"] and not payload["use_rag"]
            return route.fulfill(headers={"content-type":"text/event-stream"},body=sse([("started",{"request_id":ID}),("tool_result",RESULT),("done",DONE)]))
        if path=="/api/v1/chat":
            counts["cloud"]+=1
            payload=request.post_data_json
            assert payload["mode"]=="cloud" and payload["allow_cloud"] is True and payload["conversation_id"] is None
            assert not payload["use_memory"] and not payload["use_rag"] and payload["data_classification"]=="public"
            return route.fulfill(headers={"x-aql-location":"cloud","x-aql-model":"cloud-test","x-aql-provider":"mock"},json={"conversation_id":ID,"reply":"Synthetic public answer"})
        return route.fulfill(status=404,json={"detail":"Not found"})

    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser,headless=True)
        page=browser.new_page(viewport={"width":1440,"height":900})
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("**/api/v1/**",route_request)
        page.route("**/health",route_request)
        page.route("**/ready",route_request)
        page.goto(args.url)
        nav=page.locator("#workspace-sidebar")
        nav.get_by_role("button",name="Settings",exact=True).click()
        page.locator("#backend-key").fill(KEY)
        page.get_by_role("button",name="Verify key").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("API key verified")
        expect(page.get_by_text("synthetic cloud",exact=True)).to_be_visible()
        page.get_by_role("button",name="Run checks").click()
        expect(page.locator(".system-cards strong").first).to_have_text("Ready")
        nav.get_by_role("button",name="Agents",exact=True).click()
        page.get_by_role("button",name="Calculator",exact=False).click()
        expect(page.get_by_label("Private context")).to_be_disabled()
        page.once("dialog",lambda d:d.dismiss())
        page.get_by_role("button",name="Run agent",exact=True).click()
        assert counts["agent"]==0
        page.once("dialog",lambda d:d.accept())
        page.get_by_role("button",name="Run agent",exact=True).click()
        expect(page.locator(".agent-answer")).to_contain_text("Result: 43")
        assert counts["agent"]==1
        nav.get_by_role("button",name="Security",exact=True).click()
        expect(page.get_by_text("Database encryption at rest")).to_be_visible()
        nav.get_by_role("button",name="Chat",exact=True).click()
        mode=page.get_by_label("Routing mode")
        mode.select_option("cloud")
        page.get_by_role("button",name="Use local memory",exact=True).click()
        expect(mode).to_have_value("local")
        page.get_by_role("button",name="Use local memory",exact=True).click()
        mode.select_option("cloud")
        page.get_by_role("textbox",name="Message",exact=True).fill("Explain DNS publicly.")
        page.once("dialog",lambda d:d.dismiss())
        page.get_by_role("button",name="Send",exact=True).click()
        assert counts["cloud"]==0
        page.once("dialog",lambda d:d.accept())
        page.get_by_role("button",name="Send",exact=True).click()
        expect(page.locator(".chat-message.assistant")).to_contain_text("Synthetic public answer")
        expect(mode).to_have_value("local")
        expect(mode.locator("option[value=cloud]")).to_be_disabled()
        assert counts["cloud"]==1
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        assert not errors,errors
        browser.close()
    print("SYSTEM AND AGENTS BROWSER CHECKS PASSED")


if __name__=="__main__":
    main()
