import random


def synthetic_graph(contracts=6, fns=60, vars_=15, seed=7):
    """Deterministic synthetic graph shaped like analyzer output."""
    rnd = random.Random(seed)
    nodes, edges = [], []
    for c in range(contracts):
        cn = f"C{c}"
        cid = f"contract:{cn}"
        nodes.append({"id": cid, "type": "contract", "name": cn, "inherits": [f"C{c-1}"] if c % 3 == 1 else [],
                      "location": {"file": f"{cn}.sol", "start": 1, "end": 500}})
        vids = []
        for v in range(vars_):
            vid = f"var:{cn}.v{v}"
            vids.append(vid)
            nodes.append({"id": vid, "type": "state_variable", "name": f"v{v}", "contract": cn,
                          "var_type": rnd.choice(["uint256", "mapping(address => uint256)", "address", "uint256[]"]),
                          "visibility": "internal", "constant": v == 0, "immutable": False,
                          "location": {"file": f"{cn}.sol", "start": 10 + v, "end": 10 + v}})
        mods = []
        for m in range(3):
            mid = f"mod:{cn}.m{m}"
            mods.append((mid, f"m{m}"))
            nodes.append({"id": mid, "type": "modifier", "name": f"m{m}", "contract": cn,
                          "location": {"file": f"{cn}.sol", "start": 40 + m * 5, "end": 44 + m * 5},
                          "steps": [{"id": 0, "kind": "ENTRYPOINT", "next": [1]}, {"id": 1, "kind": "IF", "next": [2, 3]},
                                    {"id": 2, "kind": "EXPRESSION", "next": []}, {"id": 3, "kind": "EXPRESSION", "next": []}]})
        evs = []
        for e in range(2):
            eid = f"event:{cn}.E{e}"
            evs.append(eid)
            nodes.append({"id": eid, "type": "event", "name": f"E{e}", "contract": cn, "params": []})
        fids = []
        for f in range(fns):
            fid = f"fn:{cn}.f{f}()"
            fids.append(fid)
            vis = rnd.choice(["external", "public", "internal", "private"])
            mut = rnd.choice(["view", "nonpayable", "nonpayable", "payable"]) if vis in ("external", "public") else "nonpayable"
            nsteps = rnd.randint(1, 30)
            steps = [{"id": i, "kind": "EXPRESSION", "next": [i + 1] if i < nsteps - 1 else [],
                      "sends_value": i == 3 and f % 11 == 0} for i in range(nsteps)]
            gm = rnd.sample(mods, rnd.randint(0, 2))
            nodes.append({"id": fid, "type": "function", "name": f"f{f}", "signature": f"f{f}()", "contract": cn,
                          "kind": "constructor" if f == 0 else "function", "visibility": vis, "mutability": mut,
                          "modifiers": [n for _, n in gm], "steps": steps,
                          "location": {"file": f"{cn}.sol", "start": 100 + f * 6, "end": 104 + f * 6}})
            for mid, _ in gm:
                edges.append({"from": fid, "to": mid, "kind": "guarded_by"})
            for v in rnd.sample(vids, rnd.randint(0, 4)):
                edges.append({"from": fid, "to": v, "kind": rnd.choice(["reads", "writes"]), "step": rnd.randrange(nsteps)})
            if rnd.random() < .3:
                edges.append({"from": fid, "to": rnd.choice(evs), "kind": "emits", "step": 0})
            if rnd.random() < .15:
                edges.append({"from": fid, "to": f"ext:target{rnd.randrange(8)}", "kind": "external_call", "step": 1,
                              "via": "high_level", "sends_value": False})
        for fid in fids:
            if rnd.random() < .4:
                edges.append({"from": fid, "to": rnd.choice(fids), "kind": "calls", "step": 2})
    for t in range(8):
        nodes.append({"id": f"ext:target{t}", "type": "external_target", "name": f"target{t}"})
    return {"schema_version": "0.1", "source": "synthetic", "nodes": nodes, "edges": edges}
