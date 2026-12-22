"""Outbound-only sidecar. Share Mosquitto PID namespace and config, never docker.sock."""
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import tempfile
import time
from urllib.request import build_opener, HTTPRedirectHandler, Request

CONFIG = Path("/mosquitto/config")
ENDPOINT = os.environ.get("ENROLLMENT_URL", "https://empolymer.technocrew.ru/api/v1/enrollment/")
NAME = re.compile(r"station-[a-f0-9]{16}")
VERIFIER = re.compile(r"\$7\$20000\$[A-Za-z0-9+/]{86}==\$[A-Za-z0-9+/]{86}==")


def replace(path: Path, data: str) -> None:
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def provision(folder: Path, name: str, verifier: str) -> None:
    if not NAME.fullmatch(name) or not VERIFIER.fullmatch(verifier):
        raise ValueError("Invalid account")
    for field in verifier.split("$")[-2:]:
        if base64.b64encode(base64.b64decode(field, validate=True)).decode() != field:
            raise ValueError("Invalid encoding")
    with (folder / ".enrollment.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        acl, passwords = folder / "acl", folder / "passwords"
        rules, users = acl.read_text(), passwords.read_text()
        line = f"{name}:{verifier}"
        base = f"empolimer/{name}"
        block = (f"user {name}\ntopic write {base}/data\ntopic write {base}/status\n"
                 f"topic read {base}/ack\n")
        existing = [s for s in users.splitlines() if s.startswith(name + ":")]
        if existing and existing != [line]:
            raise ValueError("Account exists")
        if re.search(rf"(?m)^\s*user\s+{name}\s*$", rules):
            if block not in rules:
                raise ValueError("ACL exists")
        else:
            if existing:
                raise ValueError("Missing ACL")
            replace(acl, rules.rstrip("\n") + "\n\n" + block)
        if not existing:
            replace(passwords, users.rstrip("\n") + "\n" + line + "\n")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def post(route: str, body: dict) -> dict:
    if not ENDPOINT.startswith(("https://", "http://127.0.0.1:")):
        raise ValueError("HTTPS required")
    req = Request(ENDPOINT + route + "/", json.dumps(body).encode(),
                  {"Content-Type": "application/json", "X-Registrar": Path("/run/registrar").read_text().strip()})
    with build_opener(NoRedirect).open(req, timeout=10) as res:
        return json.loads(res.read(2048))


def main() -> None:
    while True:
        try:
            job = post("next", {})
            if not job:
                time.sleep(8)
                continue
            name, verifier = job["name"], job["verifier"]
            try:
                provision(CONFIG, name, verifier)
                os.kill(1, signal.SIGHUP)
                time.sleep(1)
                ok = True
            except ValueError:
                ok = False
            post("result", dict(name=name, digest=hashlib.sha256(verifier.encode()).hexdigest(), success=ok))
            print("Registration", name, ok, flush=True)
        except Exception as exc:
            print("Registrar unavailable:", type(exc).__name__, flush=True)
            time.sleep(15)


if __name__ == "__main__":
    main()
