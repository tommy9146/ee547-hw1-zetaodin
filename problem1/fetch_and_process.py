#!/usr/bin/env python3
import sys, os, json, re, time
from datetime import datetime, timezone
from urllib import request, error

def utc_now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

WORD_RE = re.compile(r"[A-Za-z0-9]+", re.ASCII)

def count_words_if_text(content_bytes, content_type):
    if content_type and "text" in content_type.lower():
        charset = "utf-8"
        m = re.search(r"charset=([\w\-]+)", content_type, re.IGNORECASE)
        if m:
            charset = m.group(1)
        text = content_bytes.decode(charset, errors="replace")
        return len(WORD_RE.findall(text))
    return None

def main():
    if len(sys.argv) != 3:
        print("Usage: python fetch_and_process.py <input_file> <output_dir>", file=sys.stderr)
        sys.exit(2)

    in_file, out_dir = sys.argv[1], sys.argv[2]
    if not os.path.isfile(in_file):
        print(f"Error: Input file {in_file} does not exist", file=sys.stderr)
        sys.exit(1)

    os.makedirs(out_dir, exist_ok=True)
    errors_path = os.path.join(out_dir, "errors.log")
    responses_path = os.path.join(out_dir, "responses.json")
    summary_path = os.path.join(out_dir, "summary.json")

    with open(in_file, "r", encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip()]

    processing_start = utc_now_iso()
    results = []
    status_dist = {}
    total_bytes = 0
    times_ms = []
    error_lines = []

    for url in urls:
        started = time.perf_counter()
        ts_now = utc_now_iso()

        status_code = None
        content_len = 0
        word_count = None
        err_msg = None

        try:
            req = request.Request(url, method="GET")
            with request.urlopen(req, timeout=10) as resp:
                status_code = resp.getcode()
                ctype = resp.headers.get("Content-Type", "")
                body = resp.read()
                content_len = len(body)
                word_count = count_words_if_text(body, ctype)
        except error.HTTPError as e:
            status_code = e.code
            ctype = e.headers.get("Content-Type", "") if e.headers else ""
            body = e.read() if hasattr(e, "read") else b""
            content_len = len(body)
            word_count = count_words_if_text(body, ctype)
        except Exception as ex:
            err_msg = str(ex)

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        times_ms.append(elapsed_ms)

        if status_code is not None:
            key = str(status_code)
            status_dist[key] = status_dist.get(key, 0) + 1
            total_bytes += content_len

        if err_msg:
            error_lines.append(f"[{utc_now_iso()}] [{url}]: {err_msg}")

        results.append({
            "url": url,
            "status_code": status_code,
            "response_time_ms": elapsed_ms,
            "content_length": content_len,
            "word_count": word_count,
            "timestamp": ts_now,
            "error": err_msg
        })

    processing_end = utc_now_iso()

    with open(responses_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    with open(errors_path, "w", encoding="utf-8") as f:
        for line in error_lines:
            f.write(line + "\n")

    successful = sum(1 for r in results if r["error"] is None)
    failed = len(error_lines)
    avg_time = (sum(times_ms)/len(times_ms)) if times_ms else 0.0

    summary = {
        "total_urls": len(urls),
        "successful_requests": successful,
        "failed_requests": failed,
        "average_response_time_ms": avg_time,
        "total_bytes_downloaded": total_bytes,
        "status_code_distribution": status_dist,
        "processing_start": processing_start,
        "processing_end": processing_end
    }
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

if __name__ == "__main__":
    main()
