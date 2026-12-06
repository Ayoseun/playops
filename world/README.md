# playops-world

Turns a PlayOps code graph (from `playops-analyzer`) into a deterministic world layout (JSON). A renderer, such as the three.js client, consumes that JSON. This package contains no rendering and no vulnerability logic.

```
graph.json --> load + validate --> classify --> layout districts --> pack world --> route links --> world.json
```

## Usage

```bash
pip install -e .[dev]
playops-world graph.json -o world.json            # layout + invariant checks
playops-world graph.json --strict                 # fail on unresolved references
playops-world graph.json --config tuning.json     # override LayoutConfig fields
pytest                                            # run tests
```

Exit codes: `0` ok, `2` bad input or config, `3` a layout invariant was violated.

## Principles

- **Faithful and neutral.** Every graph node gets exactly one world element. Archetypes come only from structural facts (visibility, mutability, types, value flow). Output never carries vulnerability labels, and a test enforces it.
- **Deterministic.** Same graph and config give byte-identical output. Input order of nodes and edges does not matter. There is no randomness.
- **Stable.** Ordering ties break by source file and line, so editing one function does not reshuffle unrelated buildings. This matters for a researcher's spatial memory.
- **Checked.** `check_world` verifies coverage, no overlaps, buildings inside districts and off streets, and that every link is orthogonal and never passes through a building.

## Layout algorithm

1. **Canonicalize** the graph: sort nodes and edges, drop duplicates, report unresolved references as diagnostics.
2. **Classify** each node into an archetype and a band.
3. **Districts** (one per contract). Lots are arranged in bands from the street front northward: *entry functions, gatehouses (modifiers), state, internal functions, events*. Within each band, lots are ordered by barycenter crossing reduction over the read/write/guard/emit/call relations.
4. **Packing.** Each band is shelf-packed into rows. Every row has a street along its south side, and every building has its door on its south face, facing that street. A spine street on the west side joins the row streets.
5. **World.** Districts are packed into rows. A district's gate sits at the south end of its spine and opens onto the avenue below its row. Avenues join a western trunk road. External call targets form an `outskirts` district on the southernmost row.
6. **Links.** Graph edges become orthogonal polylines routed along the street network: door, street, spine, gate, avenue, trunk and back. By construction they never cross building footprints.

## Archetypes

| Graph node | Rule | Archetype |
|---|---|---|
| function | constructor | `foundry` |
| function | external/public, view/pure | `kiosk` |
| function | external/public, payable | `teller` |
| function | external/public, other | `storefront` |
| function | internal/private | `back_office` |
| state variable | constant/immutable | `signpost` |
| state variable | mapping or array | `ledger` |
| state variable | other | `safe` |
| modifier | | `gatehouse` |
| event | | `bulletin_board` |
| external target | | `outpost` |
| contract | any payable function or value send | `bank` |
| contract | otherwise | `office` |

Footprint scales with the number of control-flow steps, and height with branch count. Modifiers guarding a function appear on its building as `door.gates`, in declared order.

## Output (summary)

`schema_version, graph_schema_version, source, config, bounds, districts[], avenues[], trunk, buildings[], links[], diagnostics[]`

Buildings carry `graph_id`, so a simulation or renderer can look up the full detail (steps, calls, state access) in the original graph. Coordinates are metres on the x/z plane, with z increasing northward and doors facing south.

## Limitations (v0.1)

- Calls to other contracts are only resolved if the analyzer emits an edge between two known nodes. Today the analyzer records external call targets by expression, so they appear in `outskirts`.
- Interfaces and libraries are not districts.
- Layout is a single pass with no user-pinned positions. Pinning is planned.
- Solidity and EVM graph schema only.
