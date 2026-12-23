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

1. **Apprentissage local** : chaque clinique entraîne une copie du modèle (réseau de neurones, XGBoost ou régression logistique) sur sa tranche d'une cohorte synthétique unique, découpée artificiellement.
2. **Identité et signature** : chaque contribution est associée à une clé et signée.
3. **Blockchain de consortium** : les enveloppes canoniques, empreintes SHA-256 et références sont ancrées dans Hyperledger Besu, où quatre validateurs votent chaque bloc.
4. **Certification avant inférence** : une décision n'est produite que si le modèle déployé correspond à un modèle confirmé.

Les données, les mises à jour NPZ et les modèles restent dans le stockage privé local ; la blockchain conserve les preuves et les références nécessaires à l'audit.

---

## 3. Architecture

```mermaid
flowchart LR
    C1[Clinique 1<br/>processus Python] --> S[Service / orchestrateur]
    C2[Clinique 2<br/>processus Python] --> S
    C3[Clinique 3<br/>processus Python] --> S
    S --> O[Outbox SQLite<br/>durable]
    O --> L{Passerelle}
    L --> B[Besu QBFT<br/>contrat Solidity<br/>4 validateurs]
    L -.->|tests| LL[Simulateur<br/>SQLite]
    S --> P[Stockage privé<br/>modèles, mises à jour, cas]
    P --> I[Inférence certifiée]
    I --> D[Décision + explication]
    D --> O
    U[Console React] --> A[API FastAPI]
    A --> S
    A --> L
```

**Frontières importantes :** les cliniques sont trois processus Python distincts et les validateurs quatre conteneurs, mais tous s'exécutent sur le même hôte. Le serveur local peut donc lire les fichiers des cliniques ; les signatures attribuent une contribution à une clé locale, pas à un établissement réel.

---

## 4. Le pipeline complet

```mermaid
sequenceDiagram
    participant C as Processus cliniques
    participant S as Service
    participant O as Outbox
    participant R as Blockchain
    participant U as Utilisateur

    S->>O: Modèle initial signé
    O->>R: Ancrage du root
    S->>C: Parent + configuration
    C->>C: Entraînement local déterministe
    C->>S: Mise à jour NPZ + métadonnées signées
    S->>O: Contributions dépendantes du parent
    O->>R: Soumission idempotente
    R-->>S: Contributions confirmées
    S->>S: Vérification + agrégation
    S->>O: Modèle global + résultats acceptés/rejetés
    O->>R: Ancrage du modèle
    R-->>S: Modèle confirmé et déployé
    U->>S: Cas synthétique
    S->>S: Vérification du hash du modèle
    S->>S: Inférence + explication
    S->>O: Décision signée
    O->>R: Ancrage de la décision
    U->>R: Parcours de provenance
```

### Étapes d'un round

1. Le service crée ou recharge le modèle parent.
2. `launch_clinics` démarre un processus par clinique.
3. Chaque processus entraîne localement le modèle choisi et produit une mise à jour : une différence de poids, ou de nouveaux arbres.
4. La mise à jour est sérialisée canoniquement, hachée et signée par l'identité de la clinique.
5. L'outbox attend la confirmation de toutes les contributions.
6. Le service vérifie les artefacts puis agrège les mises à jour acceptées.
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

### Contrôles à l'écriture

Le contrat Solidity, exécuté par chaque validateur, vérifie notamment :

- l'auteur et son rôle ;
- l'unicité des identifiants ;
- le parent et le round ;
- les références de contributions ;
- les doublons de clinique ;
- le hash du modèle et de l'explication.

La passerelle Python vérifie en plus le schéma des métadonnées JSON et leur correspondance avec ces champs.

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
- **Robuste** : calcule la distance de chaque mise à jour à la médiane et rejette les contributions au-delà du seuil. Pour les arbres, la distance porte sur leurs prédictions.

Les mêmes mises à jour empoisonnées sont réutilisées pour comparer les stratégies : **AUC de 0,90 avec le filtre robuste, 0,20 avec FedAvg**. Le modèle enregistré contient :

- le parent ;
- les contributions acceptées ;
- les contributions rejetées et la raison ;
- la stratégie et le seuil ;
- les métriques de validation et de test (AUC, sensibilité, spécificité, exactitude).

La stratégie robuste réduit l'influence de la mise à jour anormale, mais elle ne constitue pas une garantie générale contre les comportements byzantins.

---

## 8. Certification, décision et explication

Avant une inférence, le service :

1. charge une copie privée du modèle déployé ;
2. recalcule son empreinte ;
3. vérifie qu'un modèle confirmé porte exactement cette empreinte ;
4. refuse l'inférence si la blockchain est indisponible, si elle n'avance plus ou si le modèle a été substitué.

La décision contient :

