import json
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    import certifi
except Exception:
    certifi = None

DNS_OVER_HTTPS_URLS = [
    "https://dns.google/resolve",
    "https://cloudflare-dns.com/dns-query",
]


def build_ssl_context():
    if certifi is not None:
        try:
            ca_file = certifi.where()
            if ca_file and len(ca_file) > 0:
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


def _doh_resolve_ipv4(host, timeout=5.0):
    ips = []
    for base_url in DNS_OVER_HTTPS_URLS:
        try:
            q = urllib.parse.urlencode({"name": host, "type": "A"})
            req = urllib.request.Request(
                f"{base_url}?{q}",
                headers={"Accept": "application/dns-json", "User-Agent": "REDX/2.1"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            for ans in data.get("Answer") or []:
                if ans.get("type") == 1 and ans.get("data"):
                    ip = str(ans["data"]).strip()
                    if ip and ip not in ips:
                        ips.append(ip)
            if ips:
                return ips
        except Exception:
            continue
    return ips


def resolve_host_ips(host="generativelanguage.googleapis.com", port=443, timeout=5.0):
    ips = []
    prev_timeout = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(timeout)
        for family in (socket.AF_INET, socket.AF_UNSPEC):
            try:
                infos = socket.getaddrinfo(host, port, family, socket.SOCK_STREAM)
                for item in infos:
                    sockaddr = item[4]
                    if sockaddr and sockaddr[0]:
                        ip = sockaddr[0]
                        if ip not in ips:
                            ips.append(ip)
            except Exception:
                continue
    finally:
        socket.setdefaulttimeout(prev_timeout)

    if not ips:
        ips = _doh_resolve_ipv4(host, timeout=timeout)
    return ips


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
                "User-Agent": "REDX-Online-Client/2.1",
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
            short_detail = f"{type(e).__name__}: {e}"[:120]
            if is_retryable_net_error(e):
                last_err = f"NET_RETRY_EXHAUSTED ({short_detail})"
                if attempt < max_attempts - 1:
                    resolve_host_ips(timeout=4.0)
                    time.sleep(min(6.0, 1.5 * (attempt + 1)))
                    continue
                return None, last_err
            last_err = f"NET_ERR ({short_detail})"
            if attempt < max_attempts - 1:
                time.sleep(1.5)
                continue
            return None, last_err

    return None, last_err
