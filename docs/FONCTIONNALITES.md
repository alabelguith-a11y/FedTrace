# Fonctionnalités de FedTrace

## Présentation

FedTrace est un prototype académique qui combine apprentissage fédéré, signatures numériques et registre de preuves. Son objectif est de rendre vérifiable le parcours complet d'un modèle : origine des contributions, méthode d'agrégation, certification du modèle et décision produite.

Le projet utilise uniquement des données synthétiques. Il sert à démontrer la traçabilité et l'intégrité d'un processus de recherche, et ne constitue pas un outil de diagnostic médical.

## Fonctionnalités principales

### Apprentissage fédéré

- Plusieurs cliniques simulées entraînent localement un modèle de classification.
- Trois familles de modèles au choix : réseau de neurones (par défaut), arbres boostés XGBoost et régression logistique comme référence.
- Les données proviennent d'une cohorte synthétique unique, découpée artificiellement entre les cliniques ; chaque clinique ne garde que sa tranche.
- Les données brutes restent dans les partitions locales des cliniques.
- Chaque clinique produit une mise à jour de modèle et déclare le volume d'échantillons utilisé.
- Les paramètres de l'expérience sont reproductibles : famille de modèle, nombre de cliniques, rounds, époques, dimensions, graines et distribution des données.
- Les contributions peuvent être agrégées avec FedAvg ou avec une stratégie robuste basée sur la médiane et la distance aux autres contributions.

### Preuves signées

Chaque contribution est convertie dans un format canonique puis associée à une empreinte SHA-256. L'enveloppe est signée avec une clé secp256k1 liée à l'identité de la clinique. Le registre conserve notamment :

- l'identité récupérée à partir de la signature ;
- le round et l'expérience concernés ;
- le modèle parent ;
- l'empreinte de la mise à jour ;
- le nombre d'échantillons déclaré ;
- l'état de la contribution dans le processus.

Les signatures empêchent de présenter une contribution comme provenant d'une autre identité autorisée. Elles attestent l'utilisation d'une clé enregistrée, et non l'identité réelle ou l'indépendance administrative d'un établissement.

### Agrégation et détection de contributions anormales

Le service attend les contributions nécessaires, vérifie leurs dépendances, puis construit un modèle global. La stratégie robuste compare les mises à jour entre elles et peut exclure une contribution trop éloignée du centre calculé. Le modèle enregistré conserve les contributions retenues, les contributions rejetées et la raison numérique de chaque rejet.

Le système permet ainsi de comparer une agrégation robuste à FedAvg dans les mêmes conditions expérimentales. Pour les réseaux, la comparaison porte sur les paramètres. Deux forêts d'arbres n'ont pas de distance naturelle : pour XGBoost, elle porte sur leurs prédictions pour les mêmes cas de validation du serveur.

Cette fonction illustre la détection d'un empoisonnement manifeste, mais ne constitue pas une garantie générale contre les attaques collusives, discrètes ou fondées sur de fausses déclarations de volume.

### Registre de provenance

Les preuves sont organisées en chaîne :

```text
racine du modèle
        ↓
contributions d'un round
        ↓
modèle agrégé
        ↓
décision et explication
```

Chaque enregistrement possède un identifiant stable, un parent et des références vers les éléments nécessaires à sa vérification. La provenance peut être parcourue depuis une décision jusqu'au modèle, aux contributions et au modèle initial.

FedTrace propose deux registres derrière la même interface :

- par défaut, une blockchain Hyperledger Besu à quatre validateurs (consensus QBFT), avec le contrat Solidity `FedTrace` ;
- un simulateur local fondé sur SQLite et chaîné par empreintes, pour les tests sans Docker.

La blockchain continue de fonctionner si un validateur sur quatre s'arrête. Au-delà, elle se bloque sans rien falsifier : les preuves attendent et les prédictions sont refusées jusqu'au retour des validateurs. Voir [le réseau Besu](BESU.md).

Le contrat vérifie les rôles, les signatures, les parents, les rounds, les références, les doublons et la cohérence structurelle des preuves soumises par la passerelle autorisée.

### Certification des modèles

