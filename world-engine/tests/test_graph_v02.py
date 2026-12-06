"""World generation from analyzer v0.2 graphs (examples/), provenance handling and schema conformance."""
import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from playops_world import build_world, check_world, load_graph
from playops_world.world import weakest

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "schema" / "world.v0.2.schema.json").read_text())
EXAMPLES = [ROOT / "examples" / "vault" / "graph.json", ROOT / "examples" / "protocol" / "graph.json"]


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.parent.name)
def test_example_world_valid_and_conformant(path):
    w = build_world(load_graph(path, strict=True))
    assert check_world(w) == []
    Draft202012Validator(SCHEMA).validate(json.loads(json.dumps(w.to_dict())))


def test_protocol_has_cross_district_links_with_provenance():
    w = build_world(load_graph(ROOT / "examples" / "protocol" / "graph.json", strict=True))
    bd = {b.id: b.district for b in w.buildings}
    cross = [l for l in w.links if bd[l.src] != bd[l.dst]]
    assert cross, "expected links between contracts"
    by_kind = {(l.src.split(":", 1)[1], l.dst.split(":", 1)[1]): l.provenance for l in cross if l.kind == "external_call"}
    assert by_kind[("fn:Staking.stake(uint256)", "fn:Token.transferFrom(address,address,uint256)")] == "inferred"
    assert by_kind[("fn:Governance.propose(string)", "var:Staking.staked")] == "resolved"


def test_weakest_provenance():
    assert weakest("resolved", "inferred") == "inferred"
    assert weakest("unresolved", "inferred") == "unresolved"
    assert weakest("resolved", "runtime_observed") == "resolved"


def test_three_contracts_become_three_districts_plus_no_outskirts_when_nothing_external():
    w = build_world(load_graph(ROOT / "examples" / "protocol" / "graph.json"))
    assert sorted(d.name for d in w.districts) == ["Governance", "Staking", "Token"]


def test_vault_keeps_outskirts_for_unresolved_address_call():
    w = build_world(load_graph(ROOT / "examples" / "vault" / "graph.json"))
    link = next(l for l in w.links if l.kind == "external_call")
    assert link.provenance == "unresolved"
    assert any(d.name == "outskirts" for d in w.districts)
