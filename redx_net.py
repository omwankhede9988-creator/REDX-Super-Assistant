import json
import ssl
import time
import urllib.error
import urllib.request

try:
    import certifi
except Exception:
    certifi = None


def build_ssl_context(verify=True):
    if not verify:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    if certifi is not None:
        try:
            ca_file = certifi.where()
            if ca_file:
                return ssl.create_default_context(cafile=ca_file)
        except Exception:
            pass
    try:
        return ssl.create_default_context()
    except Exception:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx


def post_json_with_retry(url, payload, timeout=25, max_attempts=3, ssl_ctx=None):
    try:
        ctx = ssl_ctx or build_ssl_context(verify=True)
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        per_try_timeout = max(12.0, min(35.0, float(timeout)))
        attempts = max(1, min(int(max_attempts), 3))
    except Exception:
        return None, "SOFT_NET_UNSTABLE"

    for attempt in range(attempts):
        try:
            req = urllib.request.Request(
                url,
                data=body_bytes,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "Connection": "close",
                    "User-Agent": "REDX-Pro/5.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=per_try_timeout, context=ctx) as resp:
                raw_text = resp.read().decode("utf-8", errors="replace")
                if raw_text:
                    return json.loads(raw_text), "OK"
                return None, "SOFT_NO_REPLY"
        except urllib.error.HTTPError as e:
            code = getattr(e, "code", 0)
            if code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(min(2.0, 0.8 * (attempt + 1)))
                continue
            return None, "SOFT_API_BUSY"
        except Exception:
            if attempt < attempts - 1:
                time.sleep(min(2.0, 0.8 * (attempt + 1)))
                continue

    return None, "SOFT_NET_UNSTABLE"
