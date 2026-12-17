import json
import ssl
import time
import urllib.error
import urllib.request


def build_ssl_context(verify=True):
    if not verify:
        try:
            return ssl._create_unverified_context()
        except Exception:
            return None
    try:
        return ssl.create_default_context()
    except Exception:
        try:
            return ssl._create_unverified_context()
        except Exception:
            return None


def post_json_with_retry(url, payload, timeout=45, max_attempts=3, ssl_ctx=None, extra_headers=None):
    target_url = str(url or "").strip()
    if not target_url or not target_url.lower().startswith(("http://", "https://")):
        return None, "INVALID_URL"

    try:
        attempts = max(1, min(6, int(max_attempts or 3)))
    except Exception:
        attempts = 3

    try:
        req_timeout = max(3.0, min(180.0, float(timeout or 45)))
    except Exception:
        req_timeout = 45.0

    ctx = ssl_ctx if ssl_ctx is not None else build_ssl_context(verify=True)
    try:
        body = json.dumps(payload if isinstance(payload, dict) else {}, ensure_ascii=False).encode("utf-8")
    except Exception as exc:
        return None, f"PAYLOAD_ENCODE_ERROR:{exc}"

    last_status = "SOFT_NET_UNSTABLE"

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "application/json",
        "User-Agent": "REDX/5.0",
        "Connection": "close",
    }
    if isinstance(extra_headers, dict):
        for k, v in extra_headers.items():
            if k and v is not None:
                headers[str(k)] = str(v)

    for attempt in range(attempts):
        try:
            req = urllib.request.Request(
                target_url,
                data=body,
                headers=headers,
                method="POST",
            )
            urlopen_kwargs = {"timeout": req_timeout}
            if ctx is not None:
                urlopen_kwargs["context"] = ctx

            with urllib.request.urlopen(req, **urlopen_kwargs) as resp:
                raw_bytes = resp.read()
                raw = raw_bytes.decode("utf-8", errors="replace").strip() if raw_bytes else ""
                if not raw:
                    if attempt < attempts - 1:
                        time.sleep(0.8 * (attempt + 1))
                        continue
                    return None, "SOFT_NO_REPLY"
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed, "OK"
                return None, "SOFT_NO_REPLY"

        except urllib.error.HTTPError as e:
            code = getattr(e, "code", 0) or 0
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace").strip()[:300]
            except Exception:
                err_body = ""
            last_status = f"HTTP_{code}:{err_body}" if err_body else f"HTTP_{code}"
            if code in (408, 429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            return None, last_status

        except urllib.error.URLError as e:
            reason = str(getattr(e, "reason", e) or "URLError").strip()
            last_status = f"SOFT_NET_UNSTABLE:{reason}" if reason else "SOFT_NET_UNSTABLE"
            if attempt < attempts - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            return None, last_status

        except Exception as e:
            err_text = str(e).strip()
            last_status = f"SOFT_NET_UNSTABLE:{err_text}" if err_text else "SOFT_NET_UNSTABLE"
            if attempt < attempts - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            return None, last_status

    return None, last_status
