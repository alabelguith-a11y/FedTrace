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
| **Mise à jour** | Ce que la clinique envoie : la différence entre ses poids après et avant l'entraînement local, ou les arbres qu'elle a ajoutés. |
| **Agrégation** | La fusion des mises à jour en un nouveau modèle global. |
| **Empreinte (hash SHA-256)** | Une « empreinte digitale » de 64 caractères. Si on change un seul octet, l'empreinte change complètement. |
| **Signature** | Une preuve mathématique qu'un message vient du détenteur d'une clé précise (ici clé secp256k1, comme Ethereum). |
| **Registre (ledger)** | Un journal où l'on ajoute des preuves sans pouvoir les effacer discrètement. |
| **Blockchain de consortium** | Un registre copié chez plusieurs organisations connues, qui se mettent d'accord sur chaque ajout. Fermée au public, sans monnaie. |
| **Validateur** | Un nœud qui garde une copie de la chaîne et vote les nouveaux blocs. Ici, un par organisation : le serveur et trois cliniques. |
| **QBFT** | La règle de vote : un bloc est accepté quand 3 validateurs sur 4 sont d'accord, et il est alors définitif. |
| **Ancrage** | Le fait d'écrire une preuve dans le registre. |
| **Outbox** | Une file d'attente sur disque qui garde les preuves à envoyer, même si le serveur plante. |
| **Certification** | Vérifier, avant chaque utilisation, que le modèle est exactement celui enregistré dans le registre. |
| **Provenance** | L'arbre complet : décision → modèle → modèles parents → contributions des cliniques → modèle initial. |

## 4. Comment ça marche, étape par étape

```text
Modèle initial (round 0)  ── ancré dans le registre
        │
        ▼
Chaque clinique (processus Python séparé) :
   entraîne localement → calcule sa mise à jour → hache → signe
        │
        ▼
Outbox : envoie les 3 contributions à la blockchain et attend la confirmation
        │
        ▼
Serveur : vérifie les mises à jour → agrège (FedAvg ou robuste)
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
| Blockchain | Quatre validateurs Besu dans Docker, et leur démarrage | `network/`, `scripts/network.py` |
| Client de la blockchain | Transactions, choix d'un validateur vivant, relecture des preuves | `fedtrace/evm.py` |
| Simulateur | Registre SQLite pour les tests sans Docker | `fedtrace/ledger.py` |
| Outbox et service | Reprise après panne, portes de confirmation, orchestration | `fedtrace/outbox.py`, `fedtrace/service.py` |
| Modèles | Entraînement, fusion et explication des trois familles | `fedtrace/models.py` |
| Fédération | Données, processus cliniques et agrégateurs | `fedtrace/federation.py` |
| API et CLI | Serveur FastAPI et commandes | `fedtrace/api.py`, `fedtrace/cli.py` |
| Interface | Console web React en français | `frontend/` |
| Contrat | Contrat Solidity `FedTrace`, exécuté par chaque validateur | `contracts/` |
| Scénarios et tests | Démonstrations et vérifications | `scripts/`, `tests/` |
| Données locales | Clés, chaîne, modèles, cas, bases (jamais dans Git) | `runtime/` |

Schémas complets : `architecture.drawio` (composants et flux de données) et [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 6. Les données et les modèles

**Les données**
- **Une seule cohorte synthétique** de 1 200 cas, **découpée artificiellement** entre les cliniques (comme le demande le cahier des charges §12).
- Le serveur en garde 360 (30 %) pour noter les modèles : les cliniques ne s'en servent jamais.
- **3 cliniques** par défaut, qui reçoivent 210, 280 et 350 cas (tailles inégales, sans recouvrement), découpés en 60 % entraînement, 20 % validation, 20 % test.
- **6 variables** inventées (inflammation, auto-anticorps, fatigue, douleur, marqueur, âge) : les noms sont décoratifs, les valeurs sont aléatoires.
- Données **non IID** : la cohorte est triée selon un score bruité avant d'être découpée, donc chaque clinique reçoit une sous-population un peu différente (comme dans la vraie vie, chaque hôpital a des patients différents).
- Tout est reproductible grâce aux graines (seed), sur le même environnement.

**Brancher un vrai jeu de données** : un seul fichier à modifier, `fedtrace/federation.py`. Mettre les noms des colonnes dans `FEATURES` et remplacer le contenu de `dataset()`, qui doit rendre une ligne par patient (nombres standardisés entre −10 et 10, sans valeur manquante) et une étiquette 0 ou 1. Exemple pour un CSV dont la dernière colonne est le diagnostic, essayé avec 569 lignes et 30 colonnes sur les trois modèles :

```python
def dataset(c):
    table = np.loadtxt('data.csv', delimiter=',', skiprows=1)
    x, y = table[:, :-1], table[:, -1]
    return ((x - x.mean(0)) / x.std(0)).astype('float32'), y.astype('float32')
