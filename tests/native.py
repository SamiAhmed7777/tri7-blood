"""Build pinned reference routines in isolation and compare the Blood binaries."""
import argparse
import ctypes as ct
import hashlib
from pathlib import Path
import random
import subprocess
import tempfile

from compare_headers import BLOCK_ID, GENESIS, expected_report

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"


def stage(source, manifest, dest):
    dest.mkdir()
    for line in manifest.read_text().splitlines():
        digest, name = line.split()
        name = Path(name).name
        data = (source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"unexpected reference source: {name}")
        (dest / name).write_bytes(data)


def build_reference(folder, classic):
    sources = sorted(p.name for p in folder.glob("*.c") if not p.name.endswith("_helper.c"))
    subprocess.run(["cc", "-O1", "-fPIC", "-c", *sources], cwd=folder, check=True)
    if classic:
        (folder / "bridge.cc").write_text("""
#include "hashblock.h"
extern "C" void classic_hash(const unsigned char *p, unsigned char *out) {
    auto h = Hash9(p, p + 80);
    memcpy(out, h.begin(), 32);
}
""")
        subprocess.run(["c++", "-std=c++17", "-fPIC", "-c", "bridge.cc"], cwd=folder, check=True)
    subprocess.run(["c++", "-shared", *sorted(folder.glob("*.o")), "-o", "hash.so"],
                   cwd=folder, check=True)
    lib = ct.CDLL(str(folder / "hash.so"))
    f = lib.classic_hash if classic else lib.hash9
    f.argtypes = [ct.c_char_p, ct.c_void_p] if classic else [ct.c_char_p, ct.c_size_t, ct.c_void_p]
    f.restype = None
    return f


def invoke(name, data):
    return subprocess.check_output([BUILD / name], input=data, timeout=5)


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def compare(classic, rust):
    rng = random.Random(123)
    for i in range(257):
        header = GENESIS if not i else rng.randbytes(80)
        c, r = ct.create_string_buffer(32), ct.create_string_buffer(32)
        classic(header, c)
        rust(header, 80, r)
        require(c.raw == r.raw == invoke("tri-hash", header), f"block ID mismatch at vector {i}")
        if not i:
            require(c.raw[::-1].hex() == BLOCK_ID, "genesis ID")
        require(invoke("tri-header", header) == expected_report(header), f"fields at vector {i}")
    for size in (0, 1, 79, 81, 5000):
        for name in ("tri-hash", "tri-header"):
            proc = subprocess.run([BUILD / name], input=bytes(size), timeout=5, capture_output=True)
            require(proc.returncode >= 0, "terminated by signal")
            expected = b"INVALID_HEADER_LENGTH\n" if name == "tri-header" and size < 80 else b""
            require(proc.stdout == expected, f"{name} invalid length {size}")
    for width, tag in ((2, 253), (4, 254), (8, 255)):
        for n in (0, 1, 252, 253, 65535, 33554432, 33554433, 2**64-1):
            if n >= 1 << (8 * width):
                continue
            data = bytes([tag]) + n.to_bytes(width, "little")
            expected = f"{n} {width + 1}\n".encode() if n <= 33554432 else b"INVALID_PREFIX\n"
            require(invoke("tri-prefix", data) == expected, f"prefix {n}/{width}")
    print("PASS genesis + 256 synthetic headers, 10 invalid-length cases and 20 prefix cases")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("classic", type=Path)
    parser.add_argument("tri7", type=Path)
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        c, r = work / "classic", work / "tri7"
        stage(args.classic / "src", ROOT / "tests/classic.sha256", c)
        stage(args.tri7 / "vendor", ROOT / "hash9/sources.sha256", r)
        package = work / "hash9"
        package.mkdir()
        for name in ("package.blood", "main.blood", "bridge.c"):
            (package / name).write_bytes((ROOT / "hash9" / name).read_bytes())
        stage(args.tri7 / "vendor", ROOT / "hash9/sources.sha256", package / "vendor")
        for folder, entry, binary in [(ROOT, "triangles_blood", "tri-header"),
                                      (ROOT / "prefix", "tri_prefix", "tri-prefix"),
                                      (package, "tri_hash", "tri-hash")]:
            for action in ("check", "lint", "test"):
                subprocess.run(["blood", action], cwd=folder, check=True)
            subprocess.run(["blood", "build", "--release", entry + ".main", "-o", BUILD / binary],
                           cwd=folder, check=True)
        compare(build_reference(c, True), build_reference(r, False))


if __name__ == "__main__":
    main()
