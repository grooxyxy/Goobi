"""Retrieve the two pinned upstream releases; no shell installers, no host config."""

import io, os, tarfile, tempfile, platform, hashlib, urllib.request
from pathlib import Path
from engine import BIN, SHA, binary

SOURCES = {
    "bob": (
        "https://github.com/Bndrwe/bob/releases/download/v1.3/bob-linux-x86_64",
        SHA["bob"],
    ),
    "sculta": (
        "https://github.com/wrong-nebula/sculta/releases/download/v0.5.0/sculta-linux-x86_64-musl.tar.gz",
        "376e6c287dc23b3622499f3f01a407b3445799592fa677d11553ae0c3d2674bc",
    ),
}


def install():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise SystemExit("Use a Linux x86-64 host for Forge 0.6.0.")
    BIN.mkdir(parents=True, mode=0o700, exist_ok=True)
    for name, (url, expected) in SOURCES.items():
        dst = BIN / name
        if dst.exists():
            binary(name)
            print(name, "already verified")
            continue
        with urllib.request.urlopen(url, timeout=50) as r:
            body = r.read(10 * 1024 * 1024)
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError(name + " download checksum mismatch")
        if name == "sculta":
            with tarfile.open(fileobj=io.BytesIO(body), mode="r:gz") as tar:
                entry = tar.getmember("sculta")
                if not entry.isfile() or entry.size > 10000000:
                    raise ValueError("Unexpected release format")
                body = tar.extractfile(entry).read()
        if hashlib.sha256(body).hexdigest() != SHA[name]:
            raise ValueError("Invalid executable")
        with tempfile.TemporaryDirectory(dir=BIN) as temp:
            path = Path(temp) / name
            path.write_bytes(body)
            path.chmod(0o700)
            os.link(path, dst)
        binary(name)
        print(name, "ready")


if __name__ == "__main__":
    install()
