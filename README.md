# TRI7 for Blood

Experimental, offline Cryptographic Triangles tools. Classic remains the
authority. No network access, wallet, staking, mining or chain database.
These programs cannot determine whether a block or payment is valid.

## Build and test

Use official Blood 0.0.19, Clang 19, a C/C++17 toolchain and Python 3.11+
on Linux. Provide two separate reference source directories at these revisions.

- [Classic](https://github.com/SamiAhmed7777/triangles_v5/tree/9fb88bb6c07d3398d84168890a49a8086d710f63)
- [TRI7](https://github.com/SamiAhmed7777/tri7/tree/30cf7501399512f7871c673979aa1a0bb2894e5e)

    python3 -m unittest discover -s tests -v
    python3 tests/native.py /path/to/triangles_v5 /path/to/tri7

The second command checks SHA-256 manifests for reference files before
compilation. It builds three release binaries, running check, lint and native
tests on each package. Reference files are staged temporarily and retain
their original licensing. The reference directories remain untouched.

- build/tri-header reads one 80-byte header and prints its fields.
- build/tri-hash reads one 80-byte header and emits the 32 internal ID bytes.
  It calls the pinned TRI7 C implementation through Blood FFI. Its agreement
  with Classic tests interoperability. The implementations share primitives.
- build/tri-prefix reads up to nine bytes at the start of a CompactSize field,
  printing the count and its width or an error. Nonminimal forms are allowed
  per Classic and the maximum is 0x02000000. Callers must separately check
  remaining bytes and limit allocations.

The comparison covers the Classic genesis header and 256 deterministic
synthetic headers. It compiles Classic Hash9 and TRI7 vendor/hash9.c in
separate libraries. It does not run either full node.

## Historical samples

    python3 tests/compare_headers.py classic.json tri7.json build/tri-header \
        --hash-binary build/tri-hash --common-tip HEIGHT

Use an explicit shared mainnet HEIGHT and independently produced exports.
This mode checks required boundary coverage, genesis, identity, adjacent
links and recomputed header IDs. It cannot authenticate the export source
or establish full-chain agreement. Without the two flags the tool only
inspects supplied fields and reference agreement.

Export the records separately from each implementation at pinned commits,
with explicit main/test RPC chain discriminator and raw 80 bytes (not a JSON
reconstruction). If raw-header RPC isn't available, extract from raw serialized
blocks and cross-check RPC block hash. Record exact commands independently.
Each fixture file follows the shape:

    {"implementation":"classic","network":"main","source_commit":"<40-hex>",
     "records":[{"height":0,"hash":"<64-hex RPC display order>",
                 "header":"<160-hex wire order>"}]}

Use implementation "tri7" for the second file. Include identical heights on
both sides; suggested boundary windows 8999–9001, 17650–17652, 17690–17692,
2186940–2186942, height 0, original history around 16000, and a stable current
tip. Retain original node logs and all discrepancies.

## Remaining acceptance work

Run independent node exports, transaction and script checks, difficulty and
stake rules, state comparisons, duplicate-spend rejection and reorganization
tests. A disposable replay from genesis to the same tip with state comparison
is required before any compatibility claim. Do not weaken either reference.