```

Ne pas mettre de vraies données de patients dans Git.

**Les trois modèles au choix** (`--model`, ou le menu de la console)

| Modèle | Idée simple | Explication utilisée |
|---|---|---|
| **Réseau de neurones** (`mlp`, par défaut) | Deux couches cachées de 32 et 16 neurones | Gradients intégrés |
| **XGBoost** (`xgboost`) | Une suite de petits arbres de décision, chacun corrige les précédents | TreeSHAP |
| **Régression logistique** (`logistic`) | Une somme pondérée ; sert de point de comparaison | Gradients intégrés |

Qualité mesurée sur les cas du serveur (10 graines, 3 rounds) :

| Modèle | AUC | Malades détectés (sensibilité) | Sains reconnus (spécificité) |
|---|---|---|---|
| Réseau de neurones | 0,93 | 87 % | 81 % |
| XGBoost | 0,91 | 87 % | 79 % |
| Régression logistique | 0,84 | 81 % | 75 % |

L'AUC vaut 0,5 pour un tirage au sort et 1 pour un modèle parfait. Ces chiffres viennent d'une règle artificielle : ils ne disent rien sur de vrais patients.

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
- **FedAvg** : moyenne des mises à jour, pondérée par le nombre d'échantillons déclaré.
- **Robuste** : on calcule la médiane des mises à jour, puis la distance de chacune à cette médiane. Une mise à jour **plus de 3 fois** plus loin que la distance médiane est rejetée. On fait FedAvg sur le reste.

Des arbres n'ont pas de poids à comparer : pour XGBoost, on compare leurs prédictions sur les cas de validation du serveur.

L'attaque de démonstration multiplie la mise à jour de la clinique 3 par **−30**. Avec les **mêmes mises à jour** :
- la méthode robuste **rejette** la clinique 3 et garde une AUC de **0,90** ;
- FedAvg **l'intègre** et tombe à **0,20**, pire qu'un tirage au sort.

Les deux modèles sont enregistrés, avec la raison du rejet. Ce filtre ne protège pas contre une attaque discrète, des cliniques complices ou des volumes mentis.

## 9. Le registre : une vraie blockchain, et un simulateur pour les tests

| | Besu (par défaut) | Simulateur (`FEDTRACE_LEDGER=local`) |
|---|---|---|
| Nature | **Blockchain** Hyperledger Besu, 4 validateurs, consensus QBFT, contrat Solidity | Fichier SQLite, chaque entrée liée au hash de la précédente |
| Usage | Démo, scénarios, mesures | Tests rapides, sans Docker |
| Vitesse | 1 seconde par preuve | Quelques millisecondes |
| Limite | Les 4 validateurs tournent sur la même machine | L'administrateur peut tout réécrire |

Ce que la blockchain apporte vraiment, vérifié en arrêtant des conteneurs (scénario F) :
- **1 validateur en panne** : rien ne s'arrête, le client passe au suivant.
- **2 validateurs en panne** : plus de majorité, donc plus de bloc. Les preuves attendent et les prédictions sont **refusées**, plutôt que certifiées sur un état périmé.
- **Au retour** : tout reprend en 41 secondes environ, sans perte ni doublon.

Le contrat Solidity vérifie : signatures, rôles, parents, rounds, références, doublons. La **passerelle** (le serveur Python) vérifie en plus que le JSON correspond aux champs envoyés au contrat → il faut lui faire confiance.

Fonctionnement détaillé et limites : [docs/BESU.md](docs/BESU.md).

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

L'**explication** donne une valeur de départ, puis la part de chaque variable : combien elle a poussé le résultat vers le haut ou vers le bas. Le tout additionné redonne le score du modèle. C'est le calcul réel, **pas** une explication médicale ou causale. On hache les **octets exacts** du fichier : même un espace ajouté est détecté. Téléchargement : `/api/decisions/{id}/explanation`.

Les cas reçoivent un identifiant aléatoire (UUID4). Aucune donnée, aucun poids, aucune explication n'est écrit dans le registre — seulement des empreintes et références.

## 12. Les six scénarios de démonstration

Commande : `python -m scripts.scenarios` (ou `--scenario A`).

| Scénario | Ce qui se passe | Résultat attendu |
|---|---|---|
| **A** | Parcours normal | Provenance complète jusqu'au modèle initial |
| **B** | On modifie les octets d'une explication | Vérification refusée |
| **C** | On remplace les poids du modèle | Inférence refusée |
| **D** | Mêmes mises à jour empoisonnées, robuste vs FedAvg | Robuste rejette la clinique 3, FedAvg l'accepte |
| **E** | Le serveur perd l'accès au registre après l'entraînement | 3 contributions en attente, nouveau processus, reprise sans doublon |
| **F** | On arrête 1 puis 2 validateurs (Besu seulement) | Continuité, puis blocage propre, puis reprise |

- Sur Besu (2 minutes environ) : `reports/scenarios-evm.json`, avec l'identifiant de transaction, le bloc et le gaz de chaque preuve.
- Sur le simulateur (A à E, 10 secondes environ) : `FEDTRACE_LEDGER=local python -m scripts.scenarios` → `reports/scenarios.json`.

Script oral de 6 minutes : [docs/DEMONSTRATION.md](docs/DEMONSTRATION.md).

## 13. Lancer le projet

Il faut Docker, Python, Node et environ 2,5 Go de mémoire libre. Sous Linux :

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
npm --prefix contracts ci && npm --prefix contracts run compile
npm --prefix frontend ci && npm --prefix frontend run build
.venv/bin/python -m scripts.network          # la blockchain
.venv/bin/python -m fedtrace.cli demo        # une expérience complète
.venv/bin/python -m fedtrace.cli serve       # la console
```

