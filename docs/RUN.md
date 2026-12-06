# Running PlayOps on a contract

```bash
# 1. Install
pip install -r analyzer/requirements.txt
pip install -e world[dev]
solc-select install 0.8.20 && solc-select use 0.8.20   # match your contract's pragma

# 2. Analyze: Solidity -> graph (structure only, no vulnerability detectors)
python analyzer/analyze.py path/to/Contract.sol -o graph.json

# 3. Layout: graph -> world (deterministic, validated)
playops-world graph.json -o world.json

# 4. View: open viewer/index.html in a browser, Menu -> "Load world.json…"
```

Rebuild the viewer after editing `viewer/src/engine.js` or `loop.js`:

```bash
python viewer/src/assemble.py            # embeds examples/*.world.json
python viewer/src/assemble.py my.world.json   # embeds your own world(s)
```

Tests: `cd world && pytest`.

Current limits: single self-contained `.sol` file input, Solidity/EVM only, viewer loads three.js from a CDN.
