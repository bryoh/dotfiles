#!/usr/bin/python3
"""One i3 user's text clipboard, shared only with the paired Hyper-V host."""

import hashlib
import ipaddress
import json
import os
from pathlib import Path
import select
import socket
import ssl
import subprocess
import threading
import time


PORT = 44149
MAX_TEXT = 1024 * 1024
MAX_FRAME = 7 * 1024 * 1024
HOST_CN = "Manjaro Clipboard Host"
CONFIG = Path.home() / ".config/manjaro-clipboard"


def runtime_lock():
    import fcntl
    uid = os.getuid()
    directory = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}")
    info = directory.stat()
    if info.st_uid != uid or info.st_mode & 0o077:
        raise PermissionError("Private user runtime directory required")
    fd = os.open(directory / "manjaro-clipboard.lock",
                 os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def tls_context():
    key = CONFIG / "guest.key"
    if key.is_symlink() or key.stat().st_mode & 0o077:
        raise PermissionError("Guest clipboard key must be private")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.num_tickets = 0
    ctx.load_cert_chain(CONFIG / "guest.pem", key)
    ctx.load_verify_locations(cafile=CONFIG / "ca.pem")
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


def client_identity(cert):
    return [v for fields in cert["subject"] for k, v in fields if k == "commonName"] == [HOST_CN]


def ip_query(device, *args):
    data = subprocess.check_output(
        ["/usr/bin/ip", "-j", "-4", *args, "dev", device],
        stderr=subprocess.DEVNULL, timeout=1)
    return json.loads(data)


def network():
    """Use the paired Default Switch adapter and its on-link gateway only."""
    try:
        paired = [p.parent.name for p in Path("/sys/class/net").glob("*/address")
                  if p.read_text().strip().lower() == "00:15:5d:00:c4:00"]
        if len(paired) != 1:
            return None
        routes = ip_query(paired[0], "route", "show", "default")
        links = ip_query(paired[0], "address", "show")
        for route in sorted(routes, key=lambda r: r.get("metric", 0)):
            if "gateway" not in route or "linkdown" in route.get("flags", []):
                continue
            host = ipaddress.IPv4Address(route["gateway"])
            for link in links:
                if link["ifname"] != paired[0] or "UP" not in link.get("flags", []):
                    continue
                for addr in link.get("addr_info", []):
                    if addr.get("scope") != "global" or addr.get("family") != "inet":
                        continue
                    guest = ipaddress.IPv4Interface((addr["local"], addr["prefixlen"]))
                    if (not guest.ip.is_unspecified and not guest.ip.is_loopback
                            and host in guest.network and host != guest.ip):
                        return str(guest.ip), str(host)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        pass
    return None


def unlocked():
    try:
        return subprocess.run(
            ["/usr/bin/pgrep", "-x", "-u", str(os.getuid()), "i3lock"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=1).returncode == 1
    except (OSError, subprocess.SubprocessError):
        return False


def usable_text(value):
    if not isinstance(value, str) or not 0 < len(value) <= MAX_TEXT or "\x00" in value:
        return False
    try:
        return len(value.encode("utf-8")) <= MAX_TEXT
    except UnicodeEncodeError:
        return False


def frame(kind, **kwargs):
    return (json.dumps({"type": kind, **kwargs}, ensure_ascii=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


class Frames:
    def __init__(self):
        self.tail = bytearray()

    def feed(self, data):
        for line in data.splitlines(keepends=True):
            self.tail.extend(line)
            if len(self.tail) > MAX_FRAME:
                raise ValueError("Oversized frame")
            if line.endswith(b"\n"):
                item = json.loads(self.tail.decode("utf-8"))
                self.tail.clear()
                if not isinstance(item, dict):
                    raise ValueError("Invalid frame")
                yield item


class Pair:
    """A single pending local change, valid only for this TLS connection."""

    def __init__(self):
        self.lock = threading.Lock()
        self.live = True
        self.latest = None
        self.reader, self.writer = socket.socketpair()
        self.writer.setblocking(False)

    def publish(self, text):
        with self.lock:
            if self.live:
                wake = self.latest is None
                self.latest = text
                if wake:
                    self.writer.send(b"+")

    def take(self):
        with self.lock:
            self.reader.recv(1)
            text, self.latest = self.latest, None
            return text

    def close(self):
        with self.lock:
            self.live = False
            self.latest = None
            self.reader.close()
            self.writer.close()


class Desktop:
    """All GTK operations run in the main thread, without polling clipboard data."""

    def __init__(self, clipboard):
        self.clipboard = clipboard
        self.pair = self.suppress = None
        self.revision = 0
        clipboard.connect("owner-change", self.changed)

    def attach(self, pair):
        self.revision += 1
        self.suppress = None
        self.pair = pair

    def incoming(self, pair, text):
        if self.pair is pair and pair.live and unlocked():
            self.revision += 1
            self.suppress = hashlib.sha256(text.encode("utf-8")).digest()
            self.clipboard.set_text(text, -1)

    def changed(self, clipboard, event):
        self.revision += 1
        pair, revision = self.pair, self.revision
        if pair is None or not pair.live or not unlocked():
            self.suppress = None
            return

        def current():
            return pair is self.pair and pair.live and revision == self.revision

        def got_text(_clipboard, text, *_):
            if not current() or not usable_text(text):
                return
            if self.suppress != hashlib.sha256(text.encode("utf-8")).digest() and unlocked():
                self.suppress = None
                pair.publish(text)

        def got_targets(_clipboard, targets, *_):
            if not current() or not targets:
                return
            names = {atom.name().lower().split(";", 1)[0] for atom in targets}
            if names & {"text/uri-list", "x-special/gnome-copied-files",
                        "application/x-kde-cutselection", "x-kde-passwordmanagerhint"}:
                return
            if names & {"utf8_string", "string", "text", "text/plain", "compound_text"}:
                clipboard.request_text(got_text, None)

        clipboard.request_targets(got_targets, None)


def dispatch(idle_add, action, *args):
    """Bound queued updates to one, and never carry them to a new connection."""
    done = threading.Event()
    def perform():
        try:
            action(*args)
        finally:
            done.set()
        return False
    idle_add(perform)
    if not done.wait(5):
        raise TimeoutError("Desktop not responding")


def message(conn, pair, desktop, idle_add, item):
    kind = item.get("type")
    if kind in ("ping", "probe"):
        nonce = item.get("id")
        if not isinstance(nonce, str) or len(nonce.encode("utf-8")) > 512:
            raise ValueError("Invalid nonce")
        conn.sendall(frame("pong" if kind == "ping" else "probe-ok", id=nonce))
    elif kind == "text":
        if usable_text(item.get("text")):
            dispatch(idle_add, desktop.incoming, pair, item["text"])
    else:
        raise ValueError("Unsupported request")


def exchange(conn, endpoint, desktop, idle_add):
    pair = Pair()
    try:
        dispatch(idle_add, desktop.attach, pair)
        conn.sendall(frame("ready"))
        packets = Frames()
        check_at = time.monotonic() + 3
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            if time.monotonic() >= check_at:
                if network() != endpoint:
                    return
                check_at = time.monotonic() + 3
            readable, _, _ = select.select([conn, pair.reader], [], [],
                                           0 if conn.pending() else 1)
            if pair.reader in readable:
                text = pair.take()
                if text and unlocked():
                    conn.sendall(frame("text", text=text))
                del text
            if conn in readable or conn.pending():
                data = conn.recv(65536)
                if not data:
                    return
                for item in packets.feed(data):
                    message(conn, pair, desktop, idle_add, item)
                    deadline = time.monotonic() + 35
                    del item
                del data
    finally:
        pair.close()
        idle_add(desktop.attach, None)


def listen(ctx, endpoint, desktop, idle_add):
    guest, gateway = endpoint
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((guest, PORT))
        listener.listen(2)
        listener.settimeout(3)
        while True:
            try:
                raw, addr = listener.accept()
            except socket.timeout:
                if network() != endpoint:
                    return
                continue
            with raw:
                if addr[0] != gateway:
                    continue
                if network() != endpoint:
                    return
                raw.settimeout(5)
                try:
                    with ctx.wrap_socket(raw, server_side=True) as conn:
                        if client_identity(conn.getpeercert()):
                            exchange(conn, endpoint, desktop, idle_add)
                except (OSError, ValueError, KeyError, TypeError, RecursionError):
                    # No payloads or peer data are logged on disconnection or bad input.
                    pass


def serve(ctx, desktop, idle_add):
    while True:
        endpoint = network()
        if endpoint:
            try:
                listen(ctx, endpoint, desktop, idle_add)
            except OSError:
                pass
        time.sleep(2)


def main():
    lock = runtime_lock()
    if lock is None:
        return
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
    desktop = Desktop(Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD))
    threading.Thread(target=serve, args=(tls_context(), desktop, GLib.idle_add),
                     daemon=True).start()
    Gtk.main()


if __name__ == "__main__":
    main()
