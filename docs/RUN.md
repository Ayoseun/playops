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

Other commands:

| Command | What it does |
|---|---|
| `make test` | All three test suites |
| `make viewer` | Rebuild `viewer/index.html` after editing `viewer/src/` or the examples |
| `make check` | Fail if the generated viewer or examples are out of date (used in CI) |

Compiler: the analyzer needs a `solc` that matches the project's pragma. `playops-ingest` reports the version it selected.

Limits today: Solidity/EVM only; Foundry and Hardhat projects are detected but need `forge`/`npx hardhat` installed and are untested in CI.
