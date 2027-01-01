"""One-shot local operational report; never prints key or raw model output."""
import json
from pathlib import Path
import shutil
import time
import urllib.request
from scripts.aqlctl import ROOT, HTTP, local_services, healthy


def report():
    probes = []
    for service in local_services():
        start = time.monotonic()
        ready = healthy(service)
        probes.append({"service": service.name, "port": service.port, "ready": ready,
                       "probe_ms": round((time.monotonic()-start)*1000, 1)})
    usage = None
    try:
        path = Path.home()/".config/aql-ai/backend-api.key"
        if path.is_symlink() or path.stat().st_mode & 0o077:
            raise ValueError
        key = path.read_text().strip()
        if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError
        request=urllib.request.Request("http://127.0.0.1:8000/api/v1/system/status",
                                       headers={"Authorization": "Bearer "+key})
        with HTTP.open(request, timeout=3) as response:
            body=response.read(65537)
            if len(body)>65536:
                raise ValueError
            data=json.loads(body)
        fields=("requests","known_input_tokens","known_output_tokens","unknown_usage_requests")
        models=data["models"]
        if not isinstance(models,list) or len(models)>100:
            raise ValueError
        for model in models:
            if not all(type(model.get(field)) is int and model[field]>=0 for field in fields):
                raise ValueError
        usage={field:sum(model[field] for model in models) for field in fields}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return {"services": probes, "disk_free_bytes": shutil.disk_usage(ROOT).free,
            "runtime_usage": usage, "authenticated_metadata": usage is not None}


if __name__ == "__main__":
    result=report()
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if all(p["ready"] for p in result["services"]) and result["authenticated_metadata"] else 1)
