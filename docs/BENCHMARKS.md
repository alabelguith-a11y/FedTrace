# Protocole de mesure

Commandes :

```bash
.venv/bin/python -m scripts.benchmark --repeats 3 --dimensions 6 600                         # Besu, benchmarks/evm/
FEDTRACE_LEDGER=local .venv/bin/python -m scripts.benchmark --repeats 3 --dimensions 6 600   # simulateur, benchmarks/
```

`--model logistic` ou `--model xgboost` mesure une autre famille que le réseau de neurones.

Pour chaque dimension et graine 42, 43, 44 : trois processus cliniques, deux époques, mêmes partitions synthétiques 60/20/20, même réseau de neurones et même agrégateur robuste. L'entraînement est exécuté **une fois**, chronométré, puis ses mêmes mises à jour sont rejouées dans les trois configurations. Les durées de round additionnent cette durée d'entraînement partagée et les opérations effectivement mesurées pour chaque configuration. Il s'agit d'un plan apparié, pas de trois mesures indépendantes de temps mur total. Ne pas interpréter leurs écarts-types comme trois réplications indépendantes par mode.

1. Fédération seule : agrégation et évaluation, aucune écriture de preuve.
2. Modèle seul : un checkpoint global indépendant ancré sans généalogie de contributions. Pour cette ablation, le checkpoint emploie le schéma racine du registre (round 0, parent nul), sans la porte d'inférence. Cela mesure le coût d'une preuve globale, pas un parcours fédéré auditable complet.
3. Contributions et certification : trois contributions confirmées avant agrégation, puis le modèle round 1 avec parent et références. Les essais de certification et de falsification sont mesurés séparément, après le temps du round.

Le modèle initial, l'enrôlement d'identités et les décisions des essais sont exclus des compteurs par round. Le coût d'ancrage inclut signatures serveur, mises en file, validation et confirmations ; les signatures cliniques appartiennent à la durée d'entraînement commune. Le mode sans registre a un faible coût de chronomètre dans le champ anchoring_seconds ; il ne s'agit pas d'une transaction.

Le nombre de cliniques et les schémas restent constants entre tailles ; seuls dimensions et résultats numériques changent. L'empreinte garde 64 caractères, mais les tailles des métadonnées varient (dimensions, nombres, métriques, timestamps). Il ne faut pas assimiler empreinte de taille fixe et coût transactionnel total constant. Le coût du calcul de l'empreinte et du stockage hors chaîne augmente avec les poids.

Les octets écrits correspondent à la sérialisation JSON des enveloppes signées effectivement ajoutées. La croissance physique est la différence de taille des fichiers SQLite après checkpoint WAL : une écriture peut consommer une page déjà allouée et afficher zéro octet de croissance. L'initialisation de la base n'est pas incluse. Cette croissance ne concerne que le simulateur ; sur Besu, le gaz la remplace.

Le temps de reconstruction inclut la relecture des preuves jusqu'au modèle demandé. Les parcours de benchmark portent sur un round ; le scénario A en parcourt plusieurs. Pour chaque paire taille/graine, cinq essais de falsification d'explication, cinq inférences sous registre sain et un refus pour panne sont réalisés en mode complet. Les taux ne sont pas une preuve statistique de sécurité générale : ils concernent uniquement ces mutations et ces cas synthétiques.

Les essais du 23 décembre 2026 ont été exécutés sur le poste Linux de développement, l'un après l'autre et sans autre vérification concurrente. Les quatre validateurs partageaient la machine avec l'entraînement : les mesures sont descriptives et non une étude de capacité. Voir le rapport pour les valeurs réelles ; les fichiers CSV/JSON sont la source des graphiques PNG/SVG. Aucun résultat « négligeable » n'est supposé avant lecture des mesures.

## Mesures sur Besu

Chaque preuve est une transaction signée par la passerelle, attendue jusqu'au bloc qui la contient, puis relue. Le champ `gas_used` additionne le gaz des ancrages du round. L'enrôlement des identités cliniques (`setWriter`) est effectué avant le chronomètre, comme l'enrôlement local. L'essai de panne dirige le client vers un port fermé ; l'arrêt réel de validateurs est couvert par le scénario F, hors de ces mesures.

Le réseau produit un bloc par seconde et les preuves partent l'une après l'autre. **La durée d'ancrage mesure donc surtout l'attente des blocs** : environ une seconde par preuve, quelle que soit la taille du modèle. Rapportée à un entraînement de deux secondes, elle paraît énorme ; elle resterait la même devant un entraînement d'une heure. Envoyer toutes les contributions d'un round dans le même bloc réduirait cette attente à deux blocs par round ; ce n'est pas réalisé.

## Comparaison des familles de modèles

Les qualités de classification du rapport ne viennent pas des mesures de durée ci-dessus, mais de ce calcul séparé : dix graines, trois cliniques non IID, trois rounds, six époques (ou arbres), filtre robuste, cas de test réservés par le serveur. Il ne touche ni au registre ni au dossier de travail. Coller dans `python -`, ou enregistrer hors du dépôt et lancer avec `PYTHONPATH=.` :

```python
import sys
import numpy as np
from fedtrace import models
from fedtrace.federation import aggregate, evaluate, split

for model in sys.argv[1:] or models.FAMILIES:
    scores = []
    for seed in range(10):
        c = dict(model=model, lr=models.LEARNING_RATE[model], clinics=3, dimensions=6, epochs=6,
                 seed=seed, non_iid=True, strategy='robust', threshold=3.)
        weights, training = models.initial(c), [(x[:int(len(y)*.6)], y[:int(len(y)*.6)]) for x, y in split(c)['clinics']]
        for r in (1, 2, 3):
            updates = [models.train(weights, x, y, c, seed + i*1000 + r) for i, (x, y) in enumerate(training)]
            weights, _, _ = aggregate(weights, updates, [len(y) for _, y in training], c)
        scores.append([evaluate(weights, c)['test'][k] for k in ('auc', 'sensitivity', 'specificity', 'accuracy')])
    print(model, 'moyenne', np.mean(scores, 0).round(3), 'écart-type', np.std(scores, 0, ddof=1).round(3), sum(v.nbytes for v in weights.values()), 'octets')
```
