#!/usr/bin/env python3
"""Build viewer/index.html from the engine base (poc-base.html), engine.js, loop.js and example worlds.

Usage (from repo root): python viewer/src/assemble.py [world.json ...]
With no arguments it embeds every examples/*/world.json.
"""
import json, re, sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent.parent
base = (SRC / "poc-base.html").read_text(encoding="utf-8")
L = base.split("\n")
seg = lambda a, b: "\n".join(L[a - 1:b])

assert L[53].startswith('<script type="module">') and L[198].strip().startswith("CITY.lots.forEach")
assert L[258].strip().startswith("const WK=") and L[276].startswith("const RV=") and L[287].startswith("const P=")

head = seg(1, 36).replace("ZeroLend #28912", "PlayOps").replace("ZeroLend", "PlayOps")
ui = '''<body>
<div id="cv"></div><div id="err" class="g"></div>
<div id="top" class="g"><b>PlayOps</b><span id="bc"></span></div>
<button id="mb" class="g" aria-label="Menu">☰</button>
<div id="menu" class="g">
 <div><h6>World</h6><div class="seg" id="ws"></div><div class="seg" style="margin-top:6px"><button type="button" onclick="document.getElementById('wf').click()">Load world.json…</button></div><input id="wf" type="file" accept=".json,application/json" style="display:none"></div>
 <div><h6>Lens</h6><div class="seg" id="lens"><button data-l="all" class="on">All</button><button data-l="state">State</button><button data-l="calls">Calls</button><button data-l="gates">Gates</button></div></div>
 <div><h6>Camera</h6><div class="seg" id="cams"><button data-c="overview">Overview</button><button data-c="street">Street</button><button data-c="plan">Plan</button></div></div>
 <div><h6>Time of day</h6><input id="tod" type="range" min="-8" max="40" value="14" style="width:100%"></div>
 <div><h6>Scene</h6><div class="seg"><button id="brain">Rain</button><button id="bfog">Haze</button><button id="bq">Quality: High</button><button id="blab" class="on">Labels</button><button id="bcode">Info</button></div></div>
 <div style="font-size:10px;opacity:.55">C info · L labels · P plan · G fps</div>
</div>
<div id="leg" class="g"></div>
<div id="bar"><div id="cap" class="g"></div></div>
<div id="co" class="g"><b id="cot"></b><span id="cos"></span></div>
<aside id="dr" class="g"></aside>
'''
ren = seg(90, 113).replace("multiplyScalar(140));", "multiplyScalar(140*SS)).add(sun.target.position);").replace("const hemi=new THREE.HemisphereLight", "let SS=1;const hemi=new THREE.HemisphereLight", 1)
assert "multiplyScalar(140*SS)" in ren and "let SS=1" in ren
rib = seg(277, 287).replace("/l*.8", "/l*.45")
car = re.search(r"function car\(col\)\{.*?\n(?=const cars=)", base, re.S).group(0)


def slim(p):
    w = json.loads(Path(p).read_text())
    return {"source": w["source"], "bounds": w["bounds"], "trunk": w["trunk"], "avenues": w["avenues"],
            "districts": [{"id": d["id"], "graph_id": d["graph_id"], "name": d["name"], "archetype": d["archetype"], "rect": d["rect"], "spine": d["spine"], "gate": [d["gate"]["x"], d["gate"]["z"]], "streets": d["streets"], "row": d["row"]} for d in w["districts"]],
            "buildings": [{k: b[k] for k in ("graph_id", "district", "archetype", "rect", "height", "door", "label", "attrs", "location")} for b in w["buildings"]],
            "links": [{"kind": l["kind"], "from": l["from"], "to": l["to"], "provenance": l.get("provenance", "resolved"), "path": l["path"]} for l in w["links"]]}


files = [Path(a) for a in sys.argv[1:]] or sorted((ROOT / "examples").glob("*/world.json"))
worlds = {(f.resolve().parent.name if f.name == "world.json" else f.stem.replace(".world", "")).title(): slim(f) for f in files}
data = "const WORLDS=" + json.dumps(worlds, separators=(",", ":")) + ";"
KEEP = ("n", "kind", "depth", "fn", "step", "line", "var", "keys", "value", "event", "name", "to", "to_fn", "to_contract", "success", "reason", "op")
traces = []
for tp in sorted((ROOT / "examples" / "scenarios").glob("*/*.trace.json")):
    t = json.loads(tp.read_text())
    traces.append({"scenario": t["scenario"], "graph": t["graph"], "schema_version": t["schema_version"], "actors": t["actors"], "instances": t["instances"],
                   "steps": [{**{k: s[k] for k in ("id", "do", "status", "gas_used", "balances")}, "events": [{k: e[k] for k in KEEP if k in e} for e in s["events"]]} for s in t["steps"]]})
data += "\nconst TRACES=" + json.dumps(traces, separators=(",", ":")) + ";"
out = "\n".join([head, ui, seg(54, 69), ren, seg(114, 153), seg(176, 198), L[258], rib, car, data,
                 (SRC / "engine.js").read_text(), (SRC / "replay-core.js").read_text(), (SRC / "replay.js").read_text(), seg(389, 412), (SRC / "loop.js").read_text()])
out = out.replace("buildWorld(WORLDS[Object.keys(WORLDS)[0]]);applyTier", "buildWorld(WORLDS[Object.keys(WORLDS)[0]]);window.__pw=1;applyTier")
out = out.replace("</body>", '<script>setTimeout(function(){if(!window.__pw){var t=document.getElementById("err");if(t&&!t.textContent){t.textContent="The 3D engine did not start. It loads three.js from cdn.jsdelivr.net, so check that this network allows it, then reload.";t.style.display="block"}}},7000)</script>\n</body>')
(ROOT / "viewer/index.html").write_text(out, encoding="utf-8")
print(f"wrote viewer/index.html ({len(out)//1024} KB) with worlds: {', '.join(worlds)}; {len(traces)} traces")
