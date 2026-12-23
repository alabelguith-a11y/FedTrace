# Validation exécutée le 28 octobre 2026

Environnement réel : Windows, Python 3.9.13, PyTorch 2.8.0 CPU, NumPy 2.0.2, Node 22.16.0, Solidity 0.8.30, Vite 6.4.5. Les versions complètes sont figées dans les verrous. Les commandes ci-dessous ont été exécutées ; aucun résultat de CI distante n'est supposé.

| Commande ou contrôle | Résultat réellement observé | Preuve |
|---|---|---|
| `.venv\Scripts\python -m pytest -q --durations=5` | **24 passed**, 218,05 s | `backend-tests.txt` |
| `python -m scripts.scenarios` | **A, B, C, D, E réussis**, assertions actives | `scenarios-run.txt`, `scenarios.json` |
| `cd contracts; npm test` | Compilation solc réussie ; **1 test intégré réussi**, aucune assertion en échec | `contract-tests.txt` |
| `python -m scripts.deploy` puis `python -m scripts.validate_evm` | Contrat réellement déployé sur RPC Ganache ; **10 preuves confirmées**, historique de 3 modèles, vérification native de décision vraie, provenance jusqu'au root | `evm-run.txt`, `evm-validation.json` |
| `cd frontend; npm run build` | TypeScript et build Vite réussis | `frontend-checks.txt` |
| `cd frontend; npm test` | **1 test réussi**, états pending/submitted/confirmed/tampered/uncertified distincts | `frontend-checks.txt` |
| `cd frontend; npx playwright test` | **1 test navigateur réussi**, 15,5 s au total ; API réelle, décision, vérification, provenance, desktop et mobile, aucun pageerror | `browser-tests.txt`, captures PNG |
| Contrôle HTTP du téléchargement exact | Octets reçus identiques à `explanation_artifact` ; SHA-256 identique à l'ancrage ; décision confirmée | `api-smoke.json` |
| Contrôle HTTP de panne | POST diagnostic refusé **503 ledger_unavailable** ; registre rétabli et disponible ensuite | `api-smoke.json` |
| `python -m scripts.benchmark --repeats 3 --dimensions 6 600` | 18 lignes mesurées, 3 modes × 2 tailles × 3 graines ; CSV/JSON et graphiques générés | `../benchmarks/`, `benchmark-run.txt` |
| `npm audit --json` dans frontend | **0 vulnérabilité signalée** après mise à jour de Vite | `frontend-audit.json` |
| `npm audit --omit=dev --json` dans frontend | **0 vulnérabilité signalée** | `frontend-production-audit.json` |
| `npm audit --json` dans contracts | **36 signalements transitifs** : 2 faibles, 6 modérés, 23 élevés, 5 critiques ; chaîne d'outils de développement à qualifier avant exposition | `contracts-audit.json` |

Les essais backend couvrent notamment la reproductibilité interprocessus des empreintes, les types/formes/noms/valeurs, l'ordre des dictionnaires, les scalaires, les valeurs non finies, les signatures et auteurs non autorisés, les doublons, références invalides, décisions pending, modèles substitués, altération du chaînage, réponse perdue, crash avant enqueue et reprise durable. Le test du backoff utilise une horloge figée ; une version intermédiaire supposait à tort que les accès disque prenaient moins de 0,5 seconde et a été corrigée avant le passage final de la suite.

Les 30 mutations d'explication ont été détectées ; 0 faux refus sur 30 inférences sous registre sain ; 6 refus de disponibilité sur 6 pannes. Ces essais définis ne justifient aucune garantie statistique générale. Le protocole de temps est apparié : les trois modes partagent la même durée d'entraînement mesurée, puis rejouent les mêmes mises à jour. Le mode global seul est un checkpoint indépendant sans filiation de contributions, comme décrit dans `docs/BENCHMARKS.md`.

Les captures `dashboard-desktop.png` et `dashboard-mobile.png` ont été inspectées. Le test vérifie l'absence de débordement de page à 390 px ; les tableaux conservent un défilement horizontal local. Les clés privées, bases de travail, cas, modèles et jetons sont dans `runtime` et exclus de Git.

Non exécutés : consortium Besu/Fabric distribué entre organisations, déploiement public, réseau hospitalier, essais cliniques, tolérance à des validateurs byzantins et finalité sur chaîne publique. La configuration Besu est indicative et le guide indique le travail restant. Le réseau réellement utilisé est un nœud EVM de développement local, sans fonds réels. L'avertissement µWS sous Node 22 a entraîné un repli JavaScript de Ganache, sans empêcher les transactions ou tests.

## Complément exécuté le 6 décembre 2026

Environnement : Linux, Python 3.14.10, PyTorch 2.15.0 CPU, NumPy 2.5.4, Node 24, Ganache 7.9.2. Deux changements : données issues d'une cohorte unique découpée entre cliniques (§12 du cahier des charges) et exécution des scénarios et mesures sur le nœud EVM (§9, §10).

