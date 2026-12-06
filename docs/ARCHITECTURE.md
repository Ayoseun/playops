# PlayOps architecture

PlayOps turns a smart contract project into an explorable world. The pipeline has four stages. Each one reads a versioned artifact and writes another, so stages can be tested and replaced independently.

```
project dir / .sol
      |  ingestion/            discover framework, sources, imports, compiler, revision
      v
manifest.json    (schema/manifest.v0.1)
      |  analyzer-engine/      compile + extract structure; tag every relationship with provenance
      v
graph.json       (schema/graph.v0.2)       <- the IR: neutral, no vulnerability labels
      |  world-engine/         deterministic layout, archetypes, street routing, invariant checks
      v
world.json       (schema/world.v0.2)
      |  viewer/               three.js renderer (ZeroLend engine) + inspection
      v
researcher
```

## Folders

| Folder | Role | Language |
|---|---|---|
| `ingestion/` | Project discovery. Output is deterministic (no timestamps) | Python 3.11+ |
| `analyzer-engine/` | Manifest to graph. Slither provides structure only; detectors are never run | Python |
| `world-engine/` | Graph to world. Pure functions, no randomness | Python |
| `viewer/` | Renders any `world.json`. `src/` holds the engine; `index.html` is generated | JavaScript (three.js) |
| `schema/` | JSON Schemas and the ID and provenance rules | JSON |
| `examples/` | Sample projects with committed artifacts; they double as golden test fixtures | Solidity, JSON |

## Rules every stage follows
1. **Neutral.** No stage labels code as vulnerable. Researchers find problems by acting in the world.
2. **Traceable.** Every world object carries a stable graph ID and a source location.
3. **Honest about uncertainty.** Relationships are `resolved`, `inferred`, `unresolved` or `runtime_observed`.
4. **Deterministic.** Same inputs, byte-identical outputs. Input order never matters.
5. **Checked.** Schemas validate artifacts, and the layout verifies its own invariants (coverage, no overlaps, links never cross buildings).

## Not built yet
- **Execution engine** (README Phase 3): real EVM execution of compiled bytecode (Anvil/REVM), traces mapped back to graph IDs. Behavior must come from the VM, never from a reimplementation.
- **Avatar and actors** (Phase 5): movement, calling functions, wallets, and an execution timeline.
- **Ingestion depth:** Foundry/Hardhat projects are detected and handed to Slither, but that path is untested here. Remapped dependencies, proxies, structs, enums and errors are not yet in the IR.
- **Large-repo level of detail** in the viewer, and visual regression tests.
