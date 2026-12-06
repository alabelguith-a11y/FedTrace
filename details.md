# FedTrace expliqué simplement

Ce document résume toute la documentation du projet (`README.md`, `docs/`, `reports/VALIDATION.md`) avec des mots simples. Pour les détails techniques, suivre les liens vers les documents d'origine.

> ⚠️ Tout est **synthétique** : données, patients, résultats. Aucune validation médicale. Ne jamais utiliser sur de vrais patients.

---

## 1. En une phrase

FedTrace permet de **prouver d'où vient un modèle d'IA** entraîné par plusieurs cliniques, et de **vérifier qu'une décision a bien été produite par ce modèle, sans triche**.

## 2. Le problème à résoudre

Plusieurs cliniques veulent entraîner ensemble un modèle **sans partager leurs données** (c'est l'*apprentissage fédéré*). Mais ensuite, face à une décision du modèle, on veut pouvoir répondre :

1. Quelles cliniques ont contribué au modèle ?
2. Quelle version exacte du modèle a été utilisée ?
3. Quelqu'un a-t-il modifié une contribution, le modèle ou l'explication ?
4. Peut-on remonter de la décision jusqu'au tout premier modèle ?

FedTrace répond à ces quatre questions.

## 3. Les mots à connaître

| Mot | Signification simple |
|---|---|
| **Apprentissage fédéré** | Chaque clinique entraîne le modèle chez elle et n'envoie que la « modification » (pas ses données). |
| **Round** | Un tour d'entraînement : chaque clinique s'entraîne, puis on fusionne les résultats. |
| **Delta** | La différence entre les poids après entraînement local et les poids reçus au départ. C'est ce que la clinique envoie. |
| **Agrégation** | La fusion des deltas en un nouveau modèle global. |
| **Empreinte (hash SHA-256)** | Une « empreinte digitale » de 64 caractères. Si on change un seul octet, l'empreinte change complètement. |
| **Signature** | Une preuve mathématique qu'un message vient du détenteur d'une clé précise (ici clé secp256k1, comme Ethereum). |
| **Registre (ledger)** | Un journal où l'on ajoute des preuves sans pouvoir les effacer discrètement. |
| **Ancrage** | Le fait d'écrire une preuve dans le registre. |
| **Outbox** | Une file d'attente sur disque qui garde les preuves à envoyer, même si le serveur plante. |
| **Certification** | Vérifier, avant chaque utilisation, que le modèle est exactement celui enregistré dans le registre. |
| **Provenance** | L'arbre complet : décision → modèle → modèles parents → contributions des cliniques → modèle initial. |

## 4. Comment ça marche, étape par étape

```text
Modèle initial (round 0, poids à zéro)  ── ancré dans le registre
        │
        ▼
Chaque clinique (processus Python séparé) :
   entraîne localement → calcule son delta → hache → signe
        │
        ▼
Outbox : envoie les 3 contributions au registre et attend la confirmation
        │
        ▼
Serveur : vérifie les deltas → agrège (FedAvg ou robuste)
        │
        ▼
Nouveau modèle ancré (avec son parent, contributions acceptées/rejetées, métriques)
        │   → devient le modèle « déployé » une fois confirmé
        ▼
Un cas synthétique arrive :
   copie privée des poids → recalcul de l'empreinte → vérification dans le registre
        │   (si échec : inférence refusée)
        ▼
Décision + explication exacte → ancrées dans le registre
        │
        ▼
On peut parcourir la provenance jusqu'au modèle initial
```

Règles importantes :
- **On n'agrège pas** tant que toutes les contributions ne sont pas confirmées.
- **On ne publie pas** un modèle tant que son propre ancrage n'est pas confirmé.
- **On n'infère pas** si le modèle n'est pas certifié ou si le registre est indisponible.

## 5. Les briques du système

| Brique | Rôle | Fichier |
|---|---|---|
| Canonicalisation | Transformer poids et métadonnées en octets toujours identiques, puis hacher | `fedtrace/canonical.py` |
| Identité | Clés et signatures secp256k1 | `fedtrace/identity.py` |
| Registres | Registre local SQLite et adaptateur blockchain EVM | `fedtrace/ledger.py`, `fedtrace/evm.py` |
| Outbox et service | Reprise après panne, portes de confirmation, orchestration | `fedtrace/outbox.py`, `fedtrace/service.py` |
| Fédération | Processus cliniques PyTorch et agrégateurs | `fedtrace/federation.py` |
| API et CLI | Serveur FastAPI et commandes | `fedtrace/api.py`, `fedtrace/cli.py` |
| Interface | Console web React en français | `frontend/` |
| Contrat | Contrat Solidity `FedTrace` | `contracts/` |
| Scénarios et tests | Démonstrations et vérifications | `scripts/`, `tests/` |
| Données locales | Clés, modèles, cas, bases (jamais dans Git) | `runtime/` |

