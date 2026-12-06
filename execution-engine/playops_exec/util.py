from __future__ import annotations
from Crypto.Hash import keccak


def keccak256(b: bytes) -> bytes:
    return keccak.new(digest_bits=256, data=b).digest()


def addr(n: int) -> str:
    return "0x" + format(n & ((1 << 160) - 1), "040x")


def hx(b: bytes) -> str:
    return "0x" + b.hex()


def parse_value(v) -> int:
    """Accepts ints, '0x..' hex, '10', '1 ether', '5 gwei', '7 wei'."""
    if isinstance(v, int):
        return v
    s = str(v).strip().lower()
    if s.startswith("0x"):
        return int(s, 16)
    parts = s.split()
    n = float(parts[0]) if "." in parts[0] else int(parts[0])
    unit = {"wei": 1, "gwei": 10**9, "ether": 10**18, "eth": 10**18}[parts[1]] if len(parts) > 1 else 1
    return int(n * unit)
