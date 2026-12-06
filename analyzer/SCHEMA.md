# PlayOps code graph schema (v0.1)

A neutral description of a contract codebase. It states what the code is and does.
It contains no vulnerability labels, severities or detector output.

## Top level
`{ schema_version, source, nodes: [...], edges: [...] }`

## Nodes (`type`)
| type | key fields |
|---|---|
| `contract` | `id` (`contract:<Name>`), `name`, `inherits`, `location` |
| `state_variable` | `var_type`, `visibility`, `constant`, `immutable`, `contract`, `location` |
| `function` | `signature`, `kind` (function/constructor), `visibility`, `mutability`, `params`, `returns`, `modifiers`, `location`, `steps` |
| `modifier` | `name`, `contract`, `location`, `steps` |
| `event` | `name`, `params` |
| `external_target` | `name` (the call destination expression) |

## Steps (inside functions and modifiers)
Ordered control-flow nodes. This is what the simulation uses.

`id`, `kind` (Slither node type), `line`, `reads`, `writes`, `internal_calls`,
`external_calls` (`kind`, `target`, `function`), `events`, `sends_value`,
`checks` (require/assert/revert), `next` (successor step ids).

Order of writes, external calls and checks within a function is preserved exactly.

## Edges (`kind`)
`contains`, `reads`, `writes`, `calls`, `guarded_by`, `emits`, `external_call`.
Edges from function steps carry `step` so the world can link back to the exact line.
`external_call` edges also carry `via` (high_level / low_level / native_transfer) and `sends_value`.

## Notes
- Modifier bodies are inlined by Slither into a function's steps; the modifier placeholder shows up as an internal call to `mod:...`.
- Solidity/EVM only for now.
