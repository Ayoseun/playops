# PlayOps

**Audit smart contracts by exploring them as an open world.**

PlayOps turns a smart contract repository into a navigable, interactive
3D environment. Security researchers explore the protocol as an avatar:
contracts become buildings, functions become rooms or operational
spaces, access controls become gates, and value flows become roads,
transfers, and vault movements.

The goal is not to make vulnerabilities visible in advance. PlayOps
presents a faithful, neutral representation of the system. Researchers
form hypotheses, construct adversarial scenarios, perform actions, and
observe what the underlying contract execution actually does.

> **Project status:** Proof of concept. The current prototype is a
> hand-built Three.js city (`zerolend-28912-city.html`) that visualizes
> a protocol and replays an attack loop. Automated repository ingestion,
> code-graph generation, procedural world generation, and
> execution-backed interaction are planned capabilities, not yet implied
> by the prototype.

------------------------------------------------------------------------

## Contents

-   [Vision](#vision)
-   [Product principles](#product-principles)
-   [What PlayOps is](#what-playops-is)
-   [How it works](#how-it-works)
-   [System architecture](#system-architecture)
-   [Code intelligence and intermediate
    representation](#code-intelligence-and-intermediate-representation)
-   [Execution and simulation](#execution-and-simulation)
-   [World model and metaphors](#world-model-and-metaphors)
-   [Actors and adversarial research](#actors-and-adversarial-research)
-   [Researcher workflow](#researcher-workflow)
-   [Game-changing capabilities](#game-changing-capabilities)
-   [Current proof of concept](#current-proof-of-concept)
-   [Roadmap and engineering todos](#roadmap-and-engineering-todos)
-   [Technical risks and design
    decisions](#technical-risks-and-design-decisions)
-   [Initial acceptance criteria](#initial-acceptance-criteria)
-   [Technology direction](#technology-direction)
-   [Non-goals](#non-goals)
-   [License](#license)

------------------------------------------------------------------------

## Vision

Smart contract auditing requires researchers to reconstruct a protocol's
architecture, permissions, state transitions, external dependencies, and
economic flows from source code and execution traces. That
reconstruction places a significant cognitive burden on the researcher.

PlayOps makes this system spatial and interactive.

A researcher loads a repository. PlayOps analyzes its structure, builds
a model of its contracts and relationships, and generates a world from
that model. The researcher enters the world, takes on different actor
identities, interacts with protocol operations, and observes
execution-backed outcomes.

**PlayOps is a smart contract security research environment with a
game-like interface. It is not a game that merely depicts code.**

### Example: investigating a withdrawal flow

A contract that holds pooled user funds is represented as a bank, with
its assets represented by a vault.

A researcher may:

1.  Enter the bank and initiate a withdrawal.
2.  Observe the withdrawal operation as it executes.
3.  Interact with an external contract involved in the call.
4.  Attempt to call back into the bank before the original operation
    completes.
5.  Observe whether the second operation succeeds, reverts, or changes
    state.

If the implementation is vulnerable to reentrancy, the execution engine
should reproduce the behavior because it is executing the contract's
actual semantics in a controlled environment. If it is not vulnerable,
the attempted sequence should fail for the same reason it would fail in
the execution environment.

The world must not decide whether an action is valid. The execution
engine does.

------------------------------------------------------------------------

## Product principles

### 1. Neutral world, not vulnerability heatmap

The generated world must represent the codebase as it is. It must not
rearrange itself around suspected vulnerabilities, mark suspicious
functions, or guide researchers toward predetermined findings.

Static analysis findings may be available through a separate, explicitly
selected analysis view, but they must not silently alter the neutral
world.

### 2. Execution is the source of truth

The visualization is a projection of the contract model and execution
results. It must never become a second implementation of contract logic.

If a door opens, a vault changes, or an actor is denied access, that
outcome must be grounded in an execution result or a clearly identified
visualization rule.

### 3. Preserve traceability

Every generated object and interaction should be traceable to source
code and a stable code-graph identifier. Researchers must be able to
move from a world object to the relevant contract, function, source
location, and execution trace.

### 4. Separate structure from behavior

The structural model describes what exists in the repository and how
components relate. The execution model describes what happens when
transactions run. These are related but distinct models.

### 5. Researcher agency

PlayOps should help researchers investigate their own hypotheses. It
should not replace their judgment with automated vulnerability labels or
scripted conclusions.

### 6. Reproducibility

A research sequence should be replayable from a known initial state,
actor configuration, block context, and ordered transaction set.

------------------------------------------------------------------------

## What PlayOps is

PlayOps combines four capabilities:

-   **Code intelligence:** understand contracts, functions, storage,
    modifiers, calls, and value flows.
-   **World generation:** transform the structural model into a
    navigable spatial environment.
-   **Execution-backed interaction:** run real contract behavior in a
    controlled local environment.
-   **Research tooling:** let researchers create actors, test
    hypotheses, inspect traces, annotate findings, and replay scenarios.

It is not intended to replace static analyzers, fuzzers, symbolic
execution engines, or formal verification. Those tools can complement
PlayOps and provide additional analysis evidence.

------------------------------------------------------------------------

## How it works

``` text
Repository
    |
    v
Ingestion and build discovery
    |
    v
Parsing and semantic analysis
    |
    v
Normalized code graph / intermediate representation
    |
    +------------------------------+
    |                              |
    v                              v
World generation              Execution environment
    |                              |
    v                              v
Playable world <---------- Execution events and state diffs
    |
    v
Researcher actions, observations, notes, and replay
```

1.  **Ingest:** Load a repository, identify supported languages, build
    configuration, dependencies, compiler versions, and contract entry
    points.
2.  **Parse and analyze:** Extract declarations and relationships using
    language-aware parsers and security-analysis tooling.
3.  **Normalize:** Convert tool-specific output into a versioned PlayOps
    intermediate representation (IR).
4.  **Generate:** Create a deterministic world layout from the
    structural graph.
5.  **Initialize execution:** Compile or load the relevant artifacts and
    configure accounts, balances, storage, block context, and external
    dependencies.
6.  **Explore:** Researchers interact with the world as actors.
7.  **Execute:** Actions become transactions or transaction sequences in
    the execution environment.
8.  **Reflect:** Execution traces, events, state changes, reverts, and
    gas results are projected back into the world and research timeline.

------------------------------------------------------------------------

## System architecture

PlayOps should be divided into independently testable subsystems.

### 1. Repository ingestion

Responsibilities:

-   Accept a local repository or supported archive.
-   Identify Solidity projects and build systems.
-   Detect compiler versions, remappings, dependencies, and build
    profiles.
-   Discover contracts, interfaces, libraries, proxies, and test
    fixtures.
-   Preserve source paths, source hashes, and build metadata.
-   Produce actionable diagnostics when a repository cannot be built or
    analyzed.

Initial scope should focus on Solidity and EVM repositories. Support for
other ecosystems should follow only after the EVM workflow is reliable.

### 2. Code intelligence engine

Responsibilities:

-   Parse source files and compiler output.
-   Extract contracts, functions, modifiers, events, errors, structs,
    enums, and state variables.
-   Identify reads and writes to state.
-   Resolve internal calls and statically identifiable external calls.
-   Identify authorization checks and modifier application.
-   Record inheritance, interfaces, libraries, proxy relationships, and
    dependencies.
-   Preserve source spans and links to original code.
-   Represent uncertainty when static resolution is incomplete.

Potential tools include Tree-sitter for parsing infrastructure, the
Solidity compiler AST for Solidity-specific structure, and Slither for
semantic and security-oriented analysis. No single parser or analyzer
should be treated as a complete source of truth.

### 3. Normalized code graph / intermediate representation

The IR is the contract between analysis, world generation, execution,
and research tooling.

It should be versioned, deterministic where possible, and independent of
any one parser.

Core node types:

-   Repository and source file
-   Contract, interface, and library
-   Function, modifier, event, and error
-   State variable and storage location
-   External dependency and external call
-   Role, authorization condition, and access boundary
-   Proxy and implementation relationship
-   Token, asset, and value-flow endpoint

Core edge types:

-   Declares
-   Inherits
-   Calls
-   Reads
-   Writes
-   Emits
-   Guards
-   Transfers value to
-   Delegates execution to
-   Implements or overrides
-   Depends on

Each node should have a stable identifier, source location where
applicable, and provenance describing how it was discovered. The IR
should distinguish confirmed relationships from inferred or unresolved
relationships.

Example (illustrative schema, not a final contract):

``` json
{
  "schema_version": "0.1.0",
  "repository": {
    "name": "example-lending-protocol",
    "revision": "git-commit-sha"
  },
  "contracts": [
    {
      "id": "contract:LendingPool",
      "name": "LendingPool",
      "source": "src/LendingPool.sol",
      "functions": [
        {
          "id": "function:LendingPool.withdraw",
          "name": "withdraw",
          "visibility": "external",
          "modifiers": ["nonReentrant"],
          "reads": ["state:LendingPool.balances"],
          "writes": [
            "state:LendingPool.balances",
            "state:LendingPool.totalSupply"
          ],
          "external_calls": ["call:LendingPool.tokenTransfer"],
          "source_span": {
            "start": 120,
            "end": 480
          }
        }
      ]
    }
  ]
}
```

The production schema must also represent overloads, signatures,
inheritance, dynamic calls, unresolved targets, storage layout, and
confidence/provenance. Function names alone are not unique identifiers.

### 4. World generation engine

Responsibilities:

-   Convert the IR into a deterministic spatial layout.
-   Assign world objects to graph nodes and relationships.
-   Generate navigation paths for calls and value flows.
-   Create interaction points for functions and execution boundaries.
-   Support multiple levels of detail for large repositories.
-   Preserve stable object IDs across regenerations when the underlying
    graph has not materially changed.
-   Allow a researcher to navigate from a world object to its source and
    graph representation.

The world generator must not infer vulnerability from visual placement.
Spatial organization is a representation of structure, not a security
verdict.

### 5. Execution and simulation engine

Responsibilities:

-   Execute actual EVM bytecode in a controlled local environment.
-   Configure accounts, balances, contract code, storage, and block
    context.
-   Execute single transactions and ordered multi-transaction scenarios.
-   Capture call traces, nested calls, events, reverts, gas usage, and
    state differences.
-   Support snapshots and deterministic resets.
-   Preserve caller identity, call value, call depth, transaction
    boundaries, and relevant block/environment fields.
-   Support controlled external contract behavior and
    attacker-controlled contracts.
-   Return structured execution events to the world layer.

A Rust-based EVM implementation such as REVM is a candidate for the
execution core. Anvil/Foundry can also provide a practical local
development and testing environment. The final choice should be
validated against required tracing, state-management, and integration
capabilities.

**Important:** A visual simulation that imitates expected Solidity
behavior is not sufficient. The execution engine must run the compiled
contract bytecode. Where exact behavior cannot be reproduced, PlayOps
must disclose the limitation rather than presenting an approximation as
authoritative.

### 6. World interaction client

Responsibilities:

-   Render the generated environment using Three.js.
-   Provide avatar navigation and object interaction.
-   Translate researcher actions into structured execution requests.
-   Subscribe to execution results and update the world.
-   Offer source inspection, trace inspection, and timeline controls.
-   Keep rendering concerns separate from execution and analysis logic.

### 7. Research session and evidence system

Responsibilities:

-   Store actor configurations and scenario setup.
-   Record ordered actions and transaction inputs.
-   Record execution outputs and state snapshots.
-   Allow notes and annotations to reference graph nodes, source spans,
    and execution events.
-   Replay a scenario from its initial state.
-   Export a reproducible research artifact.

------------------------------------------------------------------------

## Code intelligence and intermediate representation

The graph must describe more than a list of functions. It needs to
capture the relationships that make protocol behavior understandable.

### Required structural information

  -----------------------------------------------------------------------
  Area                                Information to capture
  ----------------------------------- -----------------------------------
  Contracts                           Name, source, inheritance,
                                      interfaces, deployed artifact

  Functions                           Signature, visibility, mutability,
                                      modifiers, source span

  State                               Variables, types, reads, writes,
                                      storage layout where available

  Calls                               Internal calls, external calls,
                                      dynamic dispatch, delegatecall

  Permissions                         Roles, modifiers, caller checks,
                                      ownership and authorization
                                      conditions

  Assets                              Token interactions, transfers,
                                      minting, burning, value endpoints

  Events                              Emitted events and the functions
                                      that emit them

  Proxies                             Proxy type, implementation, admin,
                                      upgrade relationships

  Dependencies                        Imported packages, external
                                      contracts, libraries

  Uncertainty                         Unresolved targets, inferred
                                      relationships, analysis limitations
  -----------------------------------------------------------------------

### Analysis must preserve uncertainty

Static analysis cannot always resolve dynamic behavior. For example, a
call target may depend on runtime state or a value loaded from storage.

The IR should therefore distinguish:

-   **Resolved:** directly established from compiler or source analysis.
-   **Inferred:** derived from analysis heuristics.
-   **Unresolved:** a relationship exists but its target or semantics
    are not known.
-   **Runtime-observed:** confirmed by an execution trace.

This prevents the world from presenting guesses as facts.

------------------------------------------------------------------------

## Execution and simulation

Execution fidelity is the most important technical requirement in
PlayOps.

### Execution lifecycle

A typical researcher action should follow this lifecycle:

1.  The researcher selects an actor and interacts with a function or
    operational object.
2.  PlayOps constructs a transaction request with the actor address,
    target, calldata, value, and selected environment.
3.  The execution engine runs the transaction against the current local
    state.
4.  The engine returns status, gas usage, return data, events, call
    trace, and state differences.
5.  PlayOps maps those results to the relevant graph nodes and world
    objects.
6.  The research session records the action and its outcome.

### Required execution capabilities

-   EVM bytecode execution.
-   Transaction ordering and transaction boundaries.
-   Caller, origin, call value, and nested call context.
-   Revert behavior and rollback.
-   Gas accounting.
-   Block timestamp, number, base fee, and other relevant environment
    fields.
-   Contract creation and deployment.
-   Internal calls, external calls, delegatecall, and staticcall.
-   Event logs and return data.
-   Storage reads and writes where observable.
-   State snapshots, reset, and replay.
-   Configurable external contract behavior.
-   Multi-actor transaction sequences.

### Execution fidelity boundaries

A local EVM does not automatically reproduce every production condition.
PlayOps must make environment assumptions explicit.

Examples include:

-   Chain-specific precompiles and hardfork rules.
-   External oracle values and update timing.
-   External protocol state.
-   L2-specific execution behavior.
-   Off-chain keepers, relayers, and signatures.
-   Production transaction ordering and MEV conditions.
-   Cross-chain messaging and asynchronous finality.

For these cases, the researcher should be able to configure fixtures,
fork a chain state where supported, or use explicit mocks. The interface
must identify mocked, forked, and locally deployed dependencies.

------------------------------------------------------------------------

## World model and metaphors

The world is a spatial representation of the code graph. Metaphors are
useful only when they preserve the underlying semantics.

  ------------------------------------------------------------------------
  Code concept            World representation     Notes
  ----------------------- ------------------------ -----------------------
  Contract                Building                 A distinct protocol
                                                   component

  Function                Room or operational      Each function has a
                          facility                 stable graph identity

  Function execution      Interaction or operation Triggers actual
                                                   execution

  Modifier                Access mechanism or      Represents the
                          operational constraint   condition it enforces

  `onlyOwner`             Identity-controlled gate Access depends on
                                                   caller identity

  `nonReentrant`          Temporary operation lock Represents reentrancy
                                                   state/guard behavior

  `require()`             Checkpoint or validation Failed condition
                          barrier                  produces the real
                                                   revert outcome

  State variable          Ledger, registry, or     Must link to the actual
                          stored inventory         state representation

  Mapping                 Registry or archive      Represents keyed state

  External call           Road or connection to    May lead to another
                          another building         contract or dependency

  Token balance           Vault inventory          Must reflect execution
                                                   state

  Event emission          Public announcement or   Represents an emitted
                          signal                   event

  Privileged role         Restricted district      Represents role-based
                                                   authority

  Proxy                   Building with a          Distinguishes proxy
                          replaceable              storage from
                          implementation/control   implementation code
                          layer                    

  `delegatecall`          Shared execution         Must communicate that
                          facility                 execution uses another
                                                   code context

  Oracle                  External information     Represents an external
                          station                  data dependency

  Liquidation             Auction or recovery      Represents the
                          facility                 protocol's liquidation
                                                   path

  Flash loan              Temporary credit         Represents atomic
                          facility                 borrowing and repayment
                                                   constraints
  ------------------------------------------------------------------------

The metaphor system should be extensible. A new code construct should
not require hard-coding an entire world layout.

### Spatial organization

Possible organization rules:

-   Contracts form districts or buildings.
-   Related contracts are placed near one another based on graph
    relationships.
-   Call edges become navigable connections.
-   State dependencies appear as links to shared ledgers or registries.
-   External dependencies lead beyond the protocol's main district.
-   Large systems use districts, floors, rooms, and detail levels to
    avoid overwhelming the researcher.

These are presentation rules, not vulnerability indicators.

------------------------------------------------------------------------

## Actors and adversarial research

Smart contract behavior often emerges from interactions between multiple
actors. PlayOps should model actors as first-class entities.

### Initial actor types

  Actor               Typical capabilities
  ------------------- -----------------------------------------------------
  Owner/admin         Administrative operations permitted by the contract
  User                Normal protocol operations
  Attacker            Researcher-controlled address and contracts
  Liquidator          Liquidation operations
  Oracle              Price or data updates
  External protocol   Calls and callbacks from another contract

Actor labels are conveniences, not trusted permissions. Actual
authorization must be determined by the contract's execution.

### Actor configuration

A researcher should be able to configure:

-   Address and identity.
-   Native and token balances.
-   Deployed contract code.
-   Available transaction inputs.
-   Role assignments where the protocol permits them.
-   Callback behavior for researcher-controlled contracts.
-   Transaction history.
-   Scenario-specific state.

### Adversarial contract support

The researcher should be able to deploy or configure test contracts
that:

-   Re-enter a target contract.
-   Return crafted values.
-   Revert at selected points.
-   Invoke callbacks.
-   Implement malicious token behavior.
-   Interact with multiple protocol components.

The execution engine, not a scripted visual rule, determines the
outcome.

------------------------------------------------------------------------

## Researcher workflow

A typical PlayOps session should look like this:

1.  **Load a repository:** select a supported project and inspect
    build/analyzer diagnostics.
2.  **Review the generated map:** understand contracts, dependencies,
    permissions, and major flows.
3.  **Choose an actor:** use an existing protocol role or configure a
    researcher-controlled account.
4.  **Form a hypothesis:** decide which operation or interaction to
    investigate.
5.  **Construct an action:** interact with a function, deploy an
    attacker contract, or create a transaction sequence.
6.  **Execute:** run the scenario against the local execution state.
7.  **Observe:** inspect the world response, trace, state changes,
    events, and reverts.
8.  **Investigate further:** navigate to source code and related graph
    nodes.
9.  **Record evidence:** add notes and annotations.
10. **Replay or export:** reproduce the scenario and share the evidence.

------------------------------------------------------------------------

## Game-changing capabilities

These are product opportunities beyond the minimum viable system. They
should be prioritized only after the core structural and execution
models are dependable.

### 1. Multi-actor collaborative audits

Multiple researchers join the same research session and interact with a
shared protocol state.

Potential capabilities:

-   Separate owner, user, liquidator, and attacker actors.
-   Shared world state and synchronized execution history.
-   Researcher presence and annotations.
-   Reproducible scenario handoff.

### 2. Attack scenario builder

A visual interface for composing ordered transactions and adversarial
contract behavior.

Researchers should be able to construct a scenario without needing to
write every interaction as a bespoke test, while still retaining the
option to inspect or export generated test code.

### 3. Time travel and state branching

Allow researchers to:

-   Snapshot the current state.
-   Branch multiple experiments from the same snapshot.
-   Compare outcomes.
-   Rewind to an earlier state.
-   Replay an exact sequence.

This is particularly valuable when a scenario requires several
transactions or carefully prepared state.

### 4. Execution microscope

A synchronized view of the world, call trace, source code, and storage
changes.

Selecting an execution step should reveal:

-   The executing contract and function.
-   Caller and call context.
-   Nested call relationships.
-   Storage reads and writes.
-   Emitted events.
-   Return data or revert reason.
-   Gas consumption where available.

This makes the visualization useful for serious debugging and audit
evidence, not only exploration.

### 5. Economic protocol simulation

For lending, AMM, derivatives, and other financial protocols, represent
economic state and transaction sequences.

Examples:

-   Collateral and debt positions.
-   Pool reserves and share accounting.
-   Liquidation thresholds.
-   Oracle updates.
-   Borrowing and repayment.
-   Atomic multi-protocol interactions.

Economic quantities must be derived from actual execution state or
explicitly configured fixtures, not decorative approximations.

### 6. Research replay and shareable exploit artifacts

A researcher should be able to export:

-   Repository revision and build metadata.
-   Initial state or fork reference.
-   Actor configuration.
-   Ordered transactions.
-   Execution traces and state diffs.
-   Notes and source references.

A recipient should be able to reproduce the scenario under the same
declared assumptions.

### 7. Optional analysis overlays

The neutral world remains the default. Researchers may explicitly enable
overlays for:

-   Static analyzer findings.
-   Unresolved external calls.
-   Privileged functions.
-   State-write paths.
-   High-value asset flows.
-   Test coverage or execution coverage.

These overlays must be clearly labeled as analysis metadata and must not
be confused with proof of exploitability.

### 8. AI research assistant

An optional assistant could help researchers query the code graph,
explain execution traces, summarize a scenario, or propose test
hypotheses.

It must not silently modify the world, claim a vulnerability is proven
without execution evidence, or replace reproducible tests with generated
explanations.

------------------------------------------------------------------------

## Current proof of concept

The current proof of concept is a hand-built Three.js scene:

`zerolend-28912-city.html`

It represents a protocol as a city and replays an attack loop (the
"Sybil loop") step by step.

### Prototype features

-   **Lenses:** Master plan, Permissions, and Flow views.
-   **Color coding:** cyan for reads, amber for writes, red for broken
    paths. These are prototype-specific visual conventions, not the
    neutral-world rule for generated PlayOps worlds.
-   **Patched toggle:** compare vulnerable and fixed behavior. This is a
    prototype feature and does not imply automatic patch analysis in the
    product.
-   **Playback controls:** play, step, and scrub through the attack
    timeline.
-   **Cameras:** Overview, Street, Plan, and Airport.
-   **Scene controls:** time of day, rain, and haze.
-   **Quality tiers:** auto-adjusting resolution and shadows.

Run the prototype by opening the HTML file in a modern browser. It loads
Three.js from a CDN.

### Prototype limitations

The current scene is hand-authored. It does not yet demonstrate:

-   Automatic repository parsing.
-   A normalized code graph.
-   Procedural world generation from arbitrary code.
-   Execution of arbitrary compiled contract bytecode.
-   General-purpose actor creation.
-   A reusable adversarial scenario system.
-   Reproducible research sessions across arbitrary repositories.

The prototype should be treated as a visualization and interaction
experiment, not as evidence that these backend capabilities already
exist.

------------------------------------------------------------------------

## Roadmap and engineering todos

The roadmap is deliberately staged. Each phase should produce a testable
artifact before the next phase becomes a dependency.

### Phase 0 --- Define the foundation

-   [ ] Define the first supported repository format and Solidity
    version range.
-   [ ] Select the initial sample repositories and contracts.
-   [ ] Document the current prototype's existing behavior and
    limitations.
-   [ ] Define the first version of the PlayOps IR.
-   [ ] Define stable IDs for contracts, functions, state variables, and
    graph edges.
-   [ ] Define how source locations and repository revisions are
    preserved.
-   [ ] Define the boundary between structural facts, inferred facts,
    and runtime observations.
-   [ ] Establish test fixtures for supported Solidity constructs.

**Exit criteria:** A versioned schema and a small set of sample
repositories with documented expected graph output.

### Phase 1 --- Repository ingestion and code intelligence

-   [ ] Build repository ingestion and build discovery.
-   [ ] Detect Solidity compiler configuration and dependencies.
-   [ ] Integrate Solidity AST extraction.
-   [ ] Integrate Slither or equivalent semantic analysis.
-   [ ] Extract contracts, interfaces, libraries, functions, modifiers,
    events, and errors.
-   [ ] Extract state declarations and source spans.
-   [ ] Capture inheritance and function override relationships.
-   [ ] Capture internal calls and statically resolvable external calls.
-   [ ] Capture state reads and writes where analysis can establish
    them.
-   [ ] Identify common authorization patterns.
-   [ ] Identify token transfers and other value-flow operations.
-   [ ] Record unresolved or dynamic relationships explicitly.
-   [ ] Emit normalized IR and diagnostics.
-   [ ] Add golden tests that compare generated IR against expected
    fixtures.

**Exit criteria:** A repository can be ingested and produces a
traceable, versioned structural graph without relying on hand-authored
protocol data.

### Phase 2 --- Graph validation and inspection

-   [ ] Implement graph storage and query interfaces.
-   [ ] Add graph validation for missing nodes and invalid edges.
-   [ ] Support navigation from a function to its callers and callees.
-   [ ] Support state-variable read/write queries.
-   [ ] Support permission and external-dependency queries.
-   [ ] Preserve provenance and confidence for each relationship.
-   [ ] Build a basic non-3D graph inspection view for debugging.
-   [ ] Test proxy, inheritance, overload, library, and dynamic-call
    cases.

**Exit criteria:** Researchers and developers can inspect the generated
graph and verify its relationship to source code.

### Phase 3 --- Execution engine

-   [ ] Evaluate REVM and Anvil/Foundry integration against the
    execution requirements.
-   [ ] Build a local execution service boundary.
-   [ ] Load compiled artifacts and deploy contracts.
-   [ ] Configure accounts, balances, storage, and block context.
-   [ ] Execute transactions with explicit caller, calldata, and value.
-   [ ] Capture status, return data, reverts, and gas usage.
-   [ ] Capture nested call traces.
-   [ ] Capture events and state differences.
-   [ ] Implement snapshots and deterministic reset.
-   [ ] Support ordered multi-transaction scenarios.
-   [ ] Support researcher-controlled external and attacker contracts.
-   [ ] Correlate runtime execution frames with graph nodes and source
    locations.
-   [ ] Add regression tests for reentrancy, access control, and
    oracle-dependent behavior.

**Exit criteria:** A test scenario executes compiled contract bytecode,
produces structured evidence, and can be replayed from a known state.

### Phase 4 --- Procedural world generation

-   [ ] Define a versioned mapping from IR node types to world object
    types.
-   [ ] Generate buildings and subspaces from contracts and functions.
-   [ ] Generate roads and connections from graph relationships.
-   [ ] Represent external dependencies and proxy relationships.
-   [ ] Define deterministic layout rules.
-   [ ] Assign stable graph IDs to generated world objects.
-   [ ] Add source navigation from world objects.
-   [ ] Add world levels of detail for large repositories.
-   [ ] Ensure the default generated world does not encode vulnerability
    judgments.
-   [ ] Add visual regression and graph-to-world consistency tests.

**Exit criteria:** The same IR produces a consistent, navigable world
whose objects can be traced to source and graph nodes.

### Phase 5 --- Playable interaction

-   [ ] Implement avatar movement and camera controls.
-   [ ] Implement interaction prompts for functions and operational
    objects.
-   [ ] Add actor selection and actor configuration.
-   [ ] Convert interactions into execution requests.
-   [ ] Display execution success, revert, and relevant output.
-   [ ] Reflect state changes in the world.
-   [ ] Show external calls and nested interactions.
-   [ ] Add a synchronized execution timeline.
-   [ ] Add source, call-trace, and storage-inspection panels.
-   [ ] Add accessible non-avatar alternatives for key operations.

**Exit criteria:** A researcher can enter a generated world, execute a
real transaction through an interaction, and see the resulting
execution-backed state change.

### Phase 6 --- Research tooling and adversarial scenarios

-   [ ] Add attacker-controlled contract deployment.
-   [ ] Add callback and reentrancy scenario configuration.
-   [ ] Add multi-actor transaction sequences.
-   [ ] Add state snapshots and scenario branching.
-   [ ] Add notes and annotations linked to graph nodes and source
    locations.
-   [ ] Record action history and execution evidence.
-   [ ] Replay a researcher's own scenario.
-   [ ] Export a reproducible scenario artifact.
-   [ ] Add optional, explicitly enabled static-analysis overlays.

**Exit criteria:** A researcher can construct, run, document, and
reproduce an adversarial scenario.

### Phase 7 --- Advanced research capabilities

-   [ ] Add collaborative research sessions.
-   [ ] Add synchronized multi-researcher presence.
-   [ ] Add economic protocol visualizations.
-   [ ] Add forked-chain state support where practical.
-   [ ] Add richer proxy and cross-contract execution support.
-   [ ] Add AI-assisted graph queries and trace explanations with
    evidence links.
-   [ ] Add scenario comparison and regression workflows.
-   [ ] Evaluate support for additional smart contract ecosystems.

**Exit criteria:** Advanced capabilities are backed by the same
traceable structural and execution models as the core product.

------------------------------------------------------------------------

## Technical risks and design decisions

  -----------------------------------------------------------------------
  Risk                    Why it matters          Mitigation
  ----------------------- ----------------------- -----------------------
  Static analysis is      Dynamic calls and       Preserve uncertainty;
  incomplete              runtime behavior may    combine AST, semantic
                          not be resolved         analysis, and runtime
                                                  traces

  Visualization diverges  A convincing scene      Make execution results
  from execution          could show behavior     authoritative; test
                          that did not occur      graph-to-world mappings

  EVM fidelity gaps       Chain rules,            Declare environment
                          precompiles, and        assumptions; support
                          external state affect   suitable forks and
                          outcomes                fixtures

  Large repositories      Too many objects make   Districts, filtering,
  overwhelm the world     navigation unusable     search, hierarchy, and
                                                  levels of detail

  Proxy semantics are     Storage and execution   Model proxy and
  misrepresented          context can differ      implementation
                                                  separately; correlate
                                                  delegatecall context

  Nondeterministic        Replays may produce     Record initial state,
  scenarios               different outcomes      environment, actor
                                                  inputs, and ordered
                                                  transactions

  Analysis tools disagree Different tools may     Preserve provenance and
                          resolve different       confidence rather than
                          relationships           silently merging
                                                  conflicts

  Metaphors oversimplify  Users may misunderstand Provide source-linked
  semantics               what a visual object    explanations and
                          means                   precise interaction
                                                  feedback
  -----------------------------------------------------------------------

### Important implementation rule

Do not build a second, hand-written Solidity interpreter in the world
layer. The world should issue actions to the execution system and
visualize the returned evidence. Any shortcut that simulates contract
behavior independently risks creating false confidence.

------------------------------------------------------------------------

## Initial acceptance criteria

The first meaningful end-to-end milestone should be deliberately narrow.

Given a supported Solidity repository:

1.  PlayOps ingests the repository and records its revision and build
    configuration.
2.  PlayOps generates a graph containing contracts, functions,
    modifiers, state dependencies, and identifiable calls.
3.  A generated world contains traceable objects for at least one
    contract and its functions.
4.  A researcher can select an actor and invoke a function through the
    world.
5.  The request executes compiled contract bytecode in the local EVM
    environment.
6.  The result includes success or revert status, execution trace, and
    relevant state changes.
7.  The world reflects those results without independently inventing
    contract behavior.
8.  The researcher can inspect the relevant source and replay the
    scenario from a recorded initial state.

A reentrancy demonstration is a suitable first end-to-end scenario, but
the architecture should not be hard-coded around reentrancy.

------------------------------------------------------------------------

## Technology direction

  -----------------------------------------------------------------------
  Area                    Candidate technology    Role
  ----------------------- ----------------------- -----------------------
  3D rendering            Three.js                World rendering and
                                                  interaction

  Parsing                 Tree-sitter             Parsing infrastructure
                                                  and syntax structure

  Solidity semantics      Solidity compiler AST   Compiler-aware source
                                                  representation

  Security analysis       Slither                 Solidity semantic and
                                                  security-oriented
                                                  analysis

  EVM execution           REVM                    Rust-based EVM
                                                  execution candidate

  Local                   Foundry / Anvil         Compilation,
  development/testing                             deployment, local EVM
                                                  workflows

  IR and graph            To be selected          Versioned graph
                                                  representation and
                                                  queries

  Service boundary        To be selected          Execution and analysis
                                                  service interfaces
  -----------------------------------------------------------------------

Technology choices are candidates, not fixed dependencies. Validate them
with small integration spikes before committing to a production
architecture.

### Suggested service boundaries

A practical first architecture can begin as a modular application rather
than a distributed microservice system:

-   **Ingestion/analysis module:** repository and compiler analysis.
-   **Graph module:** normalized IR, persistence, and queries.
-   **Execution module:** local EVM lifecycle and tracing.
-   **World client:** Three.js rendering and interaction.
-   **Research session module:** actors, scenarios, notes, and replay
    metadata.

Separate deployment can be introduced when performance, isolation, or
scaling requirements justify it.

------------------------------------------------------------------------

## Non-goals

PlayOps should not:

-   Present a visual metaphor as proof of a security property.
-   Claim that static analysis has discovered every relevant behavior.
-   Treat a mocked external dependency as equivalent to its production
    implementation.
-   Mark a contract safe because a particular scenario did not succeed.
-   Replace established testing, fuzzing, symbolic execution, or formal
    verification tools.
-   Hide uncertainty or execution-environment assumptions.
-   Hard-code the world around a known exploit.

------------------------------------------------------------------------

## License

TBD
