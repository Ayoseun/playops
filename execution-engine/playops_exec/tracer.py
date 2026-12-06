"""Turn a geth-style struct log into graph-ID events.

Everything here is derived from what the EVM actually executed: opcodes, stack, memory.
Source maps give positions, the storage layout plus observed KECCAK preimages give variables,
and the ABI gives functions and events.
"""
from __future__ import annotations
import bisect
from dataclasses import dataclass, field

from eth_abi import decode as abi_decode

from .compile import Build, Compiled
from .graphindex import GraphIndex
from .util import addr, hx, keccak256

CALLS = {"CALL", "CALLCODE", "DELEGATECALL", "STATICCALL"}


def instruction_pcs(code: bytes) -> dict[int, int]:
    idx, pc, i = {}, 0, 0
    while pc < len(code):
        idx[pc] = i
        op = code[pc]
        pc += 1 + (op - 0x5F if 0x60 <= op <= 0x7F else 0)
        i += 1
    return idx


def parse_srcmap(s: str) -> list[tuple[int, int, int]]:
    out, cur = [], [0, 0, -1]
    for item in s.split(";"):
        parts = item.split(":")
        for i in range(3):
            if i < len(parts) and parts[i] != "":
                cur[i] = int(parts[i])
        out.append((cur[0], cur[1], cur[2]))
    return out


@dataclass
class Deployment:
    address: str
    comp: Compiled
    pc_idx: dict = field(default_factory=dict)
    srcmap: list = field(default_factory=list)

    @classmethod
    def of(cls, address: str, comp: Compiled) -> "Deployment":
        return cls(address.lower(), comp, instruction_pcs(comp.runtime), parse_srcmap(comp.srcmap))


@dataclass
class Frame:
    dep: Deployment | None          # code being executed
    storage: Deployment | None      # storage context (differs under DELEGATECALL)
    call_ev: dict | None = None
    fn: str | None = None
    last: tuple | None = None


def _int(x: str) -> int:
    return int(x, 16)


def _mem(log: dict) -> bytes:
    return bytes.fromhex("".join(log.get("memory") or []))


def _slice(mem: bytes, off: int, size: int) -> bytes:
    b = mem[off:off + size]
    return b + bytes(max(0, size - len(b)))


def decode_revert(data: bytes) -> str | None:
    if data[:4] == bytes.fromhex("08c379a0"):
        try:
            return abi_decode(["string"], data[4:])[0]
        except Exception:
            return None
    if data[:4] == bytes.fromhex("4e487b71") and len(data) >= 36:
        return f"Panic(0x{int.from_bytes(data[4:36], 'big'):02x})"
    return None


class Tracer:
    def __init__(self, build: Build, gi: GraphIndex, deployments: dict[str, Deployment], labels: dict[str, str]):
        self.build, self.gi, self.deps, self.labels = build, gi, deployments, labels
        self._nl: dict[str, list[int]] = {}
        self.pre: dict[bytes, bytes] = {}

    # ---- positions -----------------------------------------------------
    def _line(self, path: str, offset: int) -> int:
        nl = self._nl.get(path)
        if nl is None:
            src = self.build.sources[path]
            nl = self._nl[path] = [i for i, c in enumerate(src) if c == 10]
        return bisect.bisect_left(nl, offset) + 1

    def _pos(self, dep: Deployment | None, pc: int) -> tuple[str, int] | None:
        if dep is None:
            return None
        i = dep.pc_idx.get(pc)
        if i is None or i >= len(dep.srcmap):
            return None
        s, ln, f = dep.srcmap[i]
        path = self.build.file_ids.get(f)
        return (path, self._line(path, s)) if path in self.build.sources and f >= 0 else None

    # ---- storage -------------------------------------------------------
    def _resolve(self, dep: Deployment, slot: int, hint: set | None) -> tuple[str | None, list]:
        def direct(s: int) -> list[str]:
            return [f'var:{v["declarer"]}.{v["label"]}' for v in dep.comp.storage if v["slot"] == s]
        keys: list = []
        cur = slot
        for _ in range(8):
            d = direct(cur)
            if d:
                return next((v for v in d if hint and v in hint), d[0]), keys
            pre = self.pre.get(cur.to_bytes(32, "big"))
            idx = None
            if pre is None:
                for k in range(1, 257):
                    pre = self.pre.get((cur - k).to_bytes(32, "big"))
                    if pre is not None:
                        idx = k
                        break
            if pre is None:
                return None, keys
            if len(pre) == 64:
                keys.insert(0, "0x" + pre[:32].hex())
                cur = int.from_bytes(pre[32:], "big")
            elif len(pre) == 32:
                keys.insert(0, {"index": idx or 0})
                cur = int.from_bytes(pre, "big")
            else:
                return None, keys
        return None, keys

    # ---- main ----------------------------------------------------------
    def run(self, logs: list[dict], tx: dict) -> list[dict]:
        events: list[dict] = []
        root_dep = self.deps.get(tx["to"].lower())
        frames = [Frame(root_dep, root_dep)]
        awaiting: dict | None = None        # CALL event waiting to learn whether a frame was pushed
        result_for: dict | None = None      # CALL event waiting for its success flag
        depth_at_call = 0

        def emit(kind: str, depth: int, frame: Frame, **kw) -> dict:
            e = {"n": len(events), "kind": kind, "depth": depth, "fn": frame.fn, **kw}
            events.append(e)
            return e

        for log in logs:
            depth, op, stack, pc = log["depth"], log["op"], log["stack"], log["pc"]
            if awaiting is not None:
                if depth == depth_at_call + 1:
                    tgt = self.deps.get(awaiting["_addr"])
                    parent = frames[-1]
                    storage = parent.storage if awaiting["op"] in ("DELEGATECALL", "CALLCODE") else tgt
                    frames.append(Frame(tgt, storage, awaiting))
                else:
                    awaiting["success"] = _int(stack[-1]) != 0 if stack else None
                awaiting.pop("_addr", None)
                awaiting = None
            while len(frames) > depth:
                done = frames.pop()
                result_for = done.call_ev
            if result_for is not None:
                result_for["success"] = _int(stack[-1]) != 0 if stack else None
                result_for = None
            fr = frames[-1]

            pos = self._pos(fr.dep, pc)
            if pos:
                fid, sid = self.gi.locate(pos[0], pos[1])
                if fid:
                    fr.fn = fid
                    if (fid, sid) != fr.last:
                        fr.last = (fid, sid)
                        emit("step", depth, fr, step=sid, line=pos[1])

            if op in ("KECCAK256", "SHA3"):
                off, size = _int(stack[-1]), _int(stack[-2])
                data = _slice(_mem(log), off, size)
                self.pre[keccak256(data)] = data
            elif op in ("SLOAD", "SSTORE") and fr.storage:
                slot = _int(stack[-1])
                touched = self.gi.vars_on_line(*pos) if pos else set()
                var, keys = self._resolve(fr.storage, slot, touched)
                if fr.storage.comp.name not in self.gi.contracts:  # actor contracts are not part of the graph
                    var = None
                sid = None
                if pos and var:
                    fid, sid = self.gi.locate(pos[0], pos[1], var)
                    fr.fn = fid or fr.fn
                ev = emit("sstore" if op == "SSTORE" else "sload", depth, fr, var=var, slot=hex(slot), keys=keys, step=sid,
                          line=pos[1] if pos else None, contract=fr.storage.comp.name)
                if op == "SSTORE":
                    ev["value"] = hex(_int(stack[-2]))
            elif op.startswith("LOG") and fr.dep:
                n = int(op[3:])
                off, size = _int(stack[-1]), _int(stack[-2])
                topics = [hex(_int(t)) for t in stack[-3:-3 - n:-1]] if n else []
                name = fr.dep.comp.abi_events.get(format(_int(stack[-3]), "064x")) if n else None
                emit("log", depth, fr, event=self.gi.event_id(fr.dep.comp.name, name) if name else None, name=name,
                     topics=topics, data=hx(_slice(_mem(log), off, size)), line=pos[1] if pos else None)
            elif op in CALLS:
                has_val = op in ("CALL", "CALLCODE")
                target = addr(_int(stack[-2]))
                value = _int(stack[-3]) if has_val else 0
                ao, asz = (_int(stack[-4]), _int(stack[-5])) if has_val else (_int(stack[-3]), _int(stack[-4]))
                cd = _slice(_mem(log), ao, min(asz, 4))
                tdep = self.deps.get(target)
                sig = tdep.comp.abi_functions.get(cd.hex()) if tdep and len(cd) == 4 and asz >= 4 else None
                to_fn = self.gi.function_id(tdep.comp.name, sig) if tdep else None
                if tdep and asz == 0:
                    to_fn = self.gi.function_id(tdep.comp.name, "receive()") or self.gi.function_id(tdep.comp.name, "fallback()")
                ev = emit("call", depth, fr, op=op, to=self.labels.get(target, target), to_address=target,
                          to_contract=tdep.comp.name if tdep else None, to_fn=to_fn, value=hex(value),
                          line=pos[1] if pos else None, step=fr.last[1] if fr.last else None)
                ev["_addr"] = target
                awaiting, depth_at_call = ev, depth
            elif op == "REVERT":
                off, size = _int(stack[-1]), _int(stack[-2])
                emit("revert", depth, fr, reason=decode_revert(_slice(_mem(log), off, size)), line=pos[1] if pos else None,
                     step=fr.last[1] if fr.last else None)
        return events
