# PlayOps schemas

Versioned contracts between pipeline stages. Every artifact carries a `schema_version`.

| Artifact | Producer | Consumer | Schema |
|---|---|---|---|
| Project manifest | `ingestion/` | `analyzer-engine/` | `manifest.v0.1.schema.json` |
| Code graph (IR) | `analyzer-engine/` | `world-engine/` | `graph.v0.2.schema.json` |
| World layout | `world-engine/` | `viewer/` | `world.v0.2.schema.json` |

## Versioning
`0.x`: minor bumps may add fields; consumers ignore unknown fields. A consumer rejects a different major version and warns on a newer minor one. Breaking changes bump the major number once the schema reaches 1.0.

## Stable IDs
IDs depend only on declaration names, never on file paths, ordering or line numbers:

| Prefix | Format | Example |
|---|---|---|
| `contract:` | `contract:<Name>` | `contract:Vault` |
| `fn:` | `fn:<Contract>.<name>(<types>)` | `fn:Vault.withdraw(uint256)` |
| `var:` | `var:<Contract>.<name>` | `var:Vault.balances` |
| `mod:` | `mod:<Contract>.<name>` | `mod:Vault.onlyOwner` |
| `event:` | `event:<Contract>.<name>` | `event:Vault.Deposited` |
| `ext:` | `ext:<label>` | `ext:msg.sender` |

Contract names must be unique within a project. A duplicate is reported as an error diagnostic.

## Provenance (graph edges, and nodes)
The IR never presents a guess as fact. Each edge records how it was established:

| Value | Meaning |
|---|---|
| `resolved` | Established directly from compiler or source analysis |
| `inferred` | Derived by a heuristic, e.g. an interface call mapped to the in-repo contract that implements it |
| `unresolved` | A relationship exists, but its target is not known statically (low-level calls, interface with no in-repo implementer) |
| `runtime_observed` | Confirmed by an execution trace (reserved for the execution engine) |

World links inherit the weakest provenance of the edges they merge.

## Not yet in the IR
Structs, enums, errors, proxy/upgrade relationships, function overrides and library bodies are not extracted yet.
