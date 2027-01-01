"""Live TypeScript -> temporary API; cloud always mocked, never uses external services."""
import argparse
import json
import os
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import httpx
import uvicorn

from backend.app.api.app import create_app
from backend.app.core.schemas import Message
from backend.app.llm.echo import EchoProvider
from backend.app.llm.cloud_config import CloudProviderConfig
from backend.app.memory.runtime import build_persistent_container
from backend.app.routing.offline import ConnectivityState
from backend.app.routing.runtime import build_cloud_binding


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--real", action="store_true", help="Use real local llama.cpp; cloud remains mocked")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    cloud_calls = []

    def cloud_handler(request):
        cloud_calls.append(json.loads(request.content))
        return httpx.Response(200, json={"choices":[{"finish_reason":"stop","message":{
            "role":"assistant","content":"Synthetic public answer"}}],
            "usage":{"prompt_tokens":10,"completion_tokens":5}})

    def echo_reply(_self, messages):
        if "You must call add_numbers" in messages[0].content:
            return Message("assistant",'{"tool_name":"add_numbers","arguments":{"a":17,"b":26}}')
        if "You must call network_info" in messages[0].content:
            return Message("assistant",'{"tool_name":"network_info","arguments":{"network":"192.0.2.20/24"}}')
        return Message("assistant","OK")

    print("Local provider:", "llama_cpp" if args.real else "Echo with controlled tool calls", flush=True)
    print("Cloud: in-process mock transport; no external requests", flush=True)
    with tempfile.TemporaryDirectory(prefix="aql-system-agents-") as directory:
        temp=Path(directory)
        key=secrets.token_urlsafe(32)
        binding=build_cloud_binding(
            CloudProviderConfig(provider_id="mock",model_name="test-cloud-model",base_url="https://example.com/v1"),
            model_id="cloud-test",context_window=8192,api_key="synthetic-cloud-key",
            transport=httpx.MockTransport(cloud_handler),
        )
        app=create_app(container_factory=lambda:build_persistent_container(
            database_path=temp/"memory.sqlite3",knowledge_root=temp/"documents",
            knowledge_database_path=temp/"knowledge.sqlite3",
            provider_name="llama_cpp" if args.real else "echo",
            cloud_bindings=(binding,),connectivity=ConnectivityState.ONLINE,
        ),api_key=key)
        sock=socket.socket()
        sock.bind(("127.0.0.1",0))
        sock.listen(128)
        origin=f"http://127.0.0.1:{sock.getsockname()[1]}"
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                try:
                    with httpx.Client(trust_env=False,timeout=1) as client:
                        if client.get(origin+"/health").status_code==200:
                            break
                except httpx.HTTPError:
                    pass
                time.sleep(0.05)
            else:
                raise RuntimeError("Temporary backend did not start")
            with (nullcontext() if args.real else patch.object(EchoProvider,"generate",autospec=True,side_effect=echo_reply)):
                subprocess.run(["node","tests/live_system_agents.mjs"],cwd=root/"frontend",
                    env={**os.environ,"AQL_TEST_ORIGIN":origin,"AQL_TEST_KEY":key},timeout=300,check=True)
            assert len(cloud_calls)==1
            assert [m["role"] for m in cloud_calls[0]["messages"]]==["system","user"]
            assert cloud_calls[0]["messages"][-1]["content"]=="Explain DNS publicly."
            print("Mock cloud received exactly one public prompt and no history.")
        finally:
            server.should_exit=True
            thread.join(timeout=10)
            sock.close()
            if thread.is_alive():
                raise RuntimeError("Temporary backend did not shut down")
    print("Temporary databases removed")


if __name__=="__main__":
    main()
