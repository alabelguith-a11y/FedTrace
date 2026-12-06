# FedTrace

## Provenance vérifiable d'un apprentissage fédéré

> Support de présentation basé sur l'implémentation actuelle du projet.
> Toutes les données et tous les cas sont synthétiques. Le prototype n'a aucune validation clinique et ne doit pas être utilisé sur des patients réels.

---

## 1. Le problème

Un modèle issu d'un apprentissage fédéré ne suffit pas à expliquer une décision : il faut pouvoir répondre à quatre questions.

- Quelles cliniques ont contribué au modèle ?
- Quelle version du modèle a été utilisée ?
- Les contributions et l'explication ont-elles été modifiées ?
- Peut-on remonter de la décision au modèle initial ?

**Objectif de FedTrace :** rendre cette chaîne de provenance vérifiable, tout en conservant les données et les poids hors chaîne.

---

## 2. Idée centrale

FedTrace combine quatre mécanismes :

1. **Apprentissage local** : chaque clinique entraîne une copie du modèle sur sa tranche d'une cohorte synthétique unique, découpée artificiellement.
2. **Identité et signature** : chaque contribution est associée à une clé et signée.
3. **Registre de preuves** : les enveloppes canoniques, empreintes SHA-256 et références sont ancrées dans un registre.
4. **Certification avant inférence** : une décision n'est produite que si le modèle déployé correspond à un modèle confirmé.

Les données, les deltas NPZ et les modèles restent dans le stockage privé local ; le registre conserve les preuves et les références nécessaires à l'audit.

---

## 3. Architecture

```mermaid
flowchart LR
    C1[Clinique 1<br/>processus Python] --> S[Service / orchestrateur]
    C2[Clinique 2<br/>processus Python] --> S
    C3[Clinique 3<br/>processus Python] --> S
    S --> O[Outbox SQLite<br/>durable]
    O --> L{Adaptateur de registre}
    L --> LL[Ledger local<br/>chaîné SHA-256]
    L --> EV[EVM local<br/>contrat Solidity]
    S --> P[Stockage privé<br/>modèles, deltas, cas]
    P --> I[Inférence certifiée]
    I --> D[Décision + explication]
    D --> O
    U[Console React] --> A[API FastAPI]
    A --> S
    A --> L
```

**Frontières importantes :** les cliniques sont trois processus Python distincts, mais ils s'exécutent sur le même hôte. Le serveur local peut donc lire les fichiers des cliniques ; les signatures attribuent une contribution à une clé locale, pas à un établissement réel.

---

## 4. Le pipeline complet

```mermaid
sequenceDiagram
    participant C as Processus cliniques
    participant S as Service
    participant O as Outbox
    participant R as Registre
    participant U as Utilisateur

    S->>O: Modèle initial signé
    O->>R: Ancrage du root
    S->>C: Parent + configuration
    C->>C: Entraînement local déterministe
    C->>S: Delta NPZ + métadonnées signées
    S->>O: Contributions dépendantes du parent
    O->>R: Soumission idempotente
    R-->>S: Contributions confirmées
    S->>S: Vérification + agrégation
    S->>O: Modèle global + résultats acceptés/rejetés
    O->>R: Ancrage du modèle
    R-->>S: Modèle confirmé et déployé
    U->>S: Cas synthétique
    S->>S: Vérification du hash du modèle
    S->>S: Inférence + explication exacte
    S->>O: Décision signée
    O->>R: Ancrage de la décision
    U->>R: Parcours de provenance
```

### Étapes d'un round

1. Le service crée ou recharge le modèle parent.
2. `launch_clinics` démarre un processus par clinique.
3. Chaque processus entraîne localement un modèle linéaire et produit un delta.
4. Le delta est sérialisé canoniquement, haché et signé par l'identité de la clinique.
5. L'outbox attend la confirmation de toutes les contributions.
6. Le service vérifie les artefacts puis agrège les deltas acceptés.
7. Le nouveau modèle référence son parent et toutes les contributions acceptées ou rejetées.
8. Après confirmation, il devient le modèle déployé pour le round suivant.

