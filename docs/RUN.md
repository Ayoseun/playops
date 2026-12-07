# Running PlayOps on a project

```bash
# one-time setup (Python 3.11+)
pip install solc-select && solc-select install 0.8.20 && solc-select use 0.8.20
make install

# 1. Ingest: project -> manifest
playops-ingest path/to/project -o build/manifest.json        # a directory or a single .sol file
# 2. Analyze: manifest -> graph (structure + provenance, no vulnerability detection)
playops-analyze build/manifest.json -o build/graph.json      # --solc PATH or PLAYOPS_SOLC to pick a compiler
# 3. Layout: graph -> world
playops-world build/graph.json -o build/world.json
# 4. View: open viewer/index.html, Menu -> "Load world.json…"
```

Or run everything on the bundled examples: `make demo`.

## Execute on a real EVM
```bash
# needs Foundry's anvil on PATH (https://getfoundry.sh) or PLAYOPS_ANVIL=/path/to/anvil
playops-exec examples/scenarios/vault/reentrant.scenario.json -o build/reentrant.trace.json
```
The viewer has a Replay panel: pick an embedded scenario or "Load trace…", then play, step or scrub; the token walks the street network between buildings, pulses show reads (cyan), writes (amber) and events (purple), and reverts flash red.

A scenario lists deploys and calls (see `examples/scenarios/vault/*.scenario.json`). Actor contracts such as `ReentrantWallet.sol` sit outside the analyzed project. The trace records, in execution order: function and step entered, storage reads and writes (resolved to graph variables, including mapping keys), calls with value and result, emitted events, and reverts with reasons, all keyed by graph ID.

Other commands:

| Command | What it does |
|---|---|
| `make test` | All three test suites |
| `make viewer` | Rebuild `viewer/index.html` after editing `viewer/src/` or the examples |
| `make check` | Fail if the generated viewer or examples are out of date (used in CI) |

Compiler: the analyzer needs a `solc` that matches the project's pragma. `playops-ingest` reports the version it selected.

Limits today: Solidity/EVM only; Foundry and Hardhat projects are detected but need `forge`/`npx hardhat` installed and are untested in CI.
