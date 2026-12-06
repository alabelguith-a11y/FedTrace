# Graph Report - Projet_Blockchain  (2026-12-04)

## Corpus Check
- Corpus is ~31,540 words - fits in a single context window. You may not need a graph.

## Summary
- 411 nodes · 883 edges · 27 communities (17 shown, 10 thin omitted)
- Extraction: 85% EXTRACTED · 14% INFERRED · 1% AMBIGUOUS · INFERRED: 128 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Federation Core and Hashing
- Frontend Dependencies
- Presentation Concepts
- Registry ADR and Besu
- Outbox and EVM Ledger
- FastAPI Service Layer
- Ledger Verification Queries
- Contract Toolchain
- CI Workflow
- Mobile Dashboard UI
- CLI and Scripts Entry
- TypeScript Config
- Desktop Dashboard UI
- Benchmark Comparison
- Contract and Trust Boundaries
- Benchmark Protocol
- Demo Scenarios A-E
- Verifiable Explanations
- Robust Aggregation
- Audit Console Frontend
- Single-Host Custodian Model
- Registry Alternatives
- Canonicalisation Doc
- Features Doc
- Storage Hardening

## God Nodes (most connected - your core abstractions)
1. `Service` - 29 edges
2. `Unavailable` - 26 edges
3. `metadata()` - 23 edges
4. `model_hash()` - 19 edges
5. `measure()` - 18 edges
6. `digest()` - 17 edges
7. `run()` - 17 edges
8. `Store` - 16 edges
9. `EvmLedger` - 15 edges
10. `identity()` - 15 edges

## Surprising Connections (you probably didn't know these)
- `measure()` --uses--> `Unavailable`  [INFERRED]
  scripts/benchmark.py → fedtrace/ledger.py
- `test_chain_tamper_fails_closed()` --uses--> `Unavailable`  [INFERRED]
  tests/test_core.py → fedtrace/ledger.py
- `test_uncertified_and_outage_gate()` --uses--> `Unavailable`  [INFERRED]
  tests/test_core.py → fedtrace/ledger.py
- `Backend pytest results (24 passed)` --references--> `Clinic processes (3 Python processes)`  [INFERRED]
  reports/backend-tests.txt → docs/PRESENTATION.md
- `test_metadata()` --calls--> `metadata()`  [EXTRACTED]
  tests/test_core.py → fedtrace/canonical.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Parcours executable FedTrace** — docs_architecture_orchestrateur, docs_architecture_outbox, docs_architecture_porte_certification, docs_architecture_sequence_federee [EXTRACTED 1.00]
- **Adaptateurs de registre interchangeables** — readme_ledger_simulator, readme_evm_adapter, docs_adr_001_registre_registre_local_chaine, docs_adr_001_registre_contrat_evm [EXTRACTED 1.00]
- **Chaine de preuve signee et verifiable** — docs_canonicalisation_format_binaire_v1, docs_canonicalisation_signature_secp256k1, docs_canonicalisation_explication_octets_exacts, docs_fonctionnalites_certification_modeles [INFERRED 0.85]
- **Registry anchoring pipeline** — docs_presentation_outbox, docs_presentation_local_ledger, docs_presentation_evm_adapter, docs_presentation_certified_inference [EXTRACTED 1.00]
- **Aggregation comparison under poisoning** — docs_presentation_fedavg, docs_presentation_robust_aggregation, docs_rapport_poison_attack [EXTRACTED 1.00]
- **EVM validation evidence chain** — reports_contract_tests, reports_evm_run, reports_backend_tests [INFERRED 0.75]

## Communities (27 total, 10 thin omitted)

### Community 0 - "Federation Core and Hashing"
Cohesion: 0.10
Nodes (36): federation.launch_clinics, digest(), field(), metadata(), model_hash(), tensor_bytes(), aggregate(), dataset() (+28 more)

### Community 1 - "Frontend Dependencies"
Cohesion: 0.06
Nodes (37): dependencies, lucide-react@0.468.0, react@19.1.1, react-dom@19.1.1, devDependencies, @playwright/test@1.56.1, @types/react@19.1.16, @types/react-dom@19.1.9 (+29 more)

### Community 2 - "Presentation Concepts"
Cohesion: 0.07
Nodes (43): PRESENTATION (FedTrace slides), Canonical encoding FedTrace v1, Certified inference gate, Clinic processes (3 Python processes), Provenance console (React + FastAPI), Recommended demonstration flow, EVM registry adapter (Solidity FedTrace contract), FedAvg aggregation (+35 more)

### Community 3 - "Registry ADR and Besu"
Cohesion: 0.07
Nodes (33): Limite de reecriture par l'administrateur local, Besu QBFT cible de deploiement, ADR-001 Choix du registre, Registre local chaine SQLite, ARCHITECTURE schemas et sequences, Porte de certification, BENCHMARKS protocole de mesure, contracts/besu-config.toml (+25 more)

### Community 4 - "Outbox and EVM Ledger"
Cohesion: 0.11
Nodes (12): Orchestrateur Python, Outbox SQLite durable, Sequence federee avec confirmations, Reprise durable par outbox, EvmLedger, Unavailable, Outbox, main() (+4 more)