---

## 5. Canonicalisation et intégrité

Le projet ne hache pas directement une sérialisation opaque de framework.

- Les métadonnées sont encodées en JSON canonique : clés triées, séparateurs stables, valeurs finies uniquement.
- Les tenseurs utilisent un format versionné `FedTrace\0v1`.
- Les noms, types, dimensions et octets des tableaux sont encodés explicitement.
- Les empreintes sont calculées avec SHA-256.
- Les signatures secp256k1 permettent de récupérer l'auteur de l'enveloppe.

Une modification des poids, des métadonnées ou de l'explication change donc l'empreinte attendue et invalide la preuve.

---

## 6. Le registre et l'outbox

### Registre local

Le mode par défaut est un simulateur persistant dans SQLite : chaque entrée référence le hash de l'entrée précédente. Il valide notamment :

- l'auteur et son rôle ;
- le schéma et les identifiants ;
- le parent et le round ;
- les références de contributions ;
- les doublons de clinique ;
- le hash du modèle et de l'explication.

### Outbox durable

Les états sont `pending`, `submitted`, `confirmed` et `failed`.

- Les soumissions sont idempotentes.
- Une réponse perdue est récupérée par recherche de l'identifiant.
- Une panne temporaire conserve l'entrée et applique un délai de reprise borné.
- Les enveloppes signées sont sauvegardées avant leur mise en file.
- Une erreur de validation permanente devient `failed` et nécessite une correction explicite.

Cette mécanique permet au serveur de redémarrer sans régénérer une signature ou créer un doublon.

---

## 7. Agrégation et cas empoisonné

Deux stratégies sont disponibles :

- **FedAvg** : moyenne pondérée par les échantillons déclarés.
- **Robuste** : calcule la distance de chaque delta à la médiane des vecteurs et rejette les contributions au-delà du seuil.

Les mêmes deltas empoisonnés sont réutilisés pour comparer les stratégies. Le modèle enregistré contient :

- le parent ;
- les contributions acceptées ;
- les contributions rejetées et la raison ;
- la stratégie et le seuil ;
- les métriques de validation et de test.

La stratégie robuste réduit l'influence du delta anormal, mais elle ne constitue pas une garantie générale contre les comportements byzantins.

---

## 8. Certification, décision et explication

Avant une inférence, le service :

1. charge une copie privée du modèle déployé ;
2. recalcule son empreinte ;
3. vérifie qu'un modèle confirmé porte exactement cette empreinte ;
4. refuse l'inférence si le registre est indisponible ou si le modèle a été substitué.

La décision contient :

- l'identifiant du modèle et son round ;
- la probabilité calculée ;
- l'empreinte de l'explication ;
- l'identité de la clinique ;
- le cas synthétique pseudonymisé.

L'explication sérialise les contributions de chaque variable au logit, avec le même hash que celui ancré dans le registre. La vérification compare les octets téléchargés à l'empreinte enregistrée.

---

## 9. Parcours de provenance

Depuis une décision, l'audit remonte récursivement :

```text
Décision
  └── Modèle utilisé
       ├── Modèle parent
       │    └── ... jusqu'au modèle initial
       ├── Contribution clinique 1
       ├── Contribution clinique 2
       └── Contribution clinique 3
```

La même logique est exposée par l'API FastAPI et la console React : état du registre, outbox, reçus, modèle déployé, explication, vérification et historique par clé logique.

---

## 10. Les deux modes de registre

### Simulateur local

- Persistance SQLite.
- Chaîne de hash locale.
- Rapide pour les tests, les scénarios et la démonstration.
- Ne représente pas un consensus distribué.

### Adaptateur EVM

- Transactions réelles vers un nœud Ganache de développement.
- Contrat Solidity `FedTrace`.
- Vérification des rôles, signatures, parents, rounds, références et doublons.
- Les métadonnées JSON riches sont validées par la passerelle avant l'appel structuré au contrat.