Puis ouvrir http://127.0.0.1:8000 et coller le jeton affiché par `demo` pour pouvoir lancer des actions (la lecture ne demande pas de jeton). Sous Windows : `.\demo.ps1` (non réexécuté depuis l'ajout de Besu).

- Arrêter la blockchain sans la perdre : `docker compose -f network/compose.yml stop`. La relancer : `python -m scripts.network`.
- Autres commandes : `token`, `status`, `resume`, `demo --model xgboost`, `demo --strategy robust --poison`. Utiliser un nouveau `--home` pour chaque expérience.

**Tests :**

| Commande | Ce qu'elle vérifie | Docker |
|---|---|---|
| `pytest -q` | Le code Python, sur le simulateur | non |
| `npm --prefix contracts test` | Le contrat, sur Besu | oui |
| `python -m scripts.scenarios` | Les six scénarios, sur Besu | oui |
| `npm --prefix frontend test` puis `npx playwright test` | La console, dans un vrai navigateur | oui |

## 14. Les mesures (benchmarks)

Protocole : [docs/BENCHMARKS.md](docs/BENCHMARKS.md). Commande : `python -m scripts.benchmark --repeats 3 --dimensions 6 600`.

On compare 3 modes avec **exactement les mêmes mises à jour** :
1. **Fédération seule** : aucune preuve.
2. **Modèle seul** : on ancre seulement le modèle final.
3. **Complet** : contributions + modèle + certification.

Durée d'un round, mesurée le 23 décembre 2026 avec le réseau de neurones :

