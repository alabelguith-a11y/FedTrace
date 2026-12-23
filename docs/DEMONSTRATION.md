# Présentation orale en français

Durée indicative : six minutes. Avant de commencer, lancer l'une après l'autre ces commandes (trois minutes environ) :

```bash
python -m scripts.network
python -m scripts.scenarios
python -m fedtrace.cli demo
python -m fedtrace.cli serve
```

1. « FedTrace permet de retrouver les contributions qui ont produit le modèle utilisé pour une décision. Toutes les données sont synthétiques et cette simulation n'a aucune validation clinique. Les cliniques sont trois processus sur le même poste. » Montrer le tableau de bord, le numéro de bloc qui avance en haut à droite et les reçus.
2. « Une clinique entraîne le modèle choisi, réseau de neurones ou arbres XGBoost, et signe l'empreinte de sa mise à jour. Le serveur attend la confirmation de toutes les contributions avant d'agréger. Les poids et les données restent hors chaîne. » Déplier une empreinte et un reçu ; montrer les échantillons déclarés.
3. « La certification conditionne l'inférence. » Exécuter un cas dans Simulation, afficher la part de chaque variable dans le résultat, vérifier l'explication puis ouvrir la provenance jusqu'au round initial.
4. Montrer les résultats des scénarios dans `reports/scenarios-evm.json`. « B modifie les octets d'une explication : la comparaison d'empreintes échoue. C remplace le modèle : l'inférence est refusée. D réutilise exactement les mêmes mises à jour empoisonnées : le filtre robuste rejette la clinique 3 et garde une AUC de 0,90 ; FedAvg l'intègre et tombe à 0,20. Les deux résultats sont enregistrés. »
5. « E coupe le registre après l'entraînement, conserve trois contributions en attente, ouvre un nouveau processus puis reprend sans doublon. » Montrer le résultat E.
6. « Les preuves sont écrites par quatre validateurs Besu qui votent chaque bloc. Un seul peut tomber sans rien arrêter. » Dans l'onglet Registre & reprise, montrer 4 / 4 validateurs, puis lancer `docker compose -f network/compose.yml stop validator-1` : l'affichage passe à 3 / 4 et une inférence reste confirmée. Arrêter aussi `validator-2` : après 15 secondes, l'inférence est refusée avec `ledger_unavailable`. Relancer `python -m scripts.network` ; la reprise prend environ 40 secondes. Le scénario F a déjà joué cette séquence automatiquement.
7. Afficher le graphique `benchmarks/evm/comparison.png`. « Certifier un round coûte quatre secondes, une par preuve, car la chaîne produit un bloc par seconde. Ce coût ne dépend pas du modèle : multiplier sa taille par 26 n'ajoute que 0,4 % de gaz. La taille du hash est fixe ; les coûts de métadonnées, disque et calcul ne le sont pas. La certification prouve une provenance sous nos hypothèses de confiance, pas une qualité clinique. Les clés sont administrées localement et les volumes déclarés ne sont pas vérifiés indépendamment. »
