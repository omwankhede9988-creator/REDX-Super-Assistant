import json
import ssl
import time
import urllib.error
import urllib.request


def build_ssl_context(verify=True):
    if not verify:
        try:
            ctx = ssl._create_unverified_context()
            return ctx
        except Exception:
            return None
    try:
        ctx = ssl.create_default_context()
        return ctx
    except Exception:
        try:
            return ssl._create_unverified_context()
        except Exception:
            return None


def post_json_with_retry(url, payload, timeout=45, max_attempts=2, ssl_ctx=None):
    attempts = max(1, int(max_attempts or 1))
    ctx = ssl_ctx if ssl_ctx is not None else build_ssl_context(verify=True)
    body = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
    last_status = "SOFT_NET_UNSTABLE"

    for attempt in range(attempts):
        try:
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "User-Agent": "REDX-Pro/5.0",
                    "Connection": "close",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                if not raw:
                    return None, "SOFT_NO_REPLY"
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed, "OK"
                return None, "SOFT_NO_REPLY"

        except urllib.error.HTTPError as e:
            code = getattr(e, "code", 0) or 0
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                err_body = ""
            last_status = f"HTTP_{code}:{err_body}" if err_body else f"HTTP_{code}"
            if code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            return None, last_status

        except urllib.error.URLError as e:
            reason = str(getattr(e, "reason", e) or "URLError")
            last_status = reason
            if attempt < attempts - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            return None, last_status

        except Exception as e:
            last_status = str(e) or "SOFT_NET_UNSTABLE"
            if attempt < attempts - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            return None, last_status

    return None, last_status
