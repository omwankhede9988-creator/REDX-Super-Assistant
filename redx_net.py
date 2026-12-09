import json
import socket
import ssl
import time
import urllib.error
import urllib.request

try:
    import certifi
except Exception:
    certifi = None


def build_ssl_context():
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


def is_retryable_net_error(err):
    msg = str(err or "").lower()
    errno_val = getattr(err, "errno", None)
    win_err = getattr(err, "winerror", None)
    return (
        isinstance(
            err,
            (
                ConnectionAbortedError,
                ConnectionResetError,
                BrokenPipeError,
                TimeoutError,
                socket.timeout,
                socket.gaierror,
                OSError,
            ),
        )
        or errno_val in (7, 103, 104, 110, 111, 113, 32)
        or win_err in (10053, 10054)
        or "errno 7" in msg
        or "no address associated with hostname" in msg
        or "name or service not known" in msg
        or "temporary failure in name resolution" in msg
        or "timed out" in msg
        or "connection abort" in msg
        or "connection reset" in msg
        or "broken pipe" in msg
        or "network is unreachable" in msg
    )


def can_resolve_host(host="generativelanguage.googleapis.com", port=443, timeout=6.0):
    prev_timeout = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(timeout)
        info = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
        return bool(info)
    except Exception:
        return False
    finally:
        socket.setdefaulttimeout(prev_timeout)


def post_json_with_retry(url, payload, timeout=55, max_attempts=4, ssl_ctx=None):
    ctx = ssl_ctx or build_ssl_context()
    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last_err = "UNKNOWN_ERR"

    for attempt in range(max_attempts):
        req = urllib.request.Request(
            url,
            data=body_bytes,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Connection": "close",
                "User-Agent": "REDX-Online-Client/2.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                raw_text = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw_text), "OK"
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")[:180]
            except Exception:
                pass
            last_err = f"HTTP_{e.code}: {err_body}"
            if e.code in (429, 500, 502, 503, 504) and attempt < max_attempts - 1:
                time.sleep(min(6.0, 1.4 * (attempt + 1)))
                continue
            return None, last_err
        except Exception as e:
            if is_retryable_net_error(e):
                last_err = f"NET_RETRY_EXHAUSTED: {type(e).__name__}: {e}"
                # कमज़ोर 3G/4G या DNS अटकाव में थोड़ा रुककर दोबारा कोशिश
                if attempt < max_attempts - 1:
                    can_resolve_host(timeout=5.0)
                    time.sleep(min(6.0, 1.5 * (attempt + 1)))
                    continue
                return None, last_err
            last_err = f"NET_ERR: {type(e).__name__}: {e}"
            if attempt < max_attempts - 1:
                time.sleep(1.5)
                continue
            return None, last_err

    return None, last_err

