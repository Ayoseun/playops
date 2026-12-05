# PlayOps

**Audit smart contracts by exploring them as an open world.**

PlayOps takes a smart contract codebase and turns it into a playable 3D world. Instead of reading code, a security researcher walks through it as an avatar: functions become buildings, access controls become doors and guards, and value flows become roads and vaults. Vulnerabilities stop being abstract lines in a file and become things you can physically try to do.

> **Status:** Proof of concept. The current prototype is a hand-built 3D city (`zerolend-28912-city.html`) that visualizes a protocol and replays an attack loop. PlayOps itself will generate worlds like it automatically from any repository.

**Design principle:** The world is a faithful, neutral map of the contract. It does not flag, highlight or build itself around vulnerabilities. Finding them is the researcher's job, done by exploring and acting in the world.

---

## The idea

Auditing is mostly reading: tracing calls, state changes and permissions across many files and holding the whole system in your head. PlayOps makes that structure spatial and interactive.

A researcher loads a repository into PlayOps. PlayOps maps the entire codebase, and then builds an open world from that map. The researcher spawns into the world and investigates it hands-on.

### Example: what a researcher might try at the bank

Say users deposit funds into a contract. In PlayOps, that contract is a **bank**, and the pooled funds are the **vault**.

The world only shows the bank as it is. The researcher decides what to test. For example, they might:

1. Walk in and start a withdrawal.
2. While the bank is still processing, wedge the door open.
3. Walk back in and withdraw again, before the bank has updated its books.

If the contract is vulnerable to reentrancy, this works, because the world runs the contract's real behavior. If it isn't, the second attempt fails. Nothing in the world hints at which. You find out by trying.

---

## How it works

```
Repository  ->  Parse & map  ->  Code graph  ->  World generator  ->  Playable world
```

1. **Ingest:** Load a repository or smart contract codebase.
2. **Parse and map:** Analyze the full codebase using a parser such as Tree-sitter, or an analysis tool such as Slither. Every function, what it does, every gate, every piece of logic.
3. **Build the code graph:** Capture functions, state reads and writes, access control, external calls, value flows and call relationships.
4. **Generate the world:** Convert the graph into an open-world layout, where each function has its own representation.
5. **Explore:** The researcher plays as an avatar, probing the world for ways to break it.

---

## World metaphors

Each piece of code gets a physical counterpart. The mapping below is the working design and will evolve.

| Code concept | World representation |
|---|---|
| Contract holding funds | Bank with a vault |
| Function | Storefront, house or farmyard (one per function) |
| Access control / modifier | Locked door, guard, restricted area |
| External call | Road leading out of town |
| State variable | Ledger, sign or stored goods |
| Privileged role | Restricted district |

---

## Current prototype

The existing proof of concept is a three.js scene (`zerolend-28912-city.html`) that represents a protocol as a city and replays an attack loop (the "Sybil loop") step by step.

Features (the prototype only; some of these are hand-authored and are not part of the PlayOps design):

- **Lenses:** Master plan, Permissions and Flow views
- **Color coding:** cyan for reads, amber for writes, red for broken paths (prototype-only; PlayOps will not mark paths as broken)
- **Patched toggle:** compare vulnerable and fixed behavior (prototype-only)
- **Playback controls:** play, step and scrub through the attack timeline
- **Cameras:** Overview, Street, Plan and Airport
- **Scene controls:** time of day, rain and haze
- **Quality tiers:** auto-adjusting resolution and shadows

Run it by opening the HTML file in a modern browser. It loads three.js from a CDN.

---

## Roadmap

- [ ] Parse and map pipeline (Tree-sitter / Slither) that outputs a code graph
- [ ] Graph schema covering functions, state, gates and call flow
- [ ] Procedural world generator driven by the graph
- [ ] Avatar movement and interaction with buildings, doors and vaults
- [ ] State simulation that runs the contract's real semantics, so any behavior, including bugs, emerges from the contract itself
- [ ] Researcher tools: notes, annotations, replay of the researcher's own actions
- [ ] Support for loading arbitrary repositories

---

## Why a world?

- **Spatial memory:** People remember places and routes better than files and line numbers.
- **Whole-system view:** The call graph and permission boundaries are visible at a glance.
- **Hands-on testing:** Attack ideas become physical actions such as getting past a door, re-entering a building or draining a vault, and the world's response shows whether they work.
- **Communication:** A walkthrough is easier to show a team or a client than a stack trace.

---

## Tech

- three.js for rendering (current prototype)
- Tree-sitter and/or Slither for code analysis (planned)

---

## License

TBD
