"""One-off timing probe for #407. No application imports or external HTTP requests."""

import platform
import socket
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import perf_counter
from unittest.mock import patch


def measure(label, operation):
    start = perf_counter()
    try:
        return operation()
    finally:
        print(f"{label}: {perf_counter() - start:.4f}s", flush=True)


def probe(host):
    print(f"\nBind address {host}", flush=True)
    original = socket.getfqdn

    def timed_lookup(address):
        return measure("  getfqdn inside server_bind", lambda: original(address))

    # Bind ephemeral ports only. Never call listen(), accept() or serve_forever().
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        measure("Raw socket bind", lambda: sock.bind((host, 0)))

    for control in (False, True):
        with ThreadingHTTPServer((host, 0), BaseHTTPRequestHandler, bind_and_activate=False) as server:
            if control:
                # Only the throwaway control server sees this substitution.
                with patch.object(socket, "getfqdn", lambda address: address):
                    measure("HTTP bind without getfqdn (control)", server.server_bind)
            else:
                with patch.object(socket, "getfqdn", timed_lookup):
                    measure("HTTP bind including getfqdn", server.server_bind)


def main():
    print(f"{sys.platform} {platform.machine()} Python {platform.python_version()}", flush=True)
    for code in ("pass", "import http.server"):
        measure(
            f"Fresh Python ({code})",
            lambda code=code: subprocess.run([sys.executable, "-c", code], check=True, timeout=90),
        )
    for host in ("127.0.0.1", "0.0.0.0"):
        probe(host)


if __name__ == "__main__":
    main()
