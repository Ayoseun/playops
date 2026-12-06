"""Filesystem discovery: framework, sources, imports, remappings, revision."""
from __future__ import annotations
import hashlib, re, subprocess, tomllib
from pathlib import Path

EXCLUDE_DIRS = {".git", "node_modules", "lib", "out", "cache", "artifacts", "build", "broadcast", "coverage", "typechain-types"}
TEST_DIRS = {"test", "tests", "script", "scripts", "mocks", "mock"}
PRAGMA = re.compile(r"pragma\s+solidity\s+([^;]+);")
IMPORT = re.compile(r"""import\s+(?:[^'"]*?\s+from\s+)?["']([^"']+)["']""")
HARDHAT_CONFIGS = ("hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs")


def detect_framework(root: Path) -> str:
    if (root / "foundry.toml").exists():
        return "foundry"
    if any((root / n).exists() for n in HARDHAT_CONFIGS):
        return "hardhat"
    return "plain"


def _foundry_config(root: Path) -> dict:
    try:
        cfg = tomllib.loads((root / "foundry.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return (cfg.get("profile") or {}).get("default") or {}


def _hardhat_text(root: Path) -> str:
    for n in HARDHAT_CONFIGS:
        if (root / n).exists():
            return (root / n).read_text(encoding="utf-8", errors="replace")
    return ""


def source_dir(root: Path, framework: str) -> str | None:
    if framework == "foundry":
        return _foundry_config(root).get("src", "src")
    if framework == "hardhat":
        m = re.search(r"sources\s*:\s*[\"']([^\"']+)[\"']", _hardhat_text(root))
        return m[1].lstrip("./") if m else "contracts"
    return None


def requested_solc(root: Path, framework: str) -> str | None:
    """Compiler version pinned by project configuration, if any."""
    if framework == "foundry":
        cfg = _foundry_config(root)
        v = cfg.get("solc") or cfg.get("solc_version")
        return str(v) if v else None
    if framework == "hardhat":
        m = re.search(r"(?:version|solidity)\s*:\s*[\"'](\d+\.\d+\.\d+)[\"']", _hardhat_text(root))
        return m[1] if m else None
    return None


def remappings(root: Path, framework: str) -> list[str]:
    out: list[str] = []
    f = root / "remappings.txt"
    if f.exists():
        out += [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    if framework == "foundry":
        out += [str(r) for r in _foundry_config(root).get("remappings", [])]
    return sorted(set(out))


def list_sources(root: Path, base: Path, include_tests: bool) -> list[Path]:
    skip = set(EXCLUDE_DIRS) | (set() if include_tests else TEST_DIRS)
    found = []
    for p in sorted(base.rglob("*.sol")):
        rel_parts = p.relative_to(root).parts[:-1]
        if any(part in skip for part in rel_parts):
            continue
        found.append(p)
    return found


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def parse_source(p: Path) -> tuple[str | None, list[str]]:
    text = p.read_text(encoding="utf-8", errors="replace")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    pr = PRAGMA.search(text)
    return (pr[1].strip() if pr else None), IMPORT.findall(text)


def git_revision(root: Path) -> dict | None:
    def run(*args: str) -> str | None:
        try:
            r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout.strip() if r.returncode == 0 else None
    top = run("rev-parse", "--show-toplevel")
    commit = run("rev-parse", "HEAD")
    if not top or not commit:
        return None
    status = run("status", "--porcelain", "--", str(root))
    return {"vcs": "git", "commit": commit, "dirty": bool(status)}
