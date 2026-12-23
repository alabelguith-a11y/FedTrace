# Progression

- Spécification complète et tableaux lus ; dépôt initial vide de code.
- Architecture et choix de registre consignés avant implémentation.
- Empreintes, registre local, fédération multi-processus, outbox, certification, explications et API réalisés.
- Console française construite et vérifiée dans Chromium, formats desktop/mobile.
- Contrat compilé et testé ; démonstration réelle EVM de deux rounds et décision confirmée.
- Scénarios A–E réussis ; mesures appariées sur trois graines et deux tailles exportées.
- Revue de reprise : enveloppes de modèle et décision sauvegardées avant enqueue, tests supplémentaires ajoutés.
- Vérification finale : 24 tests backend, scénarios A–E, contrat, build et tests frontend, navigateur et contrôles HTTP réussis ; résultats dans reports/VALIDATION.md.
- Livrables, mesures et limites documentés ; livraison vers main du dépôt GitHub demandé.
- Mise en conformité avec le cahier des charges (6 décembre 2026) : cohorte unique découpée entre cliniques (§12) ; scénarios A–E et mesures exécutés aussi sur le nœud EVM, avec identifiants de transaction et gaz (§9, §10) ; 26 tests backend.
- Passage à l'échelle supérieure (23 décembre 2026) : Ganache remplacé par un consortium Besu QBFT à quatre validateurs, devenu le registre par défaut ; réseau de neurones et XGBoost ajoutés à la régression logistique, avec gradients intégrés et TreeSHAP ; métriques cliniques (AUC, sensibilité, spécificité) ; scénario F sur les pannes de validateurs. Les données restent synthétiques, un jeu réel est à venir.
