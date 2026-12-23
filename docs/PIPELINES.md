# FedTrace pipelines, explained simply

## The idea in one paragraph

Several clinics train one shared AI model together **without sharing their data**. Each clinic trains locally and sends only a weight update. The server merges the updates into a new model. **Every step is written to a blockchain**: each update, each merged model and each diagnosis. Anyone can later check which data produced which model, and which model produced which diagnosis. The web console shows this process live.

```
 clinics train ──► updates anchored ──► server merges ──► model anchored ──► next round
                                                                │
                                                                ▼
                                                diagnosis (only with an anchored model)
```

Sources: `fedtrace/service.py`, `fedtrace/federation.py`, `fedtrace/outbox.py`, `fedtrace/evm.py`, `fedtrace/ledger.py`, `contracts/FedTrace.sol`, `fedtrace/api.py`, `frontend/src/main.tsx`.

---

## 1. Who is involved

| Who | What they do | Key file |
|---|---|---|
| **Server** | Creates and merges the models, then signs them | `runtime/<home>/keys/server.key` |
| **Clinics 1..N** | Each trains in its own Python process and signs its update. Clinic 1 also signs diagnoses | `runtime/<home>/keys/clinic-i.key` |
| **Gateway** | The only account that may write to the contract, and the only one the validators accept transactions from. Gas is free on this private network | `runtime/besu/deployment.json` |
| **Validators 1..4** | Besu nodes in Docker. They agree on every block (QBFT) and each keeps a full copy of the chain | `runtime/besu/validator-i/` |

**Two signatures, two meanings:**
- The **author signature** (server or clinic) proves *who made the record*. The contract checks it with `ecrecover`.
- The **transaction signature** (gateway) only proves *who submitted it*.

The gateway registers new authors on the contract automatically (`setWriter`). It is therefore a trusted party. This is a known limit of the prototype.

## 2. What gets written to the chain

There are three kinds of record. Each one points to its **parent**, which forms a chain you can follow back to the start.