### Community 5 - "FastAPI Service Layer"
Cohesion: 0.13
Nodes (16): authorized(), benchmarks(), call(), Case, Configuration, diagnose(), execute(), experiment() (+8 more)

### Community 6 - "Ledger Verification Queries"
Cohesion: 0.13
Nodes (5): recover(), LedgerQueries, LocalLedger, validate(), connect()

### Community 7 - "Contract Toolchain"
Cohesion: 0.13
Nodes (16): input, output, devDependencies, ethers@6.15.0, ganache@7.9.2, solc@0.8.30, name, private (+8 more)

### Community 8 - "CI Workflow"
Cohesion: 0.12
Nodes (16): FEDTRACE_PYTHON, jobs, verify, name, on, env, run, uses (+8 more)

### Community 9 - "Mobile Dashboard UI"
Cohesion: 0.27
Nodes (13): FedTrace mobile dashboard screenshot, Audit console header and navigation, Clinic authorization list, Contributions and proofs table, Federated learning audit purpose, Federation activity and round progress, KPI summary cards, Latest model panel (robust aggregation) (+5 more)

### Community 10 - "CLI and Scripts Entry"
Cohesion: 0.29
Nodes (5): service(), main(), main(), main(), main()

### Community 11 - "TypeScript Config"
Cohesion: 0.17
Nodes (11): compilerOptions, allowJs, jsx, lib, module, moduleResolution, noEmit, skipLibCheck (+3 more)

### Community 12 - "Desktop Dashboard UI"
Cohesion: 0.24
Nodes (12): FedTrace Dashboard Desktop Screenshot, Clinic Authorization Status, Contributions and Proofs Table, Experiment Launcher, Federation Activity Panel, KPI Summary Cards, Latest Model Panel, Local Action Authentication (Depositary Token) (+4 more)

### Community 13 - "Benchmark Comparison"
Cohesion: 0.49
Nodes (10): Benchmark comparison chart (round duration and JSON payload), Benchmark comparison chart (round duration and signed bytes), federation_only, full_certification, global_only, Signed JSON payload per round (bytes), Durée du round (s), moyenne ± écart-type, Octets JSON signés par round (+2 more)

### Community 14 - "Contract and Trust Boundaries"
Cohesion: 0.50
Nodes (4): Contrat EVM FedTrace, Frontieres de confiance, Signature secp256k1 personal-sign, contracts/ contrat Solidity FedTrace

### Community 15 - "Benchmark Protocol"
Cohesion: 0.50
Nodes (4): Ablation modele seul, Limites de mesure, Protocole de mesure apparie, scripts.benchmark

### Community 16 - "Demo Scenarios A-E"
Cohesion: 0.50
Nodes (4): Presentation orale de cinq minutes, scripts.scenarios, Scenarios A a E, scripts/ scenarios mesures verification

## Ambiguous Edges - Review These
- `Synthetic six-variable dataset` → `Privacy limits (no DP, no secure aggregation)`  [AMBIGUOUS]
  docs/RAPPORT.md · relation: conceptually_related_to
- `federation_only` → `global_only`  [AMBIGUOUS]
  benchmarks/comparison.svg · relation: shares_data_with
- `federation_only` → `Signed JSON payload per round (bytes)`  [AMBIGUOUS]
  benchmarks/comparison.png · relation: conceptually_related_to
- `Signed JSON payload per round (bytes)` → `Number of weight and bias parameters (6 vs 600)`  [AMBIGUOUS]
  benchmarks/comparison.png · relation: conceptually_related_to
- `Simulation Disclaimer Banner` → `Verifiable Provenance Audit Purpose`  [AMBIGUOUS]
  reports/dashboard-desktop.png · relation: conceptually_related_to
- `Clinic authorization list` → `Launch experiment form`  [AMBIGUOUS]
  reports/dashboard-mobile.png · relation: conceptually_related_to

## Knowledge Gaps
- **48 isolated node(s):** `docs/RAPPORT.md (reference, hors liste)`, `frontend/ console React TypeScript`, `contracts/ contrat Solidity FedTrace`, `scripts/ scenarios mesures verification`, `scripts.validate_evm` (+43 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 124 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **10 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Adaptateur RPC EVM` connect `Registry ADR and Besu` to `Ledger Verification Queries`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `Service` (e.g. with `LocalLedger` and `Unavailable`) actually correct?**
  _`Service` has 4 INFERRED edges - model-reasoned connections that need verification._
- **What connects `docs/RAPPORT.md (reference, hors liste)`, `frontend/ console React TypeScript`, `contracts/ contrat Solidity FedTrace` to the rest of the system?**
  _48 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Federation Core and Hashing` be split into smaller, more focused modules?**
  _Cohesion score 0.09723609723609723 - nodes in this community are weakly interconnected._
- **Why does `Unavailable` connect `Outbox and EVM Ledger` to `Federation Core and Hashing`, `FastAPI Service Layer`, `Ledger Verification Queries`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Synthetic six-variable dataset` and `Privacy limits (no DP, no secure aggregation)`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._
- **What is the exact relationship between `federation_only` and `global_only`?**
  _Edge tagged AMBIGUOUS (relation: shares_data_with) - confidence is low._