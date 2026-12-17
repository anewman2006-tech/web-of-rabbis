#!/usr/bin/env python3
"""Retire the old web-of-rabbis worker: replace the site copy with a
301 redirect to Our Mesorah, preserving path + query. Browsers carry the
#hash fragment across a redirect whose Location has no fragment, so old
shared links like .../#rashi land on the same rabbi.
Run once (re-running is safe): python3 scripts/redirect_old_worker.py
Future site deploys go ONLY to the our-mesorah worker."""
import json, sys, urllib.request, uuid
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

API = "https://api.cloudflare.com/client/v4"
WORKER = "web-of-rabbis"
CODE = """
export default {
  fetch(request) {
    const url = new URL(request.url);
    const target = 'https://our-mesorah.anewman2006.workers.dev'
      + url.pathname + url.search;
    return Response.redirect(target, 301);
  }
};
""".strip() + "\n"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        raise RuntimeError("redirect refused")

def call(method, path, body=None, headers=None):
    data = None
    hdrs = dict(headers or {})
    if body is not None and not isinstance(body, bytes):
        data = json.dumps(body).encode(); hdrs["Content-Type"] = "application/json"
    elif isinstance(body, bytes):
        data = body
    req = urllib.request.Request(API + path, data=data, method=method, headers=hdrs)
    add_surrogate_to_request(req, "custom.cloudflare", allowed_hosts=["api.cloudflare.com"])
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as r:
            return r.status, read_json_response(r)
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {"success": False}

def multipart(parts):
    boundary = "----muse" + uuid.uuid4().hex
    out = b""
    for name, filename, ctype, content in parts:
        out += f"--{boundary}\r\n".encode()
        disp = f'Content-Disposition: form-data; name="{name}"'
        if filename: disp += f'; filename="{filename}"'
        out += (disp + "\r\n").encode()
        out += f"Content-Type: {ctype}\r\n\r\n".encode()
        out += content + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return out, f"multipart/form-data; boundary={boundary}"

def main():
    st, accts = call("GET", "/accounts")
    print("accounts:", st, accts.get("success"))
    if not accts.get("success"):
        print(json.dumps(accts)[:1000]); return 1
    aid = accts["result"][0]["id"]
    metadata = {"main_module": "worker.js",
                "compatibility_date": "2026-12-14"}
    body, ctype = multipart([
        ("metadata", None, "application/json", json.dumps(metadata).encode()),
        ("worker.js", "worker.js", "application/javascript+module", CODE.encode()),
    ])
    st, dep = call("PUT", f"/accounts/{aid}/workers/scripts/{WORKER}",
                   body, {"Content-Type": ctype})
    print("deploy redirect worker:", st, dep.get("success"))
    if not dep.get("success"):
        print(json.dumps(dep)[:2000]); return 1
    print("retired worker now redirects:", WORKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
