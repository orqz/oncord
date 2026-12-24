# SPDX-License-Identifier: GPL-3.0-or-later
"""The connection to Discord that oncord keeps open: what happens when it was closed in between, or in the
middle of a request. A request that changes something never arrives twice. A pretend Discord on this computer."""

import datetime
import ipaddress
import os
import socket
import ssl
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

import discord_api as A
import host

TMP = Path(tempfile.mkdtemp())


def certificate():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "pretend")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=2))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
        .add_extension(x509.BasicConstraints(True, None), True)
        .sign(key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    private = key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    (TMP / "cert.pem").write_bytes(private + cert.public_bytes(pem))
    return str(TMP / "cert.pem")


def reset(sock):
    """Close with RST, once what was sent has been read: it would be lost."""
    time.sleep(0.05)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii" if os.name != "nt" else "hh", 1, 0))
    socket.socket.close(sock)


def end_tls(sock):
    """TLS' own goodbye, then FIN."""
    sock.settimeout(1)
    try:
        sock.unwrap()
    except OSError:
        pass
    sock.close()


ENDS = {"fin": lambda s: (s.shutdown(socket.SHUT_RDWR), s.close()), "rst": reset, "tls": end_tls}


class Discord:
    """Answers `plan` in order: "ok", how it ends the connection after an answer ("fin", "rst", "tls"), or how it
    ends it instead of answering ("read fin", ...: it has read the whole request; "start rst", ...: its first line)."""

    def __init__(self, *plan):
        self.plan, self.got, self.connections = list(plan), [], 0
        self.ended = threading.Semaphore(0)
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.load_cert_chain(CERT)
        self.listener = socket.create_server(("127.0.0.1", 0))
        threading.Thread(target=self.run, daemon=True).start()
        A.API_BASE.update(host=f"127.0.0.1:{self.listener.getsockname()[1]}", path="/api/v9")
        A._conn.update(c=None, host=None)
        A._limiter = A.Limiter(sleep=lambda s: None)
        A.API_HEADERS.update(authorization="SECRET")
        self.log = []
        host.api_hooks["log"] = self.log.append

    def run(self):
        while True:
            try:
                raw, _ = self.listener.accept()
            except OSError:
                return
            self.connections += 1
            threading.Thread(target=self.serve, args=(raw,), daemon=True).start()

    def serve(self, raw):
        sock = self.context.wrap_socket(raw, server_side=True)
        try:
            while True:
                data = sock.recv(1 << 16)
                if not data:
                    return
                doing = self.plan.pop(0) if self.plan else "ok"
                when, _, how = doing.rpartition(" ")
                if when != "start":
                    while b"\r\n\r\n" not in data:
                        data += sock.recv(1 << 16)
                    head, _, body = data.partition(b"\r\n\r\n")
                    size = next(
                        (int(x[15:]) for x in head.lower().split(b"\r\n") if x.startswith(b"content-length:")), 0
                    )
                    while len(body) < size:
                        body += sock.recv(1 << 16)
                    self.got.append(head.split(b" ", 1)[0].decode())
                if not when:
                    sock.sendall(b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\n\r\n{}")
                    if how == "ok":
                        continue
                ENDS[how](sock)
                self.ended.release()
                return
        except OSError:
            pass

    def ask(self, method, body=None):
        with A.user_context():
            return A.api(method, "/channels/1/messages", body, timeout=5)[0]

    def idle(self, seconds):
        """Wait for the connection's end, then let that many seconds pass."""
        assert self.ended.acquire(timeout=5)
        time.sleep(0.1)
        A._conn["used"] = tuple(t - seconds for t in A._conn["used"])


CERT = certificate()
ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=CERT)


def test_closed_while_idle():
    for how in ENDS:
        for method, body in (("GET", None), ("POST", {"content": "x"}), ("DELETE", None)):
            for seconds in (0, 700):
                d = Discord(how)
                assert d.ask("GET") == 200
                d.idle(seconds)
                assert d.ask(method, body) == 200, (how, method, seconds, d.log)
                assert d.got == ["GET", method] and d.connections == 2, (how, method, d.got)


def test_never_twice():
    """Discord may have got it, or the connection was new: it isn't sent again."""
    for how in ENDS:
        for start in ("read ", "start "):
            for method, body in (("POST", {"content": "x" * 3_000_000}), ("POST", {"content": "x"}), ("DELETE", None)):
                d = Discord("ok", start + how)
                assert d.ask("GET") == 200
                status = d.ask(method, body)
                came = d.got.count(method)
                assert came == (status == 200) or (came == 1 and start == "read "), (how, start, method, status, d.got)
                if start == "read ":
                    assert status == 0 and d.connections == 1, (how, method)
                if not status:
                    assert "Error" in d.log[-1] or "Disconnected" in d.log[-1], d.log
                    assert not any(x in d.log[-1] for x in ("SECRET", "xx", "/channels")), d.log
            d = Discord(start + how)
            assert d.ask("POST", {"content": "x"}) == 0 and d.connections == 1, "a new connection: nothing to try again"


def test_other_errors():
    """What Windows says about a closed connection, and TLS. A timeout isn't one: Discord may still be at it."""
    errors = (ConnectionAbortedError(10053, "SECRET"), ConnectionResetError(), ssl.SSLEOFError(8, "x"), TimeoutError())
    for error in errors:
        for sending in (True, False):
            for method in ("GET", "POST"):
                d = Discord()
                assert d.ask("GET") == 200
                kept = A._conn["c"]

                def fail(*_, error=error):
                    raise error

                setattr(kept, "send" if sending else "getresponse", fail)
                again = not isinstance(error, TimeoutError) and (sending or method == "GET")
                assert d.ask(method, None if method == "GET" else {}) == (200 if again else 0), (error, sending, method)
                assert type(error).__name__ in d.log[0] and "SECRET" not in d.log[0], d.log


def test_reads_again():
    for how in ENDS:
        d = Discord("ok", "read " + how)
        assert d.ask("GET") == 200 and d.ask("GET") == 200, how
        assert d.got == ["GET"] * 3, "once more, on a new connection"
        d = Discord("ok", "read " + how, "read " + how)
        assert d.ask("GET") == 200 and d.ask("GET") == 0 and d.got == ["GET"] * 3, "but only once"


def test_kept_open():
    d = Discord()
    for method in ("GET", "POST", "PATCH", "GET"):
        assert d.ask(method, None if method == "GET" else {}) == 200
    assert d.connections == 1
    for seconds, method, connections in ((30, "GET", 1), (30, "POST", 2), (30, "GET", 2), (700, "GET", 3)):
        A._conn["used"] = tuple(t - seconds for t in A._conn["used"])
        assert d.ask(method, None if method == "GET" else {}) == 200 and d.connections == connections, (seconds, method)
    # the computer slept: only the clock on the wall went on
    steady, wall = A._conn["used"]
    A._conn["used"] = steady, wall - 700
    assert d.ask("GET") == 200 and d.connections == 4


def main():
    real_log = host.api_hooks["log"]
    try:
        for name, test in list(globals().items()):
            if name.startswith("test_"):
                test()
    finally:
        host.api_hooks["log"] = real_log
    print("api connection ok")


main()
