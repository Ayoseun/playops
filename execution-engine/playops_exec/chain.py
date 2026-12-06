"""A local Anvil node driven over JSON-RPC (stdlib only)."""
from __future__ import annotations
import json, os, shutil, socket, subprocess, time, urllib.request


class RpcError(RuntimeError):
    pass


def find_anvil(explicit: str | None = None) -> str | None:
    return explicit or os.environ.get("PLAYOPS_ANVIL") or shutil.which("anvil")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Chain:
    def __init__(self, anvil: str):
        self.anvil, self.proc, self.url, self._id = anvil, None, "", 0

    def __enter__(self) -> "Chain":
        port = _free_port()
        self.url = f"http://127.0.0.1:{port}"
        self.proc = subprocess.Popen([self.anvil, "--port", str(port), "--silent", "--accounts", "10", "--steps-tracing"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                self.rpc("eth_chainId")
                return self
            except (OSError, RpcError):
                if self.proc.poll() is not None:
                    raise RpcError(f"anvil exited: {self.proc.stderr.read().decode()[:300]}")
                time.sleep(0.1)
        raise RpcError("anvil did not start")

    def __exit__(self, *exc) -> None:
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def rpc(self, method: str, params: list | None = None):
        self._id += 1
        body = json.dumps({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or []}).encode()
        req = urllib.request.Request(self.url, body, {"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read())
        if "error" in res:
            raise RpcError(f"{method}: {res['error'].get('message')}")
        return res["result"]

    def accounts(self) -> list[str]:
        return [a.lower() for a in self.rpc("eth_accounts")]

    def send(self, sender: str, to: str | None, data: bytes, value: int = 0) -> dict:
        tx = {"from": sender, "data": "0x" + data.hex(), "value": hex(value), "gas": hex(8_000_000)}
        if to:
            tx["to"] = to
        h = self.rpc("eth_sendTransaction", [tx])
        rc = None
        for _ in range(100):
            rc = self.rpc("eth_getTransactionReceipt", [h])
            if rc:
                break
            time.sleep(0.05)
        if not rc:
            raise RpcError(f"no receipt for {h}")
        rc["hash"] = h
        return rc

    def trace(self, tx_hash: str) -> list[dict]:
        r = self.rpc("debug_traceTransaction", [tx_hash, {"enableMemory": True, "enableReturnData": True}])
        return r["structLogs"]

    def balance(self, a: str) -> int:
        return int(self.rpc("eth_getBalance", [a, "latest"]), 16)
