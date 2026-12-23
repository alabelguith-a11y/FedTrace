# Le réseau Besu

FedTrace ancre ses preuves dans une **blockchain de consortium** : quatre validateurs Hyperledger Besu 26.12.1 qui se mettent d'accord sur chaque bloc par le protocole [QBFT](https://besu.hyperledger.org/private-networks/how-to/configure/consensus/qbft). Chacun représente une organisation (le serveur et trois cliniques) et possède sa clé, son disque et sa copie complète de la chaîne.

## Démarrer, arrêter, recommencer

Prérequis : Docker avec Compose et environ 2,5 Go de mémoire libre (600 Mo par validateur).

```bash
npm --prefix contracts ci
npm --prefix contracts run compile
.venv/bin/python -m scripts.network            # 20 s environ, sans effet si le réseau tourne déjà
docker compose -f network/compose.yml stop     # arrêt, la chaîne est conservée
```

Au premier lancement, `scripts.network` crée les clés et le genesis dans `runtime/besu` (ignoré par Git), démarre les conteneurs, attend que chaque validateur voie les trois autres et que les blocs avancent, puis déploie le contrat. Les conteneurs ne redémarrent pas seuls : relancer la même commande après un redémarrage de la machine.

Arrêter le réseau quand il ne sert pas : même au repos, il écrit un bloc par seconde, soit de l'ordre de 0,6 Go par jour pour les quatre nœuds (extrapolé de quelques minutes de mesure).

Pour repartir d'une chaîne vide : `docker compose -f network/compose.yml down`, supprimer `runtime/besu`, relancer `scripts.network`. Les preuves disparaissent avec l'ancienne chaîne. Les modèles entraînés auparavant ne sont donc plus certifiés, et une expérience interrompue ne peut plus reprendre : choisir un nouveau dossier de travail avec `--home`.

## Composition

| Fichier | Rôle |
|---|---|
| `network/genesis.json` | Règles de la chaîne : identifiant 1337, un bloc par seconde, gaz gratuit. Les adresses des validateurs y sont ajoutées à la création |
| `network/besu.toml` | Configuration commune aux quatre nœuds |
| `network/compose.yml` | Conteneurs, adresses et ports |
| `scripts/network.py` | Clés, genesis, listes d'autorisation, démarrage |
| `scripts/deploy.py` | Déploiement du contrat, signé par la passerelle |
| `fedtrace/evm.py` | Client : choix du validateur, transactions, relecture des preuves |

## Un réseau fermé

- **Nœuds** : la découverte est désactivée. Chaque validateur n'accepte que les quatre nœuds de sa liste.
- **Comptes** : chaque validateur refuse toute transaction qui ne vient pas de la passerelle. Le contrat la refuse aussi : ce sont deux barrières indépendantes.
- **RPC** : les ports 8545 à 8548 n'écoutent que sur `127.0.0.1`.
- **Gaz gratuit** : aucune monnaie ne circule, les membres paient en hébergeant leur nœud. Le gaz reste mesuré, car il indique le travail demandé au réseau.

## Pannes

QBFT exige l'accord de plus des deux tiers des validateurs. Avec quatre validateurs, le réseau supporte donc une panne, pas deux. Le scénario F (`python -m scripts.scenarios --scenario F`) arrête réellement des conteneurs :

| Situation | Comportement observé le 23 décembre 2026 |
|---|---|
| Le validateur utilisé par le client s'arrête | Le client passe au suivant ; un round complet est ancré |
| Un deuxième validateur s'arrête | Plus aucun bloc. La décision en cours reste `pending`, les suivantes sont refusées (`ledger_unavailable`) |
| Les deux reviennent | Les blocs reprennent après 41 s ; la décision est confirmée, sans perte ni doublon |

Un nœud privé de quorum répond encore aux lectures, avec un état qui peut être périmé. Le client considère donc qu'une chaîne sans nouveau bloc depuis 15 secondes est indisponible, et la porte de certification refuse alors toute prédiction.

Un bloc QBFT est définitif dès sa création : il n'y a pas de réorganisation à attendre, un seul reçu réussi vaut confirmation.

## Utiliser un autre réseau

`FEDTRACE_RPC` (points d'accès séparés par des virgules), `FEDTRACE_CONTRACT` et `FEDTRACE_EVM_KEY` remplacent les valeurs de `runtime/besu/deployment.json`. `python -m scripts.deploy --rpc URL…` déploie un nouveau contrat ; les preuves de l'ancien n'y figurent pas. Ce réseau doit produire un bloc au moins toutes les 15 secondes et son horloge doit être synchronisée avec celle du client, sinon il sera jugé indisponible.

## Limites

- Les quatre validateurs tournent sur une seule machine, sous un seul administrateur, avec leurs clés sur le même disque. Le consensus est réel, l'indépendance des organisations ne l'est pas.
- Seules des pannes par arrêt ont été testées, pas un validateur malveillant.
- La passerelle reste un point de confiance : elle vérifie que le JSON signé correspond aux champs envoyés au contrat, et elle inscrit les auteurs autorisés.
- Les validateurs sont fixés dans le genesis. Aucune procédure d'ajout, de retrait ou de révocation n'est fournie.
- Le RPC n'a ni TLS ni authentification : il ne doit pas être exposé hors de la machine.
- Une transaction part à la fois. Un round prend donc environ une seconde d'ancrage par preuve.

Pour de vrais établissements, il faudrait répartir les nœuds et les clés, définir la gouvernance des validateurs, protéger le RPC et organiser les sauvegardes.