| Commande ou contrôle | Résultat réellement observé | Preuve |
|---|---|---|
| `.venv/bin/python -m pytest -q` | **26 passed** (dont `test_single_cohort_partition` IID et non IID), 59 s | sortie console |
| `python -m scripts.scenarios` | **A, B, C, D, E réussis** sur le registre local, avec la cohorte unique | `scenarios.json` |
| `FEDTRACE_LEDGER=evm python -m scripts.scenarios` | **A, B, C, D, E réussis** sur Ganache ; 12 transactions du parcours nominal avec identifiant, bloc et gaz ; D : clinique 3 rejetée (distance 4,879 > seuil 0,291) puis rejeu FedAvg ancré ; E : panne RPC réelle, 3 contributions pending conservées après redémarrage d'un nouveau processus, 6 preuves sans doublon après reprise | `scenarios-evm.json` |
| `python -m scripts.benchmark --repeats 3 --dimensions 6 600` | 18 lignes, surcoût du mode complet 0,7 % (6 poids) et 1,3 % (600 poids) | `../benchmarks/` |
| `FEDTRACE_LEDGER=evm python -m scripts.benchmark --repeats 3 --dimensions 6 600` | 18 lignes ; surcoût 9,4 % et 5,5 % ; gaz du mode complet 3,706 M et 3,721 M par round ; 30/30 falsifications détectées, 0/30 faux refus, 6/6 refus de panne | `../benchmarks/evm/` |

Les tests de contrat, le build et les tests frontend ainsi que le test navigateur n'ont pas été réexécutés lors de ce complément ; ils ne dépendent pas des fichiers modifiés (`fedtrace/federation.py`, `scripts/`).

## Complément exécuté le 23 décembre 2026

Environnement : Linux, Docker, Hyperledger Besu 26.12.1, Python 3.14.10, PyTorch 2.15.0 CPU, XGBoost 3.5.0, NumPy 2.5.4, Vite 6.4.6. Trois changements : un consortium Besu QBFT à quatre validateurs remplace Ganache et devient le registre par défaut ; un réseau de neurones et XGBoost s'ajoutent à la régression logistique, avec leurs explications ; les modèles sont notés par AUC, sensibilité et spécificité.

| Commande ou contrôle | Résultat réellement observé | Preuve |
|---|---|---|
| `python -m pytest -q`, lancé en parties parallèles | **74 passed** sous Python 3.14, et **74 passed** sous Python 3.11 avec PyTorch 2.8.0 et XGBoost 2.1.4 | sortie console |
| `python -m scripts.network` sans chaîne existante | Quatre validateurs prêts et contrat déployé en 19 s ; relancée, la commande ne change rien | sortie console |
| `npm --prefix contracts test` | **1 test intégré réussi** sur Besu, dont le refus d'un compte non autorisé par les validateurs eux-mêmes | sortie console |
| `python -m scripts.validate_evm` | **10 preuves confirmées**, historique de 3 modèles, vérification native de décision vraie, provenance jusqu'au root ; 9,36 M de gaz | `evm-validation.json` |
| `python -m scripts.scenarios` | **A, B, C, D, E, F réussis** en 111 s ; 12 transactions du parcours nominal avec identifiant, bloc et gaz | `scenarios-evm.json` |
| Scénario D | Clinique 3 rejetée par le filtre robuste, AUC de test 0,905 ; mêmes mises à jour avec FedAvg, AUC 0,197 | `scenarios-evm.json` |
| Scénario F | Un validateur arrêté : round complet ancré par le suivant. Deux arrêtés : décision pending, prédictions refusées. Retour : 41,0 s, 6 preuves sans doublon | `scenarios-evm.json` |
| `FEDTRACE_LEDGER=local python -m scripts.scenarios` | **A, B, C, D, E réussis** sur le simulateur | `scenarios.json` |
| `python -m scripts.benchmark --repeats 3 --dimensions 6 600` | 18 lignes ; 4,0 s d'ancrage par round certifié ; gaz 3,948 M et 3,963 M ; 30/30 falsifications détectées, 0/30 faux refus, 6/6 refus de panne | `../benchmarks/evm/` |
| La même avec `FEDTRACE_LEDGER=local` | 18 lignes ; surcoût 2,1 % et 3,3 % ; mêmes taux de détection et de refus | `../benchmarks/` |
| Comparaison des trois familles, dix graines | AUC 0,842 (logistique), 0,927 (réseau), 0,913 (XGBoost) ; code relancé depuis `docs/BENCHMARKS.md`, chiffres identiques | sortie console |
| `npm run build` et `npm test` dans frontend | Build TypeScript et Vite réussi ; **1 test réussi** | sortie console |
| Test navigateur Playwright | **1 test réussi** sur la chaîne réelle, desktop et mobile, avec le navigateur Brave du poste à la place du Chromium de Playwright | captures PNG |
| Panne jouée devant la console | Un validateur arrêté : 3 / 4 affiché, inférence confirmée en 2,1 s. Deux arrêtés : « Indisponible », 503 `ledger_unavailable`. `scripts.network` : inférence de nouveau confirmée après 42 s | sortie console |
| Remplacement du jeu de données dans une copie | CSV artificiel de 569 lignes et 30 colonnes, seuls `FEATURES` et `dataset()` modifiés : trois familles entraînées, clinique empoisonnée rejetée, décision vérifiée | sortie console |
| `npm audit` dans frontend | **0 vulnérabilité** après passage de Vite 6.4.5 à 6.4.6 ; la 6.4.5 a une faille critique quand son serveur de développement est exposé au réseau | sortie console |
| `npm audit` dans contracts | **2 signalements** au lieu de 36 : `tmp` élevé, `solc` faible | sortie console |

Non exécutés : `demo.ps1` et toute commande sous Windows, la CI GitHub, un validateur malveillant, des validateurs sur plusieurs machines, des données réelles. Les quatre validateurs, les cliniques et toutes les clés sont sur le même poste : le consensus est réel, l'indépendance des organisations ne l'est pas.
