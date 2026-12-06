import copy, json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from playops_analyzer.cli import build_graph
from playops_analyzer.extract import Extractor

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "examples"
SCHEMA = json.loads((ROOT / "schema" / "graph.v0.2.schema.json").read_text())


def normalise(g: dict) -> dict:
    g = copy.deepcopy(g)
    g["project"].pop("revision", None)
    g["project"]["solc"].pop("binary", None)
    return g


def generate(name: str, solc: str) -> dict:
    mdir = EX / name
    return build_graph(json.loads((mdir / "manifest.json").read_text()), mdir, solc)


@pytest.fixture(scope="module")
def graphs(solc):
    return {n: generate(n, solc) for n in ("vault", "protocol")}


@pytest.mark.parametrize("name", ["vault", "protocol"])
def test_matches_committed_golden_graph(graphs, name):
    """examples/<name>/graph.json is the reviewed expected output. Regenerate deliberately when the IR changes."""
    golden = json.loads((EX / name / "graph.json").read_text())
    assert normalise(graphs[name]) == normalise(golden)


@pytest.mark.parametrize("name", ["vault", "protocol"])
def test_conforms_to_schema(graphs, name):
    Draft202012Validator(SCHEMA).validate(graphs[name])


def test_no_dangling_references(graphs):
    for g in graphs.values():
        ids = {n["id"] for n in g["nodes"]}
        assert all(e["from"] in ids and e["to"] in ids for e in g["edges"])
        assert not [d for d in g["diagnostics"] if d["level"] == "error"]


def edge(g, kind, src, dst):
    return next(e for e in g["edges"] if e["kind"] == kind and e["from"] == src and e["to"] == dst)


def test_interface_call_is_inferred_to_the_implementer(graphs):
    e = edge(graphs["protocol"], "external_call", "fn:Staking.stake(uint256)", "fn:Token.transferFrom(address,address,uint256)")
    assert e["provenance"] == "inferred" and e["via"] == "interface" and e["interface"] == "IToken"


def test_public_getter_call_is_resolved_to_the_state_variable(graphs):
    e = edge(graphs["protocol"], "external_call", "fn:Governance.propose(string)", "var:Staking.staked")
    assert e["provenance"] == "resolved" and e["via"] == "getter"


def test_low_level_call_is_unresolved(graphs):
    e = edge(graphs["vault"], "external_call", "fn:Vault.withdraw(uint256)", "ext:msg.sender")
    assert e["provenance"] == "unresolved" and e["sends_value"] is True


def test_guards_and_state_access_are_extracted(graphs):
    g = graphs["vault"]
    assert edge(g, "guarded_by", "fn:Vault.withdraw(uint256)", "mod:Vault.whenNotPaused")["provenance"] == "resolved"
    assert edge(g, "writes", "fn:Vault.deposit()", "var:Vault.balances")
    assert edge(g, "emits", "fn:Vault.withdraw(uint256)", "event:Vault.Withdrawn")


def test_statement_order_is_preserved(graphs):
    """Write precedes the value-sending call inside withdraw: ordering is what a simulation needs."""
    fn = next(n for n in graphs["vault"]["nodes"] if n["id"] == "fn:Vault.withdraw(uint256)")
    write_step = next(s["id"] for s in fn["steps"] if "var:Vault.balances" in s["writes"])
    call_step = next(s["id"] for s in fn["steps"] if s["external_calls"])
    assert write_step < call_step


def test_ids_do_not_depend_on_paths_or_run_order(graphs):
    for g in graphs.values():
        for n in g["nodes"]:
            assert "/" not in n["id"] and "\\" not in n["id"]
        assert [n["id"] for n in g["nodes"]] == sorted(n["id"] for n in g["nodes"])


def test_generation_is_deterministic(solc):
    assert normalise(generate("protocol", solc)) == normalise(generate("protocol", solc))


def test_detectors_and_vulnerability_vocabulary_are_absent(graphs):
    text = json.dumps(graphs).lower()
    for word in ("vulnerab", "severity", "exploit", "detector", "reentran"):
        assert word not in text


def test_conflicting_declarations_are_reported():
    ex = Extractor(Path("."))
    ex.add_node({"id": "fn:A.f()", "type": "function", "x": 1})
    ex.add_node({"id": "fn:A.f()", "type": "function", "x": 2})
    assert any(d["code"] == "conflicting_node" for d in ex.diagnostics)
    ex2 = Extractor(Path("."))
    ex2.add_node({"id": "fn:A.f()", "type": "function", "x": 1})
    ex2.add_node({"id": "fn:A.f()", "type": "function", "x": 1})
    assert not ex2.diagnostics
