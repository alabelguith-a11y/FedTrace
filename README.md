# FedTrace

Prototype académique reproductible de provenance d'un apprentissage fédéré. Au moins trois cliniques entraînent ensemble un modèle (réseau de neurones, XGBoost ou régression logistique). Chaque étape est signée puis écrite dans une **blockchain Hyperledger Besu à quatre validateurs**. Les cliniques sont des **processus Python distincts** et les validateurs des conteneurs, tous sur **une seule machine**. Les données, cas et résultats sont synthétiques, sans validation clinique. Ne pas utiliser sur des patients réels.

Le parcours exécutable est : entraînement local → mises à jour signées → confirmation des contributions → agrégation → confirmation du modèle → certification avant inférence → explication exacte et décision ancrées → arbre de provenance jusqu'au modèle initial.

## Démarrage

Prérequis : Docker avec Compose, Python, Node 22 ou 24 et Git. Prévoir environ 3 Go de disque et 2,5 Go de mémoire libre pour les validateurs. Versions testées sous Linux : Python 3.11 et 3.14. Depuis la racine du dépôt :

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
npm --prefix contracts ci && npm --prefix contracts run compile
npm --prefix frontend ci && npm --prefix frontend run build
.venv/bin/python -m scripts.network          # démarre la blockchain, 20 s environ
.venv/bin/python -m fedtrace.cli demo        # trois rounds et un diagnostic vérifié
.venv/bin/python -m fedtrace.cli serve
```

Ouvrir **http://127.0.0.1:8000**. Coller le jeton affiché par `demo` dans « Authentification locale des actions » pour lancer une expérience ou un cas synthétique. Les lectures d'audit sont accessibles localement sans jeton ; les écritures exigent le jeton du dépositaire. Le service se lie à l'interface locale uniquement.

Sous Windows, `.\demo.ps1` enchaîne les mêmes étapes avec Docker Desktop ; ce script n'a pas été réexécuté depuis l'ajout de Besu. Pour les autres commandes, remplacer `.venv/bin/python` par `.\.venv\Scripts\python` et définir les variables avec `$env:NOM='valeur'`.

Après une mise à jour du dépôt, relancer `pip install` et les deux `npm ci`. `requirements-lock.txt` fige un environnement Python 3.9 avec PyTorch CPU, à installer avec le même `--extra-index-url`. Les deux `package-lock.json` figent les dépendances JavaScript.

### Choisir le modèle et l'expérience

```bash
.venv/bin/python -m fedtrace.cli demo --home runtime/arbres --model xgboost --rounds 3 --clinics 3 --epochs 6 --seed 42
.venv/bin/python -m fedtrace.cli demo --home runtime/poison --strategy robust --poison
.venv/bin/python -m fedtrace.cli token
.venv/bin/python -m fedtrace.cli status
.venv/bin/python -m fedtrace.cli resume
```

`--model` accepte `mlp` (réseau de neurones, par défaut), `xgboost` ou `logistic`. Pour XGBoost, `--epochs` est le nombre d'arbres ajoutés par clinique et par round. Chaque dossier `--home` contient une expérience indépendante ; `token`, `status`, `resume` et `serve` acceptent aussi `--home`. La configuration Python `Service.configure` expose en plus les dimensions et les partitions non IID. Le processus de fond reprend automatiquement les ancrages et le round actif au redémarrage du serveur. `resume` effectue une étape explicite en ligne de commande.

Pour brancher un autre jeu de données, modifier `FEATURES` et `dataset()` dans `fedtrace/federation.py` ; un exemple testé est dans [details.md](details.md#6-les-données-et-les-modèles).

## La blockchain

`scripts.network` crée au premier lancement les clés, la chaîne et le contrat, puis démarre quatre validateurs qui votent chaque bloc (consensus QBFT). Un validateur peut s'arrêter sans rien bloquer ; à partir de deux, les preuves attendent et les prédictions sont refusées jusqu'à leur retour.

```bash
docker compose -f network/compose.yml ps      # état des validateurs
docker compose -f network/compose.yml stop    # arrêt, la chaîne est conservée
.venv/bin/python -m scripts.network           # redémarrage
```

La configuration privée est écrite dans `runtime/besu`, ignoré par Git. Le contrat vérifie les signatures des auteurs, leurs rôles, les parents, les rounds, les références et l'idempotence. La passerelle autorisée valide en plus les métadonnées JSON et leur correspondance aux champs structurés. Cette confiance dans la passerelle est une limite du prototype, décrite dans [le rapport](docs/RAPPORT.md). [Le réseau Besu](docs/BESU.md) détaille la composition, les pannes, la remise à zéro et ce qui manque pour de vrais établissements.

Sans Docker, `FEDTRACE_LEDGER=local` devant une commande remplace la blockchain par un **simulateur** SQLite. Il sert aux tests et n'offre ni consensus ni copie indépendante. Une expérience commencée sur un registre ne se poursuit pas sur l'autre : changer aussi de `--home`.

## Vérifications et expériences

```bash
.venv/bin/python -m pytest -q                  # sans Docker
.venv/bin/python -m scripts.scenarios          # sur Besu, reports/scenarios-evm.json
.venv/bin/python -m scripts.validate_evm       # sur Besu, reports/evm-validation.json
npm --prefix contracts test                    # sur Besu
.venv/bin/python -m scripts.benchmark --repeats 3 --dimensions 6 600   # benchmarks/evm/
FEDTRACE_LEDGER=local .venv/bin/python -m scripts.scenarios            # simulateur, reports/scenarios.json
npm --prefix frontend test
# Test navigateur, avec une démo terminée et le serveur lancé sur le port 8000 :
cd frontend && npx playwright install chromium && npx playwright test
```

Ne lancer qu'une commande Besu à la fois : toutes signent avec le même compte passerelle.

Les six scénarios sont assertés ; une condition attendue non satisfaite fait échouer le script. `--scenario A` (ou B à F) n'en lance qu'un. A : nominal et provenance ; B : octets d'explication falsifiés ; C : poids substitués sans ancrage ; D : **mêmes mises à jour empoisonnées** utilisées pour robuste et FedAvg, avec deux enregistrements de modèle ; E : panne après entraînement, attente durable de trois contributions, nouveau processus, reprise et absence de doublons ; F, sur Besu seulement : arrêt d'un puis de deux validateurs, et reprise.

Les mesures sont dans `benchmarks/evm/` (Besu) et `benchmarks/` (simulateur) : `raw.csv`, `raw.json`, `summary.json` et `comparison.png`. Lire [le protocole et ses limites](docs/BENCHMARKS.md) avant toute interprétation. Les résultats observés et commandes exécutées sont consignés dans [reports/VALIDATION.md](reports/VALIDATION.md).

## Organisation

| Répertoire | Fonction |
|---|---|
| `fedtrace/canonical.py` | Format canonique explicite et SHA-256 |
| `fedtrace/identity.py` | Clés et signatures secp256k1 récupérables |
| `fedtrace/evm.py`, `ledger.py` | Client de la blockchain et simulateur SQLite |
| `fedtrace/outbox.py`, `service.py` | Reprise durable et portes de confirmation |
| `fedtrace/models.py` | Trois familles de modèles : entraînement, fusion, explication |
| `fedtrace/federation.py` | Données, travailleurs cliniques et agrégateurs |
| `fedtrace/api.py`, `cli.py` | API FastAPI et commandes |
| `frontend/` | Console React et TypeScript en français |
| `contracts/` | Contrat Solidity, compilation et tests |
| `network/` | Configuration des quatre validateurs Besu |
| `scripts/`, `tests/` | Démarrage du réseau, scénarios, mesures et vérification |
| `runtime/` | Secrets, chaîne, modèles NPZ, explications, cas et bases locales ; ignoré par Git |

La spécification source est conservée dans `Projet 5.docx`. La [matrice de traçabilité](docs/EXIGENCES.md) relie les exigences à leur réalisation, aux preuves et à la documentation. Voir aussi la [note de choix technologique](docs/ADR-001-registre.md), [les schémas](docs/ARCHITECTURE.md), le diagramme `architecture.drawio` et [le script oral](docs/DEMONSTRATION.md). [details.md](details.md) résume l'ensemble avec des mots simples.

## Limites essentielles

La fédération ne garantit pas la confidentialité ; les mises à jour peuvent divulguer de l'information. Le hachage ne chiffre rien. Les pseudonymes et probabilités sont des métadonnées potentiellement sensibles, même sans identifiant direct. La certification atteste une provenance enregistrée dans les hypothèses de confiance du déploiement, jamais une qualité clinique. Les volumes d'échantillons sont déclarés et non vérifiés indépendamment. Les clés des cliniques et des validateurs sont distinctes mais gérées par le même dépositaire local ; ce prototype ne démontre pas l'autonomie administrative de véritables établissements. Les permissions de stockage Windows héritent des ACL du compte : employer un répertoire privé et un disque chiffré pour tout usage dépassant les données synthétiques.
