#!/usr/bin/env python3
"""Offline comparison of separately exported raw Classic and TRI7 headers.
No RPC, secrets, network, chain mutation or consensus claims.
"""
import argparse
import json
import re
import struct
import subprocess
from pathlib import Path


def parse_record(record):
    if not isinstance(record, dict) or not all(k in record for k in ("height", "hash", "header")):
        raise ValueError("missing required record fields")
    h = record["height"]
    if type(h) is not int or h < 0:
        raise ValueError("invalid height")
    for key, length in (("hash", 64), ("header", 160)):
        if not isinstance(record[key], str) or not re.fullmatch(r"[0-9a-fA-F]{" + str(length) + "}", record[key]):
            raise ValueError("invalid " + key)
    return h, record["hash"].lower(), bytes.fromhex(record["header"])


def load(path, expected):
    obj = json.loads(Path(path).read_text())
    if obj.get("implementation") != expected or obj.get("network") not in ("main", "test"):
        raise ValueError("wrong implementation/network")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", obj.get("source_commit", "")):
        raise ValueError("source commit is required")
    rows = {}
    for record in obj["records"]:
        height, block_hash, header = parse_record(record)
        if height in rows:
            raise ValueError("duplicate height")
        rows[height] = block_hash, header
    if not rows:
        raise ValueError("empty coverage")
    return obj["network"], obj["source_commit"], rows


def expected_report(header):
    if len(header) != 80:
        raise ValueError("not an exact header")
    v, prev, merkle, t, bits, nonce = struct.unpack("<I32s32sIII", header)
    wire = lambda b: "".join(f"{x}," for x in b)
    return f"{v} {t} {bits} {nonce} {wire(prev)} {wire(merkle)}\n".encode()


GENESIS = bytes.fromhex("0100000000000000000000000000000000000000000000000000000000000000000000001ed548f842bc987ad5a88911e838eec77c9aed4e56b800a7cce7c4af7372f727023cc653ffff00202b000000")
BLOCK_ID = "7e7a6e4dd5fe895106fca912dfbacaeaf2a89e76c6a588df8ff96e0e18b96021"
BOUNDARIES = {0} | {h + offset for h in (9000, 16000, 17651, 17691, 2186941)
                    for offset in (-1, 0, 1)}


def require_boundaries(net, rows, common_tip):
    if net != "main" or type(common_tip) is not int or common_tip < max(BOUNDARIES):
        raise ValueError("invalid mainnet tip")
    if not BOUNDARIES.issubset(rows) or max(rows) != common_tip:
        raise ValueError("missing boundary or invalid coverage")
    if rows[0] != (BLOCK_ID, GENESIS):
        raise ValueError("unexpected genesis")
    if len({value[0] for value in rows.values()}) != len(rows):
        raise ValueError("duplicate ID")


def compare(classic, tri7, binary, hash_binary=None, common_tip=None):
    cnet, ccommit, c = load(classic, "classic")
    tnet, tcommit, t = load(tri7, "tri7")
    if cnet != tnet or c.keys() != t.keys():
        raise ValueError("network or coverage mismatch")
    if common_tip is not None:
        if not hash_binary:
            raise ValueError("boundary checks require native Hash9")
        require_boundaries(cnet, c, common_tip)
        require_boundaries(tnet, t, common_tip)
    for height in sorted(c):
        if c[height] != t[height]:
            raise ValueError(f"Classic/TRI7 disagreement at {height}")
        block_hash, header = c[height]
        if height == 0 and header[4:36] != bytes(32):
            raise ValueError("nonzero genesis predecessor")
        if height - 1 in c and header[4:36][::-1].hex() != c[height - 1][0]:
            raise ValueError(f"predecessor mismatch at {height}")
    for height in sorted(c):
        block_hash, header = c[height]
        if hash_binary:
            digest = subprocess.check_output([str(Path(hash_binary).resolve())], input=header, timeout=5)
            if digest != bytes.fromhex(block_hash)[::-1]:
                raise ValueError(f"native Hash9 disagreement at {height}")
        result = subprocess.run([str(Path(binary).resolve())], input=header, capture_output=True, timeout=5, check=True)
        if result.stdout != expected_report(header):
            raise ValueError(f"Blood header inspection disagreement at {height}")
    return {"scope": "header-ids-and-fields" if hash_binary else "header-inspection-only",
            "boundary_tip": common_tip, "network": cnet, "classic_commit": ccommit,
            "tri7_commit": tcommit, "heights": sorted(c), "headers_compared": len(c)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("classic")
    p.add_argument("tri7")
    p.add_argument("blood_binary")
    p.add_argument("--hash-binary")
    p.add_argument("--common-tip", type=int)
    args = p.parse_args()
    print(json.dumps(compare(args.classic, args.tri7, args.blood_binary, args.hash_binary, args.common_tip), indent=2))
