import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from playops_exec.scenario import run_scenario
from playops_exec.tracer import parse_srcmap, instruction_pcs, decode_revert
from playops_exec.util import parse_value

ROOT = Path(__file__).resolve().parents[2]
SC = ROOT / "examples" / "scenarios" / "vault"
SCHEMA = json.loads((ROOT / "schema" / "execution-trace.v0.1.schema.json").read_text())
GRAPH = json.loads((ROOT / "examples" / "vault" / "graph.json").read_text())
NODE_IDS = {n["id"] for n in GRAPH["nodes"]}


@pytest.fixture(scope="module")
def basic(tools):
    return run_scenario(SC / "basic.scenario.json", *tools)


@pytest.fixture(scope="module")
def reentrant(tools):
    return run_scenario(SC / "reentrant.scenario.json", *tools)


def step(t, sid):
    return next(s for s in t["steps"] if s["id"] == sid)


def kinds(s, k):
    return [e for e in s["events"] if e["kind"] == k]


def test_traces_conform_to_schema(basic, reentrant):
    for t in (basic, reentrant):
        Draft202012Validator(SCHEMA).validate(t)


def test_every_graph_reference_exists_in_the_graph(basic, reentrant):
    for t in (basic, reentrant):
        for s in t["steps"]:
            for e in s["events"]:
                for key in ("fn", "var", "event", "to_fn"):
                    if e.get(key):
                        assert e[key] in NODE_IDS, (key, e[key])


def test_deposit_writes_the_ledger_for_the_depositor_then_the_total(basic):
    s = step(basic, "alice-deposits")
    assert s["status"] == "success" and s["fn"] == "fn:Vault.deposit()"
    writes = [(e["var"], e["keys"]) for e in kinds(s, "sstore")]
    assert [w[0] for w in writes] == ["var:Vault.balances", "var:Vault.totalDeposits"]
    assert writes[0][1][0].endswith(basic["actors"]["alice"][2:])  # mapping key is alice
    assert [e["event"] for e in kinds(s, "log")] == ["event:Vault.Deposited"]


def test_modifier_code_is_attributed_to_the_modifier(basic):
    s = step(basic, "alice-deposits")
    first = kinds(s, "sload")[0]
    assert first["fn"] == "mod:Vault.whenNotPaused" and first["var"] == "var:Vault.paused"  # packed slot disambiguated


def test_withdraw_updates_state_before_sending_value_in_real_execution(basic):
    s = step(basic, "alice-withdraws")
    order = [(e["kind"], e.get("var")) for e in s["events"] if e["kind"] in ("sstore", "call")]
    assert order == [("sstore", "var:Vault.balances"), ("sstore", "var:Vault.totalDeposits"), ("call", None)]
    call = kinds(s, "call")[0]
    assert call["to"] == "alice" and int(call["value"], 16) == parse_value("4 ether") and call["success"] is True


def test_balances_reflect_real_ether_movement(basic):
    assert basic["steps"][2]["balances"]["vault"] == str(15 * 10**18)
    assert basic["steps"][3]["balances"]["vault"] == str(11 * 10**18)


def test_overdraw_reverts_with_the_contract_reason(basic):
    s = step(basic, "alice-overdraws")
    assert s["status"] == "reverted" and kinds(s, "revert")[0]["reason"] == "insufficient"
    assert not kinds(s, "sstore")


def test_reentry_attempt_is_visible_as_nested_frames_and_fails(reentrant):
    s = step(reentrant, "wallet-attacks")
    assert s["status"] == "success"
    calls = kinds(s, "call")
    nested = [c for c in calls if c["depth"] == 3 and c["to_fn"] == "fn:Vault.withdraw(uint256)"]
    assert len(nested) == 1 and nested[0]["success"] is False
    rev = kinds(s, "revert")[0]
    assert rev["depth"] == 4 and rev["reason"] == "insufficient" and rev["fn"] == "fn:Vault.withdraw(uint256)"
    assert s["balances"]["vault"] == str(10 * 10**18)  # the vault kept alice's deposit


def test_actor_code_outside_the_project_has_no_graph_function(reentrant):
    s = step(reentrant, "wallet-attacks")
    assert any(e["depth"] == 3 and e["fn"] is None and e["kind"] == "sstore" and e["var"] is None and e["contract"] == "ReentrantWallet" for e in s["events"])


def test_helpers():
    assert parse_value("1 ether") == 10**18 and parse_value("5 gwei") == 5 * 10**9 and parse_value("0x10") == 16
    assert parse_srcmap("1:2:0;;3") == [(1, 2, 0), (1, 2, 0), (3, 2, 0)]
    assert instruction_pcs(bytes([0x60, 0x01, 0x5B, 0x00])) == {0: 0, 2: 1, 3: 2}
    assert decode_revert(bytes.fromhex("08c379a0") + bytes.fromhex("20".rjust(64, "0") + "03".rjust(64, "0") + b"abc".hex().ljust(64, "0"))) == "abc"


def test_committed_traces_match_a_fresh_run(basic):
    committed = json.loads((SC / "basic.trace.json").read_text())
    strip = lambda t: [[{k: v for k, v in e.items()} for e in s["events"]] for s in t["steps"]]
    assert strip(committed) == strip(basic)
