"""Browser UI checks with synthetic responses; does not touch real data."""
import argparse
import base64
import json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

KEY="synthetic-browser-knowledge-key"
ID="02b66802-4d64-4cee-a9f1-de7559c8c453"
DOC="a"*64
CHUNK="b"*64
TEXT="DNS resolves names."
ROW={"document_id":DOC,"source":"uploads/dns.txt","title":"dns","media_type":"text/plain",
     "sha256":"c"*64,"size_bytes":len(TEXT.encode()),"character_count":len(TEXT),"chunk_count":1,
     "created_at":"2026-12-31T10:00:00Z","schema_version":1}
CITATION={"label":"S1","document_id":DOC,"chunk_id":CHUNK,"source":ROW["source"],"start":0,"end":len(TEXT)}
METADATA={"rag_status":"cited","citations":[CITATION]}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--url",default="http://127.0.0.1:5173")
    parser.add_argument("--browser",default=None)
    args=parser.parse_args()
    assert urlparse(args.url).hostname in ("127.0.0.1","localhost")
    state={"uploaded":False,"history":[]}

    def route_request(route):
        request=route.request
        path=urlparse(request.url).path
        if request.headers.get("authorization")!="Bearer "+KEY:
            return route.fulfill(status=401,json={"detail":"Unauthorized"})
        count=int(state["uploaded"])
        if path=="/api/v1/knowledge/stats":
            return route.fulfill(json={"documents":count,"chunks":count,"embeddings":count})
        if path=="/api/v1/knowledge/documents/upload":
            payload=request.post_data_json
            assert payload["confirmed"] is True and payload["filename"]=="dns.txt"
            assert base64.b64decode(payload["content_base64"]).decode()==TEXT
            state["uploaded"]=True
            return route.fulfill(status=201,json=ROW)
        if path=="/api/v1/knowledge/documents":
            return route.fulfill(json=[ROW] if count else [])
        if path=="/api/v1/knowledge/search":
            assert request.post_data_json["query"]=="DNS"
            return route.fulfill(json=[{k:v for k,v in CITATION.items() if k!="label"}|{"text":TEXT,"score":0.9,"method":"reranked","index":0}] if count else [])
        if path==f"/api/v1/knowledge/documents/{DOC}/chunks/{CHUNK}":
            return route.fulfill(json={k:v for k,v in CITATION.items() if k!="label"}|{"text":TEXT}) if count else route.fulfill(status=404,json={"detail":"Source not found"})
        if path==f"/api/v1/knowledge/documents/{DOC}" and request.method=="DELETE":
            assert request.post_data_json=={"confirmed":True}
            state["uploaded"]=False
            return route.fulfill(status=204)
        if path=="/api/v1/conversations":
            if request.method=="GET":
                return route.fulfill(json={"items":[],"has_more":False,"last_conversation_id":None})
            return route.fulfill(status=201,json={"conversation_id":ID,"messages":[]})
        if path=="/api/v1/chat/stream":
            assert request.post_data_json["use_rag"] is True
            assert request.post_data_json["mode"]=="local"
            assert request.post_data_json["allow_cloud"] is False
            reply="DNS resolves names [S1]."
            state["history"]=[{"role":"user","content":request.post_data_json["message"]},{"role":"assistant","content":reply,**METADATA}]
            events=[("delta",{"text":reply,"provisional":True}),("citations",METADATA),("done",{"conversation_id":ID})]
            body="".join("event: "+kind+"\ndata: "+json.dumps(data)+"\n\n" for kind,data in events)
            return route.fulfill(status=200,headers={"content-type":"text/event-stream"},body=body)
        if path in (f"/api/v1/conversations/{ID}",f"/api/v1/conversations/{ID}/open"):
            return route.fulfill(json={"conversation_id":ID,"messages":state["history"]})
        return route.fulfill(status=404,json={"detail":"Not found"})

    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser,headless=True)
        page=browser.new_page(viewport={"width":1440,"height":900})
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("**/api/v1/**",route_request)
        page.goto(args.url)
        page.locator("#workspace-sidebar").get_by_role("button",name="Settings",exact=True).click()
        page.locator("#backend-key").fill(KEY)
        page.get_by_role("button",name="Verify key").click()
        expect(page.locator(".connection-panel [role=status]")).to_contain_text("API key verified")
        page.locator("#workspace-sidebar").get_by_role("button",name="Knowledge",exact=True).click()
        page.locator("input[type=file]").set_input_files({"name":"dns.txt","mimeType":"text/plain","buffer":TEXT.encode()})
        page.get_by_role("button",name="Add to knowledge base").click()
        expect(page.locator(".knowledge-doc-info strong")).to_have_text("dns")
        page.get_by_role("textbox",name="Knowledge search").fill("DNS")
        page.locator(".knowledge-search").get_by_role("button",name="Search",exact=True).click()
        expect(page.locator(".knowledge-hit p")).to_have_text(TEXT)
        page.get_by_role("button",name="Ask with knowledge").click()
        expect(page.get_by_role("button",name="Use local knowledge")).to_have_attribute("aria-pressed","true")
        page.get_by_role("button",name="Send",exact=True).click()
        expect(page.locator(".citation-chip")).to_be_visible()
        page.locator(".citation-chip").click()
        expect(page.locator(".citation-preview p")).to_have_text(TEXT)
        print("PASS knowledge upload, search, RAG and source preview")
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        assert page.evaluate("document.querySelector('.chat-composer').getBoundingClientRect().bottom <= innerHeight+1")
        page.get_by_role("button",name="Open navigation",exact=True).click()
        page.locator("#workspace-sidebar").get_by_role("button",name="Knowledge",exact=True).click()
        page.get_by_role("button",name="Remove: dns").click()
        page.get_by_role("button",name="Cancel",exact=True).click()
        expect(page.locator(".knowledge-doc-info strong")).to_have_text("dns")
        page.get_by_role("button",name="Remove: dns").click()
        page.get_by_role("button",name="Confirm removal").click()
        expect(page.get_by_text("No documents on this page.")).to_be_visible()
        assert not errors,errors
        browser.close()
    print("KNOWLEDGE BROWSER CHECKS PASSED")

if __name__=="__main__":
    main()
