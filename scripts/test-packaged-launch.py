"""Offline acceptance of the actual portable Windows executable."""
import json
import re
import socket
import subprocess
import sys
import time
from urllib.request import Request, urlopen


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([sys.argv[1], "--no-browser", "--port", str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError("Packaged application exited")
            try:
                with urlopen(origin, timeout=1) as response:
                    html = response.read().decode("utf-8-sig")
                break
            except OSError:
                time.sleep(.25)
        else:
            raise RuntimeError("Local dashboard did not start")
        match = re.search(r'name="session" content="([^"]+)"', html)
        assert match and len(match.group(1)) > 20
        headers = {"X-StarAudit-Session": match.group(1)}
        with urlopen(Request(origin + "/api/audit", data=b'{"mode":"demo"}',
                             headers={**headers, "Content-Type": "application/json",
                                      "Origin": origin}), timeout=10) as response:
            result = json.load(response)
            assert result["total_stars"] > 0 and "Synthetic" in result["source"]
        for kind, prefix in (("json", b"{"), ("csv", b"\xef\xbb\xbfdate_utc"),
                             ("pdf", b"%PDF-")):
            with urlopen(Request(origin + "/export/" + kind, headers=headers),
                         timeout=15) as response:
                assert response.read().startswith(prefix), kind
        print("PASS: packaged demo, JSON, CSV and direct PDF.")
    finally:
        if proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, check=False)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
