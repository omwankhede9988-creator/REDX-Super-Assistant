import http.client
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

DNS_OVER_HTTPS_TARGETS = [
    ("8.8.8.8", "dns.google"),
    ("8.8.4.4", "dns.google"),
    ("1.1.1.1", "cloudflare-dns.com"),
    ("1.0.0.1", "cloudflare-dns.com"),
]

KNOWN_HOST_IPS = {
    "generativelanguage.googleapis.com": [
        "142.250.190.74",
        "142.250.190.106",
        "172.217.166.202",
    ],
    "dns.google": ["8.8.8.8", "8.8.4.4"],
    "cloudflare-dns.com": ["1.1.1.1", "1.0.0.1"],
}


def build_ssl_context(verify=True):
    if not verify:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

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


def _raw_tls_request(ip, sni_host, method, path_and_query, headers, body_bytes=b"", timeout=8.0):
    raw_sock = socket.create_connection((ip, 443), timeout=timeout)
    raw_sock.settimeout(timeout)
    tls_sock = None
    try:
        tls_ctx = build_ssl_context(verify=False)
        tls_sock = tls_ctx.wrap_socket(raw_sock, server_hostname=sni_host)
        tls_sock.settimeout(timeout)

        hdr_lines = [f"{method} {path_and_query} HTTP/1.1"]
        for k, v in headers.items():
            hdr_lines.append(f"{k}: {v}")
        hdr_lines.append("Connection: close")
        raw_req = ("\r\n".join(hdr_lines) + "\r\n\r\n").encode("utf-8") + (body_bytes or b"")
        tls_sock.sendall(raw_req)

        chunks = []
        while True:
            data = tls_sock.recv(16384)
            if not data:
                break
            chunks.append(data)

        full_bytes = b"".join(chunks)
        sep = b"\r\n\r\n"
        idx = full_bytes.find(sep)
        if idx == -1:
            return 0, "", full_bytes.decode("utf-8", errors="replace")

        header_block = full_bytes[:idx].decode("iso-8859-1", errors="replace")
        body_part = full_bytes[idx + 4 :]

        status_line = header_block.splitlines()[0] if header_block else ""
        parts = status_line.split(" ", 2)
        status_code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0

        if "transfer-encoding: chunked" in header_block.lower():
            decoded = bytearray()
            pos = 0
            n = len(body_part)
            while pos < n:
                line_end = body_part.find(b"\r\n", pos)
                if line_end == -1:
                    break
                size_hex = body_part[pos:line_end].split(b";", 1)[0].strip()
                try:
                    chunk_len = int(size_hex, 16)
                except ValueError:
                    break
                pos = line_end + 2
                if chunk_len == 0:
                    break
                decoded.extend(body_part[pos : pos + chunk_len])
                pos += chunk_len + 2
            body_text = bytes(decoded).decode("utf-8", errors="replace")
        else:
            body_text = body_part.decode("utf-8", errors="replace")

        return status_code, header_block, body_text
    finally:
        for s in (tls_sock, raw_sock):
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass


def _doh_resolve_ipv4(host, timeout=5.0):
    ips = []
    q = urllib.parse.urlencode({"name": host, "type": "A"})
    path = f"/resolve?{q}"
    headers = {
        "Host": "dns.google",
        "Accept": "application/dns-json",
        "User-Agent": "REDX/2.3",
    }
    for doh_ip, sni_name in DNS_OVER_HTTPS_TARGETS:
        try:
            code, _, body = _raw_tls_request(
                ip=doh_ip,
                sni_host=sni_name,
                method="GET",
                path_and_query=path,
                headers=headers,
                body_bytes=b"",
                timeout=min(5.0, float(timeout)),
            )
            if 200 <= code < 300 and body:
                data = json.loads(body)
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
        socket.setdefaulttimeout(min(5.0, float(timeout)))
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
        ips = _doh_resolve_ipv4(host, timeout=min(5.0, float(timeout)))

    for fallback_ip in KNOWN_HOST_IPS.get(host, []):
        if fallback_ip not in ips:
            ips.append(fallback_ip)

    return ips


def _post_via_direct_ip(ip, host, path_and_query, body_bytes, timeout):
    headers = {
        "Host": host,
        "Content-Type": "application/json; charset=utf-8",
        "Content-Length": str(len(body_bytes)),
        "User-Agent": "REDX-Online-Client/2.3",
    }
    status_code, _, raw_text = _raw_tls_request(
        ip=ip,
        sni_host=host,
        method="POST",
        path_and_query=path_and_query,
        headers=headers,
        body_bytes=body_bytes,
        timeout=min(35.0, float(timeout)),
    )
    if 200 <= status_code < 300:
        return json.loads(raw_text), "OK"
    if status_code > 0:
        return None, f"HTTP_{status_code}: {raw_text[:180]}"
    return None, "EMPTY_HTTP_RESPONSE"


def post_json_with_retry(url, payload, timeout=55, max_attempts=3, ssl_ctx=None):
    ctx = ssl_ctx or build_ssl_context(verify=True)
    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or "generativelanguage.googleapis.com"
    path_and_query = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    last_err = "UNKNOWN_ERR"
    attempts = max(1, min(int(max_attempts), 3))

    for attempt in range(attempts):
        req = urllib.request.Request(
            url,
            data=body_bytes,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Connection": "close",
                "User-Agent": "REDX-Online-Client/2.3",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=min(35.0, float(timeout)), context=ctx) as resp:
                raw_text = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw_text), "OK"
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")[:180]
            except Exception:
                pass
            last_err = f"HTTP_{e.code}: {err_body}"
            if e.code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(min(3.0, 1.0 * (attempt + 1)))
                continue
            return None, last_err
        except Exception as e:
            short_detail = f"{type(e).__name__}: {e}"[:120]
            ips = resolve_host_ips(host=host, port=443, timeout=4.5)
            for ip in ips[:4]:
                try:
                    data, ip_status = _post_via_direct_ip(
                        ip=ip,
                        host=host,
                        path_and_query=path_and_query,
                        body_bytes=body_bytes,
                        timeout=timeout,
                    )
                    if data is not None:
                        return data, "OK"
                    last_err = ip_status
                    if ip_status.startswith("HTTP_") and not ip_status.startswith(("HTTP_429", "HTTP_500", "HTTP_502", "HTTP_503", "HTTP_504")):
                        return None, ip_status
                except Exception as ip_err:
                    last_err = f"IP_FALLBACK_ERR ({ip}: {type(ip_err).__name__}: {ip_err})"[:140]

            if is_retryable_net_error(e):
                last_err = f"NET_RETRY_EXHAUSTED ({short_detail} | {last_err})"
                if attempt < attempts - 1:
                    time.sleep(min(3.0, 1.0 * (attempt + 1)))
                    continue
                return None, last_err
            last_err = f"NET_ERR ({short_detail})"
            if attempt < attempts - 1:
                time.sleep(1.0)
                continue
            return None, last_err

    return None, last_err