| Record | Made by | Points to |
|---|---|---|
| **contribution** (one clinic's update) | a clinic | the model it started from |
| **model** (the merged result of a round) | the server | the previous model + all of this round's contributions |
| **decision** (one diagnosis) | clinic 1 | the model that made it |

Each record carries a SHA-256 hash of its content. Hashes are computed over a fixed byte format (sorted JSON, plus a fixed encoding for tensors), so the same weights give the same hash on any machine.

## 3. One round, step by step

A background loop calls `Service.advance()` every second. The current step is stored in SQLite as `job.phase`.

| Phase | What happens | Moves on when |
|---|---|---|
| `root` | The server creates the initial model (round 0, weights drawn from the seed, or no tree yet for XGBoost), signs it and queues it for the chain | it is confirmed on-chain |
| `train` | One process per clinic: takes its own slice of the data, trains the chosen model (neural network, XGBoost trees or logistic regression), saves **only its update** (weight change, or new trees), hashes and signs it. With *poison* on, the last clinic sends a corrupted update (`−30 × update`) | all contributions are queued |
| `contributions` | Waits until every contribution is on-chain. Rereads them **from the chain**, rechecks each update file against its anchored hash, then merges them (see below) | the merged model is signed |
| `model` | Anchors the new model. Once confirmed, it becomes the **deployed** model, the only one allowed for diagnoses | next round → `train`, or last round → `complete` |

**How merging works:**
- `fedavg`: keeps every update.
- `robust`: measures how far each update is from the median and rejects any update more than 3× the median distance. This is how the poisoned clinic is caught. Trees have no weights to compare, so for XGBoost the distance is between their predictions on the server's validation cases.
- The kept updates are then averaged, weighted by each clinic's sample count. Trees are added to the model with that same weight, which averages their predictions.

**A diagnosis** (Simulation tab):
1. Check that the deployed weights match a model anchored on-chain. If not, refuse (`uncertified_model`).
2. Compute the probability, then each feature's share of it: integrated gradients for the neural network and the regression, TreeSHAP for the trees. A starting value plus the shares gives back the model's raw score.
3. Save the explanation, hash it, have clinic 1 sign the decision, and anchor it.
4. **Vérifier** rehashes the explanation file and asks the contract. The result is `confirmed`, or `tampered` if the file changed.

## 4. The outbox: getting records onto the chain safely

Records don't go to the chain directly. They first go into a queue stored on disk (the **outbox**), so nothing is lost if the chain is down or the server restarts.

```
pending ──► submitted ──► confirmed
   │                         
   └──► failed  (only for real errors, which need a manual fix)
```

- A record waits until its parent is confirmed, so records always arrive in order.
- If the chain is down, the record stays `pending` and is retried with a growing delay (up to 60 s).
- If the record is already on-chain with the same content, it is marked `confirmed` without being sent again.
- If it is on-chain with **different** content, it becomes `failed: conflicting_duplicate`.

Signed records are saved **before** they are queued, so a restart never signs the same record twice with different content.

## 5. Who checks what

| Check | Gateway (Python) | Contract (Solidity) |
|---|:-:|:-:|
| Signature is valid and the author has the right role | ✓ | ✓ |
| Parent exists, is a model, and is in the same experiment | ✓ | ✓ |
| Round numbers line up (contribution/model = parent + 1, decision = parent) | ✓ | ✓ |
| A model references only this round's contributions, with each clinic at most once | ✓ | ✓ |
| Same ID with different content is rejected | ✓ | ✓ |
| The JSON payload matches the structured fields | ✓ | ✗ |
| Update file matches its anchored hash | done by the server before merging | |

**Cost:** with 3 clinics, each round takes 4 transactions (3 contributions + 1 model). On top of that: 1 for the initial model, 1 per diagnosis, and 1 `setWriter` the first time each author appears. Each transaction waits for its own block, so a round spends about 4 s on the chain.

---

## 6. The web console

### How data flows

```
Besu ×4 ◄── EvmLedger ◄── Service ◄── FastAPI (/api/*) ◄── React (main.tsx)
```

- The console calls `GET /api/status` **every 4 s** to read the job, the outbox, the identities and every record (read from the chain). You can pause this with "Suspendre l'actualisation".
- Buttons that change something need the token (`Authorization: Bearer …`): start an experiment, run a diagnosis, toggle the demo outage (simulator only).
- Audit pages (provenance, verify, explanation, benchmarks) need no token.
- Errors (`503` chain down, `409` invalid record) show in the red bar.

### What each part of the screen means

| On screen | What it shows |
|---|---|
| Header "Bloc N · Disponible / Indisponible" | The latest block, and whether the chain is reachable and still advancing |
| **Cliniques participantes** | The clinic identities (keys on disk) |
| **Rounds certifiés** | Anchored models minus the initial one, plus the current phase |
| **Contributions ancrées** | Contributions on-chain, plus the number still waiting in the outbox |
| **Certification du modèle** | Whether the deployed weights match the anchored model |
| **Dernier modèle** | The latest model: family, hash, AUC, sensitivity, specificity, accuracy, kept and rejected clinics |
| **Contributions & preuves** table | Each update's hash, its verdict (Retenue / Rejetée / En attente) its transaction hash and its block |
| **Provenance** tab | The chain of records from a decision back to round 0 |
| **Simulation** tab | Run and verify a diagnosis |
| **Registre & reprise** tab | The chain (latest block, connected validators, contract) and the outbox: state, attempts, errors |
| **Benchmarks** tab | Output of `scripts.benchmark` |

### Walkthrough of one experiment

1. Paste the token and click **Lancer la fédération**.
2. **Registre & reprise**: the initial model goes from `pending` to `confirmed`.
3. **Rounds certifiés** shows "train", then "contributions". The table fills with "En attente d'agrégation".
4. After the 3 contributions are confirmed, merging runs. With *poison* + *robust*, clinic 3 shows **Rejetée** with its distance and the cutoff.
5. The new model is anchored. **Dernier modèle** updates and the progress bar moves forward.
6. This repeats until the last round: "Expérience terminée".
7. **Simulation** → run a diagnosis → **Vérifier** → "Confirmé". **Reconstituer la provenance** follows the chain: decision → model → contributions → … → initial model.

### Known limitations

- "Vue d'ensemble" and "Contributions" show the same screen (`main.tsx:287`).
- The 4 pipeline steps light up all together once a model exists. They don't follow the live phase.
- The "Autorisée" pill and the "3 cliniques · 3 rounds · 6 époques (ou arbres) · graine 42" text are hardcoded. The UI sends only `model`, `strategy` and `poison`.
- "Simuler l'indisponibilité" only exists with the simulator (`FEDTRACE_LEDGER=local`). To test an outage of the real chain, stop two validators (`docker compose -f network/compose.yml stop validator-1 validator-2`) and watch the outbox go back to `pending`.
- The Provenance list shows decisions from all experiments. Everything else shows only the current experiment.
- The API answers one request at a time, so the console can wait up to about 7 s while a round trains and anchors.