| Taille du modèle | Mode | Besu (s) | Simulateur (s) | Gaz/round sur Besu |
|---|---|---|---|---|
| 3 ko | Fédération seule | 1,99 | 2,02 | 0 |
| 3 ko | Complet | 5,96 | 2,07 | 3,95 M |
| 79 ko | Fédération seule | 2,06 | 2,15 | 0 |
| 79 ko | Complet | 6,00 | 2,22 | 3,96 M |

À retenir :
- Certifier un round sur la blockchain coûte **4 secondes**, une par preuve, car la chaîne produit un bloc par seconde. C'est beaucoup face à un entraînement de 2 secondes, presque rien face à un entraînement d'une heure.
- Un modèle 26 fois plus gros ne coûte que **0,4 % de gaz en plus** : on écrit des empreintes, pas le modèle.
- Sur chaque registre : 30/30 falsifications détectées, 0/30 faux refus, 6/6 refus en cas de panne, sur ces cas précis seulement ; ce n'est pas une garantie générale.

Fichiers : `benchmarks/evm/` (Besu) et `benchmarks/` (simulateur) : `raw.csv`, `raw.json`, `summary.json`, `comparison.png`.

## 15. Décisions clés

| Décision | Raison |
|---|---|
| **Besu avec consensus QBFT**, à la place de Ganache | Ganache est un seul nœud qui simule une chaîne : aucun vote, aucune panne à montrer. Besu exécute le même contrat Solidity ([ADR](docs/ADR-001-registre.md)) |
| **4 validateurs** | Le minimum pour qu'une panne n'arrête rien |
| **Chaîne privée, gaz gratuit** | Pas de frais, et des métadonnées invisibles du public |
| **Le simulateur reste, pour les tests** | La suite de tests tourne partout, sans Docker |
| **Rien de lourd sur la chaîne** | Seulement des empreintes, signatures et métadonnées ; modèles et explications restent privés |
| **Refuser plutôt que deviner** | Si la chaîne ne répond pas ou n'avance plus, aucune prédiction n'est rendue |
| **Trois familles de modèles** | Les plus courantes sur des données médicales en tableau, avec une référence simple pour juger les autres |
| **Une explication par famille** | Chaque méthode suit le vrai calcul du modèle, et reste vérifiable octet par octet |
| **Une seule fonction lit les données** | Un jeu réel se branche dans un seul fichier |

Ce qui a été vérifié, avec les commandes et les résultats : [reports/VALIDATION.md](reports/VALIDATION.md). La correspondance exigence → code → test : [docs/EXIGENCES.md](docs/EXIGENCES.md).

## 16. Ce que FedTrace garantit… et ce qu'il ne garantit pas

**Garanti (dans les hypothèses du prototype) :**
- les contributions sont attribuées à une clé enregistrée ;
- toute modification des poids, métadonnées ou explications est détectée ;
- chaque décision est liée à un modèle, ses parents et ses contributions ;
- pas de doublon et reprise après panne ;
- pas d'inférence sans modèle certifié.

**Non garanti :**
- la **qualité médicale** du modèle (un modèle certifié peut être mauvais) ;
- la **confidentialité** : le hachage ne chiffre rien, et les mises à jour peuvent révéler des informations ;
- la **vérité des volumes** déclarés par les cliniques ;
- une **vraie séparation** des organisations : le consensus est réel, mais cliniques et validateurs tournent sur la même machine, avec des clés gérées par le même administrateur ;
- la résistance à un **validateur malveillant** : seules des pannes par arrêt ont été testées ;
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
| [docs/BESU.md](docs/BESU.md) | Le réseau Besu : démarrage, pannes, limites |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Protocole de mesure |
| [docs/EXIGENCES.md](docs/EXIGENCES.md) | Matrice de traçabilité |
| [docs/DEMONSTRATION.md](docs/DEMONSTRATION.md) | Script oral |
| [docs/PROGRESS.md](docs/PROGRESS.md) | Historique d'avancement |
| [reports/VALIDATION.md](reports/VALIDATION.md) | Résultats des vérifications |
