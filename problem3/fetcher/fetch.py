import sys, os, json, time
from urllib import request

if len(sys.argv) != 3:
    print("Usage: fetch.py <urls_file> <shared_dir>")
    sys.exit(1)

urls_file, shared = sys.argv[1], sys.argv[2]
raw_dir = os.path.join(shared, "raw")
status_dir = os.path.join(shared, "status")
os.makedirs(raw_dir, exist_ok=True)
os.makedirs(status_dir, exist_ok=True)

responses = []
with open(urls_file) as f:
    for i, url in enumerate(f, start=1):
        url = url.strip()
        if not url: continue
        try:
            t0 = time.time()
            resp = request.urlopen(url, timeout=10)
            content = resp.read()
            ext = ".html" if "text/html" in resp.headers.get("Content-Type","") else ".txt"
            out_path = os.path.join(raw_dir, f"{i}{ext}")
            with open(out_path, "wb") as outf:
                outf.write(content)
            responses.append({
                "url": url,
                "status": resp.status,
                "bytes": len(content),
                "elapsed_ms": int((time.time()-t0)*1000)
            })
        except Exception as e:
            responses.append({"url": url, "error": str(e)})

with open(os.path.join(status_dir, "responses.json"), "w") as f:
    json.dump(responses, f, indent=2)

open(os.path.join(status_dir, "fetcher.done"), "w").close()