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

KNOWN_GOOGLE_IPS = [
    "142.250.190.74",
    "142.250.190.106",
    "172.217.166.202",
    "142.251.42.42",
]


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


def _read_all_socket(sock, timeout=35.0):
    sock.settimeout(timeout)
    chunks = []
    while True:
        try:
            data = sock.recv(16384)
            if not data:
                break
            chunks.append(data)
        except socket.timeout:
            if chunks:
                break
            raise
    return b"".join(chunks)


def _decode_http_body(header_block, body_part):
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
        return bytes(decoded).decode("utf-8", errors="replace")
    return body_part.decode("utf-8", errors="replace")


def _post_direct_ip(ip, host, path_and_query, body_bytes, timeout=30.0):
    raw_sock = None
    tls_sock = None
    try:
        raw_sock = socket.create_connection((ip, 443), timeout=min(12.0, timeout))
        tls_ctx = build_ssl_context(verify=False)
        tls_sock = tls_ctx.wrap_socket(raw_sock, server_hostname=host)
        tls_sock.settimeout(timeout)

        req_lines = [
            f"POST {path_and_query} HTTP/1.1",
            f"Host: {host}",
            "Content-Type: application/json; charset=utf-8",
            f"Content-Length: {len(body_bytes)}",
            "Connection: close",
            "User-Agent: REDX-Pro/5.0",
        ]
        raw_req = ("\r\n".join(req_lines) + "\r\n\r\n").encode("utf-8") + body_bytes
        tls_sock.sendall(raw_req)

        full_bytes = _read_all_socket(tls_sock, timeout=timeout)
        sep = b"\r\n\r\n"
        idx = full_bytes.find(sep)
        if idx == -1:
            return None, "SOFT_NET_UNSTABLE"

        header_block = full_bytes[:idx].decode("iso-8859-1", errors="replace")
        body_part = full_bytes[idx + 4 :]

        status_line = header_block.splitlines()[0] if header_block else ""
        parts = status_line.split(" ", 2)
        code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0

        body_text = _decode_http_body(header_block, body_part)
        if 200 <= code < 300 and body_text:
            return json.loads(body_text), "OK"
        if code in (429, 500, 502, 503, 504):
            return None, "SOFT_NET_UNSTABLE"
        return None, "SOFT_API_BUSY"
    except Exception:
        return None, "SOFT_NET_UNSTABLE"
    finally:
        for s in (tls_sock, raw_sock):
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass


def post_json_with_retry(url, payload, timeout=35, max_attempts=3, ssl_ctx=None):
    try:
        ctx = ssl_ctx or build_ssl_context(verify=True)
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or "generativelanguage.googleapis.com"
        path_and_query = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        per_try_timeout = max(18.0, min(40.0, float(timeout)))
        attempts = max(2, min(int(max_attempts), 3))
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
        except urllib.error.HTTPError as e:
            if getattr(e, "code", 0) in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(min(2.5, 0.9 * (attempt + 1)))
                continue
            return None, "SOFT_API_BUSY"
        except Exception:
            for ip in KNOWN_GOOGLE_IPS:
                data, _ = _post_direct_ip(
                    ip=ip,
                    host=host,
                    path_and_query=path_and_query,
                    body_bytes=body_bytes,
                    timeout=per_try_timeout,
                )
                if data is not None:
                    return data, "OK"
            if attempt < attempts - 1:
                time.sleep(min(2.5, 1.0 * (attempt + 1)))
                continue

    return None, "SOFT_NET_UNSTABLE"