Le mode EVM reste un environnement local de développement : un seul nœud ne démontre ni tolérance aux fautes ni gouvernance de consortium.

---

## 11. Démonstration recommandée

### Préparer

```powershell
python -m fedtrace.cli demo --rounds 3 --clinics 3 --epochs 6 --seed 42
$env:FEDTRACE_DEMO='1'
python -m fedtrace.cli serve
```

Ouvrir `http://127.0.0.1:8000`, puis utiliser le jeton local pour lancer une expérience.

### Montrer dans la console

1. Le tableau de bord et les trois cliniques.
2. Les contributions signées et leurs reçus confirmés.
3. Le modèle déployé et sa chaîne de parents.
4. Une inférence synthétique et ses contributions au logit.
5. La vérification de l'explication téléchargée.
6. La provenance complète jusqu'au modèle initial.

### Montrer les scénarios

```powershell
python -m scripts.scenarios
```

- **A** : parcours nominal et provenance.
- **B** : octets d'explication modifiés, vérification refusée.
- **C** : modèle substitué, inférence refusée.
- **D** : mêmes deltas empoisonnés comparés en robuste et FedAvg.
- **E** : panne après entraînement, reprise durable sans doublon.

---

## 12. Résultats de validation

Les résultats consignés dans `reports/VALIDATION.md` indiquent :

- 26 tests backend réussis ;
- scénarios A à E réussis avec assertions actives, sur le registre local et sur le nœud EVM ;
- contrat compilé et test intégré réussi ;
- 10 preuves EVM confirmées, historique de trois modèles et vérification native d'une décision ;
- build frontend, test d'états et test navigateur réussis ;
- 30 mutations d'explication détectées ;
- 6 refus sur 6 pannes de registre dans les essais définis.

Les benchmarks couvrent trois graines, deux dimensions et trois modes de mesure, sur les deux registres : surcoût de 0,7–1,3 % en local et de 5–9 % en EVM, gaz par round quasi constant (3,71 M contre 3,72 M) entre 6 et 600 poids. Ils mesurent un prototype sur un poste de développement, pas une capacité de production ni un coût EVM en gaz.

---

## 13. Ce que le projet garantit réellement

Dans les hypothèses du prototype, FedTrace apporte :

- une attribution cryptographique des enveloppes aux identités enregistrées ;
- une détection des altérations de poids, de métadonnées et d'explications ;
- une dépendance explicite entre décision, modèle, parent et contributions ;
- une reprise durable des soumissions après panne ;
- une porte de certification avant l'inférence.

La certification prouve une provenance enregistrée et vérifiable. Elle ne prouve pas que le modèle est cliniquement valide, que les données sont honnêtes ou que l'organisation signataire est réellement une clinique.

---

## 14. Limites et suites possibles

- Les données et les deltas ne sont pas confidentiels : le hachage ne chiffre rien.
- Les clés de toutes les cliniques sont administrées sur le même hôte.
- Les volumes d'échantillons sont déclarés et non vérifiés indépendamment.
- Il n'y a pas de confidentialité différentielle ni d'agrégation sécurisée.
- Le registre EVM de démonstration n'est pas un consortium distribué.
- La robustesse testée est une stratégie d'agrégation, pas une preuve de sécurité byzantine.
- Le prototype n'a pas été testé sur un réseau hospitalier ni sur des données patients.

Les suites naturelles sont une séparation administrative des identités, un déploiement multi-nœuds, une politique de gestion des clés, une protection des artefacts hors chaîne et une évaluation indépendante sur des données adaptées.

---

## Conclusion

**FedTrace transforme un modèle fédéré en objet auditable :** chaque contribution est signée, chaque modèle est relié à ses parents, chaque décision est liée à un modèle confirmé et l'explication exacte peut être vérifiée après coup.

La valeur principale du prototype est la traçabilité de bout en bout, avec des limites de confiance clairement exposées.