Schémas complets : [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 6. Les données et le modèle

- **Une seule cohorte synthétique** de 384 cas, **découpée artificiellement** entre les cliniques (comme le demande le cahier des charges §12).
- **3 cliniques** par défaut, qui reçoivent 96, 128 et 160 cas (tailles inégales, sans recouvrement).
- Découpage local : 60 % entraînement, 20 % validation, 20 % test.
- **6 variables** inventées (inflammation, auto-anticorps, fatigue, douleur, marqueur, âge) — les noms sont décoratifs, les valeurs sont aléatoires.
- Données **non IID** : la cohorte est triée selon un score bruité avant d'être découpée, donc chaque clinique reçoit une sous-population un peu différente (comme dans la vraie vie, chaque hôpital a des patients différents).
- Modèle : **régression logistique** PyTorch, poids initiaux à zéro.
- Tout est reproductible grâce aux graines (seed), sur le même environnement.

## 7. Empreintes et signatures

Détails : [docs/CANONICALISATION.md](docs/CANONICALISATION.md).

- **Poids** : format binaire maison `FedTrace\0v1` (noms triés, type, dimensions, octets). On ne hache jamais le fichier NPZ/ZIP directement, car il peut varier.
- Un même tableau n'a pas la même empreinte s'il s'agit d'un `model` ou d'un `update` (le rôle fait partie du hash).
- NaN, infinis, booléens, texte : **refusés**.
- **Métadonnées et explications** : JSON canonique (clés triées, sans espaces).
- **Signature** : la clinique signe le SHA-256 des métadonnées. Le registre retrouve l'adresse du signataire et vérifie qu'elle est autorisée.

Limite : une signature prouve qu'**une clé** a signé, pas qu'un vrai hôpital la contrôlait.

## 8. L'agrégation et l'attaque par empoisonnement

Deux méthodes :
- **FedAvg** : moyenne des deltas, pondérée par le nombre d'échantillons déclaré.
- **Robuste** : on calcule la médiane des deltas, puis la distance de chacun à cette médiane. Un delta **plus de 3 fois** plus loin que la distance médiane est rejeté. On fait FedAvg sur le reste.

L'attaque de démonstration multiplie le delta de la clinique 3 par **−30**. Avec les **mêmes deltas** :
- la méthode robuste **rejette** la clinique 3 ;
- FedAvg **l'intègre**.

Les deux modèles sont enregistrés, avec la raison du rejet. Ce filtre ne protège pas contre une attaque discrète, des cliniques complices ou des volumes mentis.

## 9. Le registre : deux modes

Choix argumenté : [docs/ADR-001-registre.md](docs/ADR-001-registre.md).

| | Registre local (par défaut) | EVM (Ganache) |
|---|---|---|
| Nature | **Simulateur** dans SQLite, chaque entrée liée au hash de la précédente | **Vraies transactions** sur un nœud blockchain de développement |
| Usage | Rapide, tests et démo | Prouver que ça marche sur une vraie blockchain |
| Limite | L'administrateur peut tout réécrire | Un seul nœud : aucun consensus distribué |

Le contrat Solidity vérifie : signatures, rôles, parents, rounds, références, doublons. La **passerelle** (le serveur Python) vérifie en plus que le JSON correspond aux champs envoyés au contrat → il faut lui faire confiance.

Prochaine étape possible : un consortium **Besu QBFT** à 4 validateurs. Ce n'est **pas** réalisé, seulement décrit dans [docs/BESU.md](docs/BESU.md).

## 10. L'outbox : survivre aux pannes

Chaque preuve passe par 4 états : `pending` → `submitted` → `confirmed` (ou `failed`).

- Panne temporaire → reste `pending`, nouvel essai avec délai croissant (0,5 s à 60 s).
- Erreur de validation → `failed`, correction manuelle nécessaire.
- Réponse perdue → on cherche l'ID dans le registre avant de renvoyer : **pas de doublon**.
- Les enveloppes signées sont sauvegardées **avant** la mise en file : au redémarrage, on garde exactement les mêmes octets, horodatages et signatures.
- Une décision calculée mais non ancrée reste `pending`, jamais `confirmed`, et sera envoyée plus tard.
- Un seul serveur par dossier de stockage (verrou local).

## 11. Certification et explication

Avant **chaque** inférence :
1. charger une copie privée (non modifiable) des poids ;
2. recalculer l'empreinte ;
3. vérifier qu'un modèle confirmé a exactement cette empreinte ;
4. sinon refuser : `uncertified_model`, ou HTTP 503 `ledger_unavailable` si le registre est en panne.

L'**explication** détaille le calcul : chaque `valeur × coefficient`, le biais, le logit total. C'est le calcul réel, **pas** une explication médicale ou causale. On hache les **octets exacts** du fichier : même un espace ajouté est détecté. Téléchargement : `/api/decisions/{id}/explanation`.

Les cas reçoivent un identifiant aléatoire (UUID4). Aucune donnée, aucun poids, aucune explication n'est écrit dans le registre — seulement des empreintes et références.

## 12. Les cinq scénarios de démonstration

Commande : `python -m scripts.scenarios` (ou `--scenario A`).

| Scénario | Ce qui se passe | Résultat attendu |
|---|---|---|
| **A** | Parcours normal | Provenance complète jusqu'au modèle initial |
| **B** | On modifie les octets d'une explication | Vérification refusée |
| **C** | On remplace les poids du modèle | Inférence refusée |
| **D** | Mêmes deltas empoisonnés, robuste vs FedAvg | Robuste rejette la clinique 3, FedAvg l'accepte |
| **E** | Panne du registre après l'entraînement | 3 contributions en attente, nouveau processus, reprise sans doublon |

Ils tournent sur les deux registres :
- local : `python -m scripts.scenarios` → `reports/scenarios.json`
- blockchain EVM : `FEDTRACE_LEDGER=evm python -m scripts.scenarios` → `reports/scenarios-evm.json`, avec l'identifiant de transaction, le bloc et le gaz de chaque preuve. Pour E, la panne est une vraie coupure RPC. Script oral de 5 minutes : [docs/DEMONSTRATION.md](docs/DEMONSTRATION.md).

## 13. Lancer le projet

**Windows, tout-en-un :**
```powershell
.\demo.ps1
```
Puis ouvrir http://127.0.0.1:8000 et coller le jeton affiché pour pouvoir lancer des actions (la lecture ne demande pas de jeton).

**Manuellement (Linux : remplacer `.venv\Scripts\python` par `.venv/bin/python`) :**
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd frontend; npm ci; npm run build; cd ..
.\.venv\Scripts\python -m fedtrace.cli demo --rounds 3 --clinics 3 --epochs 6 --seed 42
$env:FEDTRACE_DEMO='1'
.\.venv\Scripts\python -m fedtrace.cli serve
```

Autres commandes : `token`, `status`, `resume`, et `demo --strategy robust --poison`.

**Mode blockchain EVM :**
```powershell
# Terminal 1
cd contracts; npm ci; npm run compile; npm run chain
# Terminal 2
.\.venv\Scripts\python -m scripts.deploy
.\.venv\Scripts\python -m scripts.validate_evm
$env:FEDTRACE_LEDGER='evm'
.\.venv\Scripts\python -m fedtrace.cli demo --home runtime/evm-demo --rounds 2
```
Retour au simulateur : `$env:FEDTRACE_LEDGER='local'`.

**Tests :** `pytest -q`, `npm test` (contracts et frontend), `npx playwright test`.

## 14. Les mesures (benchmarks)

Protocole : [docs/BENCHMARKS.md](docs/BENCHMARKS.md). Commande : `python -m scripts.benchmark --repeats 3 --dimensions 6 600`.

On compare 3 modes avec **exactement les mêmes deltas** :
1. **Fédération seule** : aucune preuve.
2. **Modèle seul** : on ancre seulement le modèle final.
3. **Complet** : contributions + modèle + certification.

Mesures du 6 décembre 2026, sur les deux registres :

| Poids | Mode | Local : durée (s) | EVM : durée (s) | EVM : gaz/round |
|---|---|---|---|---|
| 6 | Fédération seule | 14,801 | 14,168 | 0 |
| 6 | Complet | 14,907 | 15,502 | 3,71 M |
| 600 | Fédération seule | 14,112 | 14,167 | 0 |
| 600 | Complet | 14,300 | 14,948 | 3,72 M |

À retenir :
- Surcoût du mode complet : **0,7–1,3 %** en local, **5–9 %** sur la blockchain EVM (chaque preuve y est une vraie transaction).
- Le gaz par round ne change que de 0,4 % quand le modèle passe de 6 à 600 poids : le volume écrit sur la chaîne est **quasi constant**.
- Le temps est surtout pris par le démarrage de PyTorch, pas par les preuves.
- Ganache est un seul nœud qui mine instantanément : un vrai réseau distribué serait plus lent.
- Sur chaque registre : 30/30 falsifications détectées, 0/30 faux refus, 6/6 refus en cas de panne — sur ces cas précis seulement, ce n'est pas une garantie générale.

Fichiers : `benchmarks/` (local) et `benchmarks/evm/` (blockchain) : `raw.csv`, `raw.json`, `summary.json`, `comparison.png`.

## 15. Ce qui a été vérifié

D'après [reports/VALIDATION.md](reports/VALIDATION.md) (28 octobre 2026 sous Windows, complété le 6 décembre 2026 sous Linux) :

- ✅ 26 tests backend réussis (dont le test de la cohorte unique)
- ✅ Scénarios A à E réussis, sur le registre local **et** sur la blockchain EVM
- ✅ Contrat compilé et testé
- ✅ 10 preuves EVM réelles confirmées (1 racine, 6 contributions, 2 modèles, 1 décision)
- ✅ Frontend : build, test unitaire et test navigateur (desktop et mobile)
- ✅ Téléchargement de l'explication identique à l'empreinte ancrée
- ✅ Panne du registre → 503 `ledger_unavailable`
- ✅ Frontend : 0 vulnérabilité npm
- ⚠️ Outils du contrat (Ganache/solc) : 36 alertes npm, acceptables seulement en local
- ❌ Non testé : consortium distribué, blockchain publique, réseau hospitalier, données réelles

La correspondance complète exigence → code → test est dans [docs/EXIGENCES.md](docs/EXIGENCES.md).

## 16. Ce que FedTrace garantit… et ce qu'il ne garantit pas

**Garanti (dans les hypothèses du prototype) :**
- les contributions sont attribuées à une clé enregistrée ;
- toute modification des poids, métadonnées ou explications est détectée ;
- chaque décision est liée à un modèle, ses parents et ses contributions ;
- pas de doublon et reprise après panne ;
- pas d'inférence sans modèle certifié.

**Non garanti :**
- la **qualité médicale** du modèle (un modèle certifié peut être mauvais) ;
- la **confidentialité** : le hachage ne chiffre rien, et les deltas peuvent révéler des informations ;
- la **vérité des volumes** déclarés par les cliniques ;
- une **vraie séparation** des cliniques : elles tournent sur la même machine, avec des clés gérées par le même administrateur ;
- un **consensus distribué** : un seul nœud blockchain ;
- pas de confidentialité différentielle, d'agrégation sécurisée, de PKI hospitalière, ni de révocation de clés.

## 17. Pour aller plus loin

| Document | Contenu |
|---|---|
| [README.md](README.md) | Installation et commandes |
| [docs/RAPPORT.md](docs/RAPPORT.md) | Rapport technique complet |
| [docs/FONCTIONNALITES.md](docs/FONCTIONNALITES.md) | Liste des fonctionnalités |
| [docs/PRESENTATION.md](docs/PRESENTATION.md) | Support de présentation |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Schémas d'architecture et de séquence |
| [docs/CANONICALISATION.md](docs/CANONICALISATION.md) | Format des empreintes et signatures |
| [docs/ADR-001-registre.md](docs/ADR-001-registre.md) | Pourquoi ce choix de registre |
| [docs/BESU.md](docs/BESU.md) | Passage à un consortium Besu |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Protocole de mesure |
| [docs/EXIGENCES.md](docs/EXIGENCES.md) | Matrice de traçabilité |
| [docs/DEMONSTRATION.md](docs/DEMONSTRATION.md) | Script oral |
| [docs/PROGRESS.md](docs/PROGRESS.md) | Historique d'avancement |
| [reports/VALIDATION.md](reports/VALIDATION.md) | Résultats des vérifications |
