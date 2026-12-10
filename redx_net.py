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


def _extract_http_error_detail(err_obj):
    code = getattr(err_obj, "code", 0) or 0
    reason = ""
    try:
        raw_err = err_obj.read().decode("utf-8", errors="replace").strip()
        if raw_err:
            parsed = json.loads(raw_err)
            if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
                e_info = parsed["error"]
                st = str(e_info.get("status") or "").strip()
                msg = str(e_info.get("message") or "").strip()
                if st and msg:
                    reason = f"{st}: {msg[:80]}"
                else:
                    reason = st or msg
            else:
                reason = raw_err[:140]
    except Exception:
        pass
    if not reason:
        reason = str(getattr(err_obj, "reason", "") or "HTTP Error").strip()
    reason = " ".join(reason.split())[:130]
    return f"HTTP_{code}:{reason}"


def post_json_with_retry(url, payload, timeout=25, max_attempts=3, ssl_ctx=None):
    try:
        ctx = ssl_ctx or build_ssl_context(verify=True)
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        per_try_timeout = max(12.0, min(35.0, float(timeout)))
        attempts = max(1, min(int(max_attempts), 3))
    except Exception:
        return None, "SOFT_NET_UNSTABLE"

    last_status = "SOFT_NET_UNSTABLE"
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
            last_status = _extract_http_error_detail(e)
            if code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(min(2.0, 0.8 * (attempt + 1)))
                continue
            return None, last_status
        except Exception as e:
            err_txt = " ".join(str(e).split())[:90]
            last_status = f"NET_ERR:{err_txt}" if err_txt else "SOFT_NET_UNSTABLE"
            if attempt < attempts - 1:
                time.sleep(min(2.0, 0.8 * (attempt + 1)))
                continue

    return None, last_status
