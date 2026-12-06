import json, random, time
from pathlib import Path
import pytest
from playops_world import LayoutConfig, GraphError, load_graph, build_world, check_world
from helpers import synthetic_graph

VAULT = Path(__file__).parent / "data" / "vault.v0.1.graph.json"


def vault_world():
    return build_world(load_graph(VAULT))


def test_vault_invariants_hold():
    assert check_world(vault_world()) == []


def test_vault_archetypes_are_structural():
    w = vault_world()
    arch = {b.graph_id: b.archetype for b in w.buildings}
    assert arch["fn:Vault.deposit()"] == "teller"          # external + payable
    assert arch["fn:Vault.withdraw(uint256)"] == "storefront"
    assert arch["fn:Vault.setPaused(bool)"] == "storefront"
    assert arch["fn:Vault.constructor()"] == "foundry"
    assert arch["var:Vault.balances"] == "ledger"
    assert arch["var:Vault.owner"] == "safe"
    assert arch["mod:Vault.onlyOwner"] == "gatehouse"
    assert arch["event:Vault.Deposited"] == "bulletin_board"
    assert arch["ext:msg.sender"] == "outpost"
    assert {d.graph_id: d.archetype for d in w.districts}["contract:Vault"] == "bank"


def test_every_graph_element_is_mapped():
    g = load_graph(VAULT)
    w = build_world(g)
    built = {b.graph_id for b in w.buildings}
    expected = {i for i, n in g.nodes.items() if n["type"] != "contract"}
    assert built == expected


def test_gates_attach_to_function_doors_in_declared_order():
    w = vault_world()
    gates = {b.graph_id: b.gates for b in w.buildings}
    assert gates["fn:Vault.withdraw(uint256)"] == ["mod:Vault.whenNotPaused"]
    assert gates["fn:Vault.setPaused(bool)"] == ["mod:Vault.onlyOwner"]
    assert gates["fn:Vault.constructor()"] == []


def test_output_is_deterministic():
    a = json.dumps(vault_world().to_dict(), sort_keys=True)
    b = json.dumps(vault_world().to_dict(), sort_keys=True)
    assert a == b


def test_input_order_does_not_change_output():
    data = json.loads(VAULT.read_text())
    base = json.dumps(build_world(load_graph(data)).to_dict(), sort_keys=True)
    rnd = random.Random(1)
    for _ in range(5):
        d = json.loads(VAULT.read_text())
        rnd.shuffle(d["nodes"])
        rnd.shuffle(d["edges"])
        assert json.dumps(build_world(load_graph(d)).to_dict(), sort_keys=True) == base


def test_world_contains_no_vulnerability_vocabulary():
    text = json.dumps(vault_world().to_dict()).lower()
    for word in ("vulnerab", "severity", "exploit", "detector", "reentran"):
        assert word not in text


def test_synthetic_world_invariants():
    w = build_world(load_graph(synthetic_graph(contracts=6, fns=60)))
    assert check_world(w) == []
    assert len(w.districts) == 7  # 6 contracts + outskirts
    assert any(l.kind == "calls" for l in w.links)


def test_cross_row_links_use_avenues_and_trunk():
    cfg = LayoutConfig(world_aspect=0.3)  # force many district rows
    w = build_world(load_graph(synthetic_graph(contracts=6, fns=20)), cfg)
    assert len({d.row for d in w.districts}) > 2
    assert check_world(w) == []


def test_layout_scales():
    g = load_graph(synthetic_graph(contracts=20, fns=150, vars_=40))
    t = time.perf_counter()
    w = build_world(g)
    elapsed = time.perf_counter() - t
    assert len(w.buildings) > 3000
    assert elapsed < 30, f"layout took {elapsed:.1f}s"


def test_unresolved_edges_become_diagnostics_not_crashes():
    d = json.loads(VAULT.read_text())
    d["edges"].append({"from": "fn:Vault.deposit()", "to": "fn:Missing.nope()", "kind": "calls", "step": 1})
    w = build_world(load_graph(d))
    assert any(x.code == "unresolved_edge" for x in w.diagnostics)
    assert check_world(w) == []


def test_strict_mode_rejects_unresolved_edges():
    d = json.loads(VAULT.read_text())
    d["edges"].append({"from": "fn:Vault.deposit()", "to": "fn:Missing.nope()", "kind": "calls", "step": 1})
    with pytest.raises(GraphError):
        load_graph(d, strict=True)


def test_rejects_unsupported_schema_and_duplicate_ids():
    d = json.loads(VAULT.read_text())
    d["schema_version"] = "1.0"
    with pytest.raises(GraphError):
        load_graph(d)
    d = json.loads(VAULT.read_text())
    d["nodes"].append(dict(d["nodes"][0]))
    with pytest.raises(GraphError):
        load_graph(d)


def test_unknown_config_key_rejected():
    with pytest.raises(ValueError):
        LayoutConfig.from_dict({"nope": 1})


def test_validator_catches_a_broken_world():
    w = vault_world()
    b = w.buildings[0]
    w.buildings[1].rect = b.rect  # force overlap
    assert any(p.code == "building_overlap" for p in check_world(w))
