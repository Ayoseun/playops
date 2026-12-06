import json, os, subprocess
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from playops_ingestion import build_manifest
from playops_ingestion import solc as S

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "schema" / "manifest.v0.1.schema.json").read_text())
SRC = "// SPDX-License-Identifier: MIT\npragma solidity {p};\n{imports}\ncontract {n} {{}}\n"


def write(p: Path, name: str, pragma="^0.8.20", imports=""):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(SRC.format(p=pragma, imports=imports, n=name))


def test_examples_conform_and_match_committed_manifests():
    for ex in ("vault", "protocol"):
        m = build_manifest(ROOT / "examples" / ex, relative_to=ROOT / "examples" / ex)
        Draft202012Validator(SCHEMA).validate(m)
        committed = json.loads((ROOT / "examples" / ex / "manifest.json").read_text())
        m["revision"] = committed["revision"] = None  # depends on the checkout
        committed["sources"] = [s for s in committed["sources"]]
        assert {k: m[k] for k in m if k != "root"} == {k: committed[k] for k in committed if k != "root"}


def test_plain_project_entrypoints_follow_imports(tmp_path):
    write(tmp_path / "A.sol", "A", imports='import "./B.sol";')
    write(tmp_path / "B.sol", "B", imports='import {C} from "./sub/C.sol";')
    write(tmp_path / "sub" / "C.sol", "C")
    write(tmp_path / "D.sol", "D")
    m = build_manifest(tmp_path)
    assert m["framework"] == "plain"
    assert m["entrypoints"] == ["A.sol", "D.sol"]
    assert {s["path"]: s["imports"] for s in m["sources"]}["B.sol"] == ["sub/C.sol"]


def test_excludes_dependencies_and_tests_by_default(tmp_path):
    write(tmp_path / "contracts" / "Real.sol", "Real")
    write(tmp_path / "node_modules" / "dep" / "Dep.sol", "Dep")
    write(tmp_path / "lib" / "forge-std" / "Std.sol", "Std")
    write(tmp_path / "test" / "Real.t.sol", "RealTest")
    assert [s["path"] for s in build_manifest(tmp_path)["sources"]] == ["contracts/Real.sol"]
    assert len(build_manifest(tmp_path, include_tests=True)["sources"]) == 2


def test_foundry_detection_src_dir_and_pinned_solc(tmp_path):
    (tmp_path / "foundry.toml").write_text('[profile.default]\nsrc = "contracts"\nsolc = "0.8.24"\nremappings = ["@oz/=lib/oz/"]\n')
    write(tmp_path / "contracts" / "V.sol", "V", pragma="^0.8.20")
    write(tmp_path / "src" / "Ignored.sol", "Ignored")
    m = build_manifest(tmp_path)
    assert m["framework"] == "foundry"
    assert [s["path"] for s in m["sources"]] == ["contracts/V.sol"]
    assert m["solc"]["requested"] == "0.8.24" and m["solc"]["selected"] == "0.8.24"
    assert m["remappings"] == ["@oz/=lib/oz/"]


def test_hardhat_detection(tmp_path):
    (tmp_path / "hardhat.config.js").write_text('module.exports = { solidity: { version: "0.8.19" } };')
    write(tmp_path / "contracts" / "H.sol", "H", pragma=">=0.8.0 <0.9.0")
    m = build_manifest(tmp_path)
    assert m["framework"] == "hardhat" and m["solc"]["selected"] == "0.8.19"


def test_pin_that_violates_pragma_warns(tmp_path):
    (tmp_path / "foundry.toml").write_text('[profile.default]\nsolc = "0.7.6"\n')
    write(tmp_path / "src" / "V.sol", "V", pragma="^0.8.20")
    assert any(d["code"] == "solc_pin_mismatch" for d in build_manifest(tmp_path)["diagnostics"])


@pytest.mark.parametrize("pragmas,expected", [
    (["^0.8.20"], "0.8.20"), (["^0.8.0", "^0.8.20"], "0.8.20"), ([">=0.6.0 <0.9.0", "0.8.4"], "0.8.4"),
    ([">0.8.0"], "0.8.1"), (["~0.7.6"], "0.7.6"),
])
def test_solc_selection(pragmas, expected):
    v, d = S.select(pragmas)
    assert v == expected and not d


def test_solc_conflict_is_an_error():
    v, d = S.select(["^0.7.0", "^0.8.0"])
    assert any(x["code"] == "solc_conflict" and x["level"] == "error" for x in d)


def test_manifest_is_deterministic(tmp_path):
    write(tmp_path / "A.sol", "A")
    write(tmp_path / "B.sol", "B")
    assert build_manifest(tmp_path) == build_manifest(tmp_path)


def test_git_revision_recorded(tmp_path):
    write(tmp_path / "A.sol", "A")
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    run = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True, env=env)
    run("init", "-q"); run("add", "."); run("commit", "-q", "-m", "x")
    r = build_manifest(tmp_path)["revision"]
    assert r["vcs"] == "git" and len(r["commit"]) == 40 and r["dirty"] is False
    (tmp_path / "A.sol").write_text("// changed\n")
    assert build_manifest(tmp_path)["revision"]["dirty"] is True


def test_errors_for_bad_input(tmp_path):
    with pytest.raises(FileNotFoundError):
        build_manifest(tmp_path / "nope")
    (tmp_path / "x.txt").write_text("hi")
    with pytest.raises(ValueError):
        build_manifest(tmp_path / "x.txt")
    assert any(d["code"] == "no_sources" for d in build_manifest(tmp_path)["diagnostics"])