- l'identifiant du modèle et son round ;
- la probabilité calculée ;
- l'empreinte de l'explication ;
- l'identité de la clinique ;
- le cas synthétique pseudonymisé.

L'explication donne la part de chaque variable dans le logit : gradients intégrés pour les réseaux et la régression, TreeSHAP pour les arbres. Son hash est ancré dans le registre. La vérification compare les octets téléchargés à l'empreinte enregistrée.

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

## 10. Une vraie blockchain de consortium

### Hyperledger Besu, par défaut

- Quatre validateurs, un par organisation : le serveur et trois cliniques.
- Consensus QBFT : trois votes sur quatre pour accepter un bloc, qui est alors définitif.
- Réseau fermé : nœuds et comptes autorisés un par un, gaz gratuit.
- Contrat Solidity `FedTrace` : rôles, signatures, parents, rounds, références et doublons.

| Validateurs arrêtés | Effet mesuré |
|---|---|
| 1 sur 4 | Aucun arrêt, le client passe au validateur suivant |
| 2 sur 4 | Plus aucun bloc : les preuves attendent, les prédictions sont refusées |
| Retour des deux | Reprise en 41 secondes, sans perte ni doublon |

### Simulateur SQLite, pour les tests

- Chaîne de hash locale, sans Docker, en quelques millisecondes.
- Ne représente pas un consensus distribué.

Le consensus est réel, mais les quatre validateurs tournent sur une seule machine : ce prototype ne démontre pas la gouvernance d'un consortium.

---

## 11. Démonstration recommandée

### Préparer

```bash
python -m scripts.network
python -m fedtrace.cli demo --rounds 3 --clinics 3 --epochs 6 --seed 42
python -m fedtrace.cli serve
```

Ouvrir `http://127.0.0.1:8000`, puis utiliser le jeton local pour lancer une expérience.

### Montrer dans la console

1. Le tableau de bord, les trois cliniques et le numéro de bloc qui avance.
2. Les contributions signées et leurs reçus confirmés.
3. Le modèle déployé et sa chaîne de parents.
4. Une inférence synthétique et la part de chaque variable.
5. La vérification de l'explication téléchargée.
6. La provenance complète jusqu'au modèle initial.
7. L'état des validateurs, puis l'arrêt de l'un d'eux.

### Montrer les scénarios

```bash
python -m scripts.scenarios
```

- **A** : parcours nominal et provenance.
- **B** : octets d'explication modifiés, vérification refusée.
- **C** : modèle substitué, inférence refusée.
- **D** : mêmes mises à jour empoisonnées comparées en robuste et FedAvg.
- **E** : panne après entraînement, reprise durable sans doublon.
- **F** : arrêt d'un puis de deux validateurs, et reprise.

---

## 12. Résultats

Qualité des modèles sur les cas réservés par le serveur, dix graines :

| Modèle | AUC | Sensibilité | Spécificité |
|---|---|---|---|
| Réseau de neurones | 0,93 | 87 % | 81 % |
| XGBoost | 0,91 | 87 % | 79 % |
| Régression logistique | 0,84 | 81 % | 75 % |

Coût de la certification d'un round, trois graines et deux tailles de modèle :

- **4 secondes sur Besu**, une par preuve, quelle que soit la taille du modèle ;
- moins de 0,1 seconde sur le simulateur ;
- gaz presque constant : 3,95 M contre 3,96 M quand le modèle est 26 fois plus gros.

Vérifications : 30 falsifications d'explication détectées sur 30, aucun faux refus sur 30 inférences, 6 refus sur 6 pannes. Les tests et les scénarios A à F sont consignés dans `reports/VALIDATION.md`. Ces mesures portent sur un prototype et des données synthétiques, sur un poste de développement.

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

- Les données et les mises à jour ne sont pas confidentielles : le hachage ne chiffre rien.
- Les clés des cliniques et des validateurs sont administrées sur le même hôte.
- Les volumes d'échantillons sont déclarés et non vérifiés indépendamment.
- Il n'y a pas de confidentialité différentielle ni d'agrégation sécurisée.
- Les validateurs ne sont pas répartis entre des organisations indépendantes, et aucun validateur malveillant n'a été simulé.
- La robustesse testée est une stratégie d'agrégation, pas une preuve de sécurité byzantine.
- Le prototype n'a pas été testé sur un réseau hospitalier ni sur des données patients.

Les suites naturelles sont un jeu de données réel, une répartition des validateurs entre établissements, une politique de gestion des clés, une protection des artefacts hors chaîne et une évaluation indépendante sur des données adaptées.

---

## Conclusion

**FedTrace transforme un modèle fédéré en objet auditable :** chaque contribution est signée, chaque modèle est relié à ses parents, chaque décision est liée à un modèle confirmé et l'explication exacte peut être vérifiée après coup.

La valeur principale du prototype est la traçabilité de bout en bout, avec des limites de confiance clairement exposées.
