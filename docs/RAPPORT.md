# Rapport technique FedTrace

## Objet et résultat

FedTrace réalise un parcours d'apprentissage fédéré synthétique dont chaque modèle et chaque décision peuvent être reliés à leurs preuves d'origine. Les preuves sont écrites dans une blockchain de consortium Hyperledger Besu à quatre validateurs ; un simulateur SQLite sert aux tests rapides. Les cliniques entraînent au choix un réseau de neurones, des arbres boostés ou une régression logistique. Le prototype détecte les falsifications d'explication et refuse les modèles non certifiés. Les résultats sont pédagogiques et sans validation clinique.

Le document `Projet 5.docx` est la spécification normative ; le complément utilisateur exige aussi signatures, reprise durable, interface française, mesures répétées et tests. [La matrice](EXIGENCES.md) distingue cette portée des extensions non réalisées. Python, PyTorch, XGBoost, FastAPI, React TypeScript, SQLite, Solidity et Besu sont des choix du prototype ; celui du registre est justifié dans [l'ADR](ADR-001-registre.md).

## Architecture et confiance

Les cliniques sont des processus Python séparés, lancés simultanément par le serveur sur une seule machine. Elles possèdent des clés distinctes, recalculent la cohorte synthétique commune et n'en gardent que leur tranche, entraînent puis sauvegardent leur mise à jour et signent son empreinte. Le serveur reçoit les mises à jour, le nombre déclaré d'échantillons d'entraînement et la configuration. Aucune ligne du jeu de données n'est renvoyée dans les messages de travailleurs. L'administrateur du poste conserve néanmoins l'accès physique à toutes les partitions et clés : cette séparation ne constitue pas une isolation hospitalière.

Le serveur orchestre les phases, valide les empreintes, attend les confirmations, agrège et évalue. Le registre n'effectue aucun apprentissage ni calcul d'agrégation. Les modèles NPZ, cas JSON et explications JSON restent dans `runtime`, exclu du contrôle de version. Le stockage emploie des chemins résolus contrôlés, des écritures temporaires puis remplacements atomiques et NPZ sans pickle. Les bases SQLite utilisent WAL et synchronous FULL. Les permissions POSIX sont restreintes lors de la création ; sous Windows, la protection dépend des ACL héritées du compte. Aucun chiffrement applicatif au repos n'est revendiqué.

Le dépositaire local détient les clés et un jeton d'administration. Les appels HTTP d'écriture sont authentifiés par ce jeton ; l'identité d'une décision HTTP est fixée à la clinique 1 autorisée par ce dépositaire. Un champ clinic fourni par le client est refusé. Les identités des contributions viennent des signatures récupérées, jamais d'un nom déclaré seul. Il n'existe pas de PKI réelle de consortium, de rotation automatique ni de séparation des administrateurs.

## Données et apprentissage

Le jeu synthétique comporte par défaut six variables standardisées, désignées inflammation, auto-anticorps, fatigue, douleur, marqueur et âge synthétiques. Ces noms sont illustratifs : les valeurs ne proviennent d'aucun protocole clinique et aucune distribution médicale n'est reproduite ou validée. Les variables suivent une loi normale centrée réduite. L'étiquette binaire vient d'une combinaison linéaire fixée, d'une interaction entre l'inflammation et les auto-anticorps (leur produit compte en plus de chacun) et d'un bruit normal, avec un seuil à zéro. L'interaction a été ajoutée volontairement : une régression logistique ne peut pas l'exprimer, un réseau ou des arbres le peuvent. Il s'agit d'une règle mathématique artificielle.

Conformément à la section 12 du cahier des charges, les données proviennent d'**une seule cohorte synthétique découpée artificiellement** entre les cliniques (`federation.dataset` puis `split`) : 1 200 cas pour trois cliniques. Le serveur en réserve 15 % pour la validation et 15 % pour le test, que les cliniques n'utilisent jamais ; le reste est réparti en 210, 280 et 350 cas, sans recouvrement. En mode non IID, la cohorte est triée selon un score bruité (somme des variables plus un bruit normal) puis découpée en tranches contiguës : chaque clinique reçoit une sous-population décalée mais chevauchante. En mode IID, l'ordre est une permutation aléatoire. Chaque processus clinique recalcule la même cohorte depuis la graine commune et ne conserve que sa tranche ; cette pratique de simulation est déclarée ici et ne représente pas l'hétérogénéité de véritables établissements. La partition locale est 60 % entraînement, 20 % validation et le solde test, soit 126, 168 et 210 exemples d'entraînement. Les métadonnées de contribution signées consignent la graine de cohorte et l'indice de tranche. Les métriques globales (exactitude, sensibilité, spécificité, AUC, perte logarithmique) sont calculées par le serveur sur ses propres cas réservés et ancrées avec chaque modèle.

Trois familles de modèles sont disponibles (`fedtrace/models.py`), choisies parce qu'elles sont les plus courantes sur des données médicales tabulaires :

| Famille | Entraînement local | Fusion | Explication |
|---|---|---|---|
| Régression logistique, référence | PyTorch, Adam | Moyenne pondérée des paramètres | Gradients intégrés, exacts dans ce cas |
| Réseau de neurones, par défaut | PyTorch, Adam, deux couches cachées de 32 et 16 neurones | Moyenne pondérée des paramètres | Gradients intégrés |
| Arbres boostés | XGBoost, profondeur 3, un arbre par époque | Arbres de chaque clinique ajoutés au modèle, pondérés | TreeSHAP |

Pour les arbres, chaque clinique prolonge le modèle global courant : ses nouveaux arbres corrigent les erreurs qui restent sur ses propres cas. Le serveur les ajoute avec un coefficient proportionnel au volume déclaré, ce qui revient à moyenner leurs prédictions. Le modèle grandit donc à chaque round, alors que celui d'un réseau garde sa taille. Le modèle initial, tiré de la graine pour les réseaux et vide pour les arbres, fait l'objet d'un ancrage racine explicite. La famille et le nombre de variables sont ancrés avec chaque modèle : l'inférence ne lit pas la configuration locale.

La famille de modèle, le nombre de cliniques, les rounds, époques, graines, dimensions et partitions non IID sont configurables. Les tailles de cohortes suivent une règle déterministe croissante par clinique. Des graines et algorithmes déterministes rendent les exécutions reproductibles dans l'environnement verrouillé. La documentation officielle [PyTorch 2.8](https://docs.pytorch.org/docs/2.8/notes/randomness.html) ne garantit pas l'identité des résultats entre versions et plateformes ; le projet ne fait pas cette promesse. Les tests de canonicalisation concernent des valeurs identiques indépendamment de l'entraînement.

## Agrégation et attaque démontrée

FedAvg pondère chaque mise à jour par le nombre déclaré de cas d'entraînement. Ce nombre n'est pas vérifié indépendamment. La stratégie robuste calcule la médiane coordonnée par coordonnée des mises à jour puis la distance euclidienne de chaque contribution à ce centre. Pour les réseaux, elle compare les paramètres. Deux ensembles d'arbres n'ont pas de paramètres comparables : elle compare alors leurs prédictions sur les cas de validation du serveur. Elle exclut une distance supérieure à trois fois la médiane des distances, avec seuil plancher 10⁻⁶, et applique FedAvg aux autres contributions. Les raisons numériques du rejet sont ancrées.

L'attaque reproductible multiplie la mise à jour de la dernière clinique par −30 (son coefficient, dans le cas des arbres). Les contributions sont ancrées avant que leur sort soit décidé. Le scénario D utilise les **mêmes fichiers et les mêmes empreintes** pour les deux agrégateurs ; un enregistrement FedAvg supplémentaire référence les trois mêmes contributions et le même parent, tandis que le modèle robuste en rejette une. Le modèle FedAvg rejoué est conservé hors chaîne et ses métriques de test sont calculées. Lors de l'exécution du 23 décembre 2026, l'AUC de test est de 0,905 avec le filtre robuste et de 0,197 avec FedAvg, à partir des mêmes mises à jour.

Avec trois cliniques, le filtre suppose notamment deux contributions suffisamment proches. Les distributions honnêtes très hétérogènes peuvent provoquer de faux rejets ; une attaque discrète, des auteurs collusifs ou des déclarations de volume mensongères peuvent échapper au filtre. Il ne s'agit pas d'une preuve de résistance générale à l'empoisonnement. Les exclusions rendent la décision d'agrégation auditable, sans rendre sa qualité automatiquement correcte.

## Canonicalisation et identité

[Le format v1](CANONICALISATION.md) décrit tous les champs binaires, les longueurs, les noms triés, formes, types, ordre little endian et valeurs contiguës. Le hash distingue un modèle complet d'une mise à jour. NaN, infinis et dtypes non numériques sont refusés. Les octets des checkpoints PyTorch ou d'une archive NPZ ne servent pas de représentation canonique.

Les métadonnées sont du JSON UTF-8 déterministe dans cet environnement Python. Les enveloppes portent une signature secp256k1 du SHA-256 des octets canoniques, avec domaine personal-sign Ethereum. Le registre récupère l'adresse et l'associe au rôle enregistré. L'attribution prouve l'usage d'une clé autorisée ; elle ne prouve pas qu'un établissement hospitalier réel a contrôlé cette clé. La compromission ou la gestion commune des clés limite toute non-répudiation organisationnelle.

## Registres et provenance

Le simulateur ajoute des enregistrements SQLite, chaînés par SHA-256 du hash précédent concaténé aux octets de l'enveloppe. Chaque ID est stable et unique ; répéter la même enveloppe récupère le reçu, la modifier sous le même ID produit un conflit. Les références de contribution doivent correspondre au bon parent, à l'expérience et au round. Les parents doivent être des modèles du round précédent. La liste d'exclusions et ses raisons appartient au modèle signé. Les décisions référencent le modèle exact, son empreinte, l'explication, une clinique, un pseudonyme aléatoire et une probabilité.

Une transaction du simulateur est un reçu **local**, distinct d'une transaction blockchain. Un administrateur de la base peut reconstruire toute la chaîne : sans témoin externe, le chaînage seul ne protège pas contre une réécriture complète.

Le contrat Solidity EVM conserve les métadonnées et leurs signatures, les champs structurés, les références et un index historique. Il vérifie l'autorité de la passerelle, le rôle du signataire récupéré, les dépendances, rounds, doublons et références structurées. Le validateur Python reste responsable de la cohérence entre JSON signé et paramètres structurés soumis au contrat. Une passerelle malveillante peut donc mentir sur cette correspondance : cette confiance ne doit pas être masquée par la présence d'une blockchain.

Ce contrat est exécuté par **quatre validateurs Hyperledger Besu**, un par organisation, qui votent chaque bloc selon le protocole QBFT. Chaque validateur rejoue les transactions, applique donc les règles du contrat lui-même et garde sa copie de la chaîne. Le réseau est fermé : les nœuds n'acceptent que leurs trois pairs, et seulement les transactions du compte passerelle. Le gaz est gratuit. [Le réseau Besu](BESU.md) détaille sa composition, son démarrage et ses limites.

L'adaptateur signe chaque transaction, attend le bloc qui la contient puis relit l'événement. Un bloc QBFT est définitif dès sa création : aucune réorganisation n'est possible, un reçu réussi suffit. La validation réalisée comporte 10 preuves : racine, six contributions, deux modèles agrégés et une décision, avec trois modèles dans l'historique de clé. Les identifiants de transaction, numéros de blocs et consommations de gaz figurent dans `reports/evm-validation.json`, ceux des scénarios dans `reports/scenarios-evm.json`.

Les pannes sont testées sur le réseau réel. Dans le scénario E, le client perd l'accès au réseau, y compris dans le nouveau processus de reprise. Dans le scénario F, des validateurs sont arrêtés. Avec un validateur en moins, le client passe au suivant et un round complet est ancré. Avec deux validateurs en moins, la majorité requise de trois sur quatre n'est plus atteinte et aucun bloc n'est produit : la décision en cours reste en attente et les suivantes sont refusées. Au retour des validateurs, les blocs reprennent après 41 secondes et la décision est confirmée, sans perte ni doublon. Un nœud isolé répond encore aux lectures ; le client déclare donc indisponible toute chaîne sans bloc depuis 15 secondes, pour ne jamais certifier un modèle sur un état périmé.

La provenance se reconstruit récursivement depuis la décision vers son modèle, tous ses parents puis leurs contributions retenues et rejetées. Le modèle initial clôt l'arbre. Les deux adaptateurs offrent aussi l'historique de clé, la vérification de modèle et celle de décision/explication.

## Reprise et certification

L'outbox persiste les enveloppes avant soumission, avec dépendances, états pending/submitted/confirmed/failed et tentatives. Les pannes temporaires déclenchent un backoff exponentiel de 0,5 seconde à 60 secondes ; les erreurs de validation permanentes restent failed, visibles à l'opérateur. Au redémarrage, les écritures submitted sont recherchées par ID avant renvoi : une réponse perdue n'ajoute pas de doublon.

Le round conserve sa phase durable. Les résultats des travailleurs sont sauvegardés avant leur mise en file. Les enveloppes exactes des modèles et décisions sont aussi sauvegardées avant enqueue pour récupérer un arrêt à cette frontière sans changer timestamp ou signature. Le serveur sert un seul orchestrateur par répertoire, avec verrou local ; plusieurs workers serveur sur la même base ne sont pas supportés.

L'agrégation attend toutes les contributions confirmées et leur relecture en ligne. Le modèle n'est publié qu'après confirmation de son propre ancrage. Avant **chaque** inférence, le service charge une copie privée des poids, recalcule son empreinte et vérifie le modèle précis dans le registre disponible. Un défaut de certification produit `uncertified_model` ; une panne produit HTTP 503 et `ledger_unavailable` ou un motif EVM explicite. Les poids privés deviennent non modifiables pour cette inférence ; le service ne recharge pas un chemin mutable après le contrôle.

Si la décision ne peut être ancrée après calcul, son artefact et son enveloppe sont conservés et son état rendu est pending, jamais confirmed. La reprise du service la soumet ultérieurement. Les essais couvrent aussi le crash avant enqueue et la réponse perdue.

## Explications et confidentialité

L'explication attribue à chaque variable sa part dans le logit, à partir d'une valeur de départ, et consigne la méthode, la famille et l'empreinte du modèle. Pour les réseaux et la régression, il s'agit des **gradients intégrés** : on suit le chemin du cas moyen (toutes les variables à zéro) jusqu'au patient et on cumule l'effet de chaque variable. Pour les arbres, il s'agit de **TreeSHAP**, calculé par XGBoost. Dans les deux cas, la valeur de départ et les parts redonnent le logit, à 0,01 près pour le réseau (intégration numérique sur 1 024 pas). L'explication est déterministe et décrit effectivement le calcul. Elle n'affirme aucune causalité médicale. Les octets UTF-8 exacts sont livrés dans `explanation_artifact` et par téléchargement HTTP, avec leur SHA-256 ; leur modification hors chaîne est détectée même si seule la mise en forme change.

Les cas reçoivent des UUID aléatoires et non des hashes de noms. Aucun poids, cas brut, explication ni secret n'est écrit dans le registre. Une probabilité et un pseudonyme constituent néanmoins des métadonnées potentiellement sensibles. La fédération seule ne garantit pas la confidentialité ; hashing ne fournit pas de confidentialité ; aucune DP ni agrégation sécurisée n'est activée. Les configurations de confidentialité consignent honnêtement ces absences.

## Expériences et résultats réellement mesurés

Toutes les mesures de cette section ont été relevées le 23 décembre 2026 sur le poste Linux de développement (Python 3.14, PyTorch 2.15 CPU, XGBoost 3.5). Les protocoles, les commandes et leurs limites sont dans [BENCHMARKS](BENCHMARKS.md).

### Qualité des modèles

Dix graines, trois cliniques non IID, trois rounds, filtre robuste. Moyenne ± écart-type sur les cas de test réservés par le serveur, avec un seuil de décision de 0,5 :

| Famille | AUC | Sensibilité | Spécificité | Exactitude | Taille du modèle |
|---|---|---|---|---|---|
| Régression logistique | 0,842 ± 0,023 | 0,808 ± 0,047 | 0,747 ± 0,031 | 0,781 ± 0,035 | 28 octets |
| Réseau de neurones | 0,927 ± 0,012 | 0,870 ± 0,041 | 0,808 ± 0,034 | 0,842 ± 0,016 | 3 ko |
| XGBoost | 0,913 ± 0,022 | 0,871 ± 0,031 | 0,788 ± 0,041 | 0,834 ± 0,028 | 64 ko environ |

Les deux modèles non linéaires dépassent la régression logistique. C'est attendu : les données contiennent une interaction qu'elle ne peut pas exprimer. L'écart entre le réseau et XGBoost est du même ordre que leur dispersion, ces essais ne les départagent donc pas. Ces chiffres décrivent une règle artificielle, pas la détection d'une maladie ; ils seront à refaire sur des données réelles.

### Coût de la certification

Trois graines et deux tailles du réseau de neurones sont mesurées, avec trois modes appariés utilisant exactement les mêmes mises à jour pour chaque paire. Une seule durée d'entraînement réellement observée est partagée entre les modes ; les ancrages et vérifications sont ensuite effectivement chronométrés. La configuration « modèle seul » est une ablation de checkpoint global indépendant, sans généalogie de contributions ni porte d'inférence, pas une variante certifiée du produit.

**Consortium Besu, quatre validateurs**

| Variables | Octets du modèle | Mode | Durée moyenne ± écart-type (s) | Temps moyen d'ancrage (s) | Transactions/round | Octets signés moyens/round | Gaz moyen/round |
|---|---|---|---|---|---|---|---|
| 6 | 3 076 | Fédération seule | 1,991 ± 0,044 | 0 | 0 | 0 | 0 |
| 6 | 3 076 | Modèle seul | 3,000 ± 0,031 | 1,011 | 1 | 999,7 | 918 804 |
| 6 | 3 076 | Contributions et certification | 5,958 ± 0,007 | 3,967 | 4 | 4016,7 | 3 947 772 |
| 600 | 79 108 | Fédération seule | 2,058 ± 0,048 | 0 | 0 | 0 | 0 |
| 600 | 79 108 | Modèle seul | 2,993 ± 0,052 | 0,938 | 1 | 1026,3 | 934 013 |
| 600 | 79 108 | Contributions et certification | 5,998 ± 0,136 | 3,937 | 4 | 4059,0 | 3 963 153 |

**Simulateur SQLite**

| Variables | Octets du modèle | Mode | Durée moyenne ± écart-type (s) | Temps moyen d'ancrage (s) | Preuves/round | Octets signés moyens/round | Croissance physique moyenne (octets) |
|---|---|---|---|---|---|---|---|
| 6 | 3 076 | Fédération seule | 2,023 ± 0,038 | 0 | 0 | 0 | 0 |
| 6 | 3 076 | Modèle seul | 2,038 ± 0,041 | 0,017 | 1 | 999,7 | 0 |
| 6 | 3 076 | Contributions et certification | 2,066 ± 0,038 | 0,045 | 4 | 4016,7 | 8 192 |
| 600 | 79 108 | Fédération seule | 2,146 ± 0,030 | 0 | 0 | 0 | 0 |
| 600 | 79 108 | Modèle seul | 2,177 ± 0,034 | 0,031 | 1 | 1026,3 | 0 |
| 600 | 79 108 | Contributions et certification | 2,217 ± 0,014 | 0,076 | 4 | 4059,0 | 8 192 |

**Sur Besu, certifier un round ajoute environ quatre secondes**, une par preuve, parce que le réseau produit un bloc par seconde et que les preuves partent l'une après l'autre. C'est deux fois la durée de ce très petit entraînement (deux secondes, surtout le démarrage des processus Python). Ce coût ne dépend pas du modèle : il serait le même après une heure d'entraînement. Il dépend du nombre de cliniques, à raison d'une seconde chacune. Sur le simulateur, le surcoût est de 0,04 à 0,07 seconde, soit 2,1 % et 3,3 %. L'écart entre les deux est le prix du consensus.

**Le volume écrit sur la chaîne est quasi constant.** Quand la taille du modèle est multipliée par 26, le gaz du mode complet augmente de 0,4 % (3,948 M contre 3,963 M), comme attendu par la section 4 du cahier des charges. L'empreinte reste de 32 octets ; seules les dimensions et les métriques font varier les métadonnées. Les tailles excluent le modèle initial, l'enrôlement des identités et les décisions postérieures de mesure. Sur le simulateur, une croissance physique nulle correspond à la réutilisation de pages SQLite déjà allouées, pas à une absence d'écriture.

Reconstruire la provenance d'un round prend de 45 à 67 ms sur Besu et de 0,2 à 0,3 ms sur le simulateur. Sur chaque registre, les 30 falsifications d'explication testées ont toutes été détectées (30/30), les 30 inférences avec registre sain n'ont produit aucun faux refus (0/30) et les six essais de panne ont produit six refus. Ces petits échantillons ne permettent pas de conclure à un taux universel de détection ou de disponibilité.

Ces durées ne se comparent pas à celles des versions précédentes de ce rapport, où un entraînement prenait 14 secondes : l'ancien code, relancé le 23 décembre sur le même poste, prend lui aussi deux secondes. L'écart ne vient donc pas du code. Les anciennes mesures, dont celles sur Ganache, restent dans l'historique Git.

![Mesures appariées, consortium Besu](../benchmarks/evm/comparison.png)

![Mesures appariées, simulateur](../benchmarks/comparison.png)

Les données brutes et écarts-types sont versionnés dans `benchmarks/evm/` et `benchmarks/`. Les scénarios A–F, les tests backend, les tests de contrat, le build TypeScript et le test navigateur sont consignés avec leurs résultats dans [VALIDATION](../reports/VALIDATION.md).

## Interface et limites résiduelles

La console française affiche les cliniques, volumes déclarés, hashes développables et copiables, reçus avec leur numéro de bloc, l'état des validateurs, familles de modèles, stratégies, métriques, exclusions et erreurs. L'arbre dépliable utilise les enregistrements réels de l'API. Les vues d'inférence, vérification d'explication, file de reprise et benchmark exposent les états distincts. Le bouton de panne n'existe qu'avec le simulateur ; sur Besu, une panne se provoque en arrêtant des validateurs. Des captures et un test navigateur desktop/mobile sont fournis.

Le retrait de Ganache fait passer les signalements npm des outils du contrat de 36 (dont 5 critiques) à 2 : `tmp`, élevé, et `solc` qui en dépend, faible. `tmp` ne sert qu'à un module de `solc` que la compilation n'utilise pas. L'audit de l'interface ne signale plus rien après la mise à jour de Vite en 6.4.6, qui corrige une faille critique de son serveur de développement.

Les limites principales sont l'hôte et le dépositaire communs, y compris pour les quatre validateurs, la passerelle de confiance, l'absence de test avec un validateur malveillant et de PKI hospitalière, de confidentialité différentielle, d'agrégation sécurisée et de validation indépendante des volumes. Un modèle certifié peut être mauvais : l'ancrage atteste la cohérence enregistrée d'un processus dans ses hypothèses de confiance, pas la qualité d'un diagnostic.