Un modèle ne peut pas être utilisé pour une inférence simplement parce qu'un fichier de poids existe. Avant chaque inférence, le service :

1. charge une copie privée des poids ;
2. recalcule leur empreinte ;
3. vérifie que cette empreinte correspond à un modèle enregistré et certifié ;
4. refuse l'inférence si le registre est indisponible ou si le modèle n'est pas reconnu.

Cette porte de certification détecte notamment le remplacement ou la modification d'un modèle après son enregistrement.

### Explications et décisions vérifiables

Pour chaque décision synthétique, FedTrace conserve :

- le modèle exact utilisé ;
- le cas pseudonymisé ;
- la probabilité calculée ;
- l'explication détaillée des contributions des variables ;
- l'empreinte des octets exacts de l'explication ;
- la référence vers la preuve du modèle.

L'explication indique combien chaque variable a poussé le résultat vers le haut ou vers le bas, à partir d'une valeur de départ. La méthode dépend du modèle : gradients intégrés pour les réseaux et la régression, TreeSHAP pour les arbres. La valeur de départ et les parts, additionnées, redonnent le logit. Elle décrit le calcul effectué, sans prétendre fournir une explication causale ou médicale.

Une modification de l'explication hors registre est détectable grâce à son empreinte. La vérification contrôle à la fois le modèle référencé et le contenu de l'explication.

### Reprise durable

Les écritures vers le registre passent par une outbox persistante. Elle conserve les enveloppes, leurs dépendances, leur état et les tentatives de soumission. Le système distingue les états `pending`, `submitted`, `confirmed` et `failed`.

Cette fonction permet :

- de reprendre une opération après un arrêt du serveur ;
- d'éviter les doublons lorsqu'une réponse est perdue ;
- de conserver les erreurs permanentes pour audit ;
- de restaurer le round et la phase active ;
- de reprendre une décision calculée mais pas encore confirmée.

### Console d'audit

L'interface web française présente les informations fonctionnelles du processus :

- vue d'ensemble de l'expérience et de l'état du registre ;
- contributions et volumes déclarés par clinique ;
- modèles, stratégies d'agrégation et métriques (AUC, sensibilité, spécificité, exactitude) ;
- état de la blockchain : dernier bloc, validateurs connectés, contrat ;
- arbre de provenance dépliable ;
- décisions et vérification des explications ;
- registre, reçus et éléments en attente de reprise ;
- simulations de comportement nominal ou d'attaque ;
- résultats de benchmarks.

Les empreintes peuvent être développées et copiées. Les erreurs, les exclusions et les états de confirmation restent visibles afin de distinguer une preuve confirmée d'une opération encore en attente.

## Garanties fonctionnelles

FedTrace garantit, dans les hypothèses du prototype :

- l'intégrité des enveloppes signées ;
- la cohérence des relations entre parents, contributions, modèles et décisions ;
- la détection d'un modèle ou d'une explication dont l'empreinte ne correspond plus à la preuve ;
- l'idempotence des écritures répétées ;
- la reconstruction de la provenance d'une décision ;
- la reprise des écritures persistées après une interruption.

Ces garanties portent sur la cohérence et la provenance enregistrées. Elles ne garantissent ni la qualité clinique du modèle, ni la confidentialité des données, ni l'honnêteté des volumes déclarés, ni l'autonomie réelle de cliniques simulées sur une même machine.

## Limites du périmètre

Le prototype ne fournit pas :

- de validation médicale ou d'utilisation sur des patients réels ;
- de chiffrement applicatif des données au repos ;
- de confidentialité différentielle ou d'agrégation sécurisée ;
- de PKI hospitalière, de rotation ou de révocation clinique des clés ;
- de validateurs hébergés par des établissements indépendants : les quatre tournent sur la même machine ;
- de protection contre un validateur ou une passerelle malveillants ;
- de preuve indépendante de la taille des cohortes ;
- de protection contre un dépositaire local compromis.

Le hachage garantit l'intégrité d'un contenu connu ; il ne le rend pas secret. La certification prouve qu'un modèle correspond aux preuves enregistrées, pas qu'il est statistiquement ou médicalement fiable.
