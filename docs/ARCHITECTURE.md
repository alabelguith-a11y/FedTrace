# Architecture et séquences

```mermaid
flowchart LR
    C1[Clinique 1 processus Python] -->|Mise à jour NPZ et enveloppe signée| S[Orchestrateur Python]
    C2[Clinique 2 processus Python] -->|Mise à jour NPZ et enveloppe signée| S
    C3[Clinique 3 processus Python] -->|Mise à jour NPZ et enveloppe signée| S
    S --> O[Outbox SQLite durable]
    O --> L{Interface registre}
    L -->|par défaut| E[Passerelle RPC]
    L -.->|tests| H[Simulateur SQLite]
    E --> K[Contrat Solidity répliqué]
    subgraph Consortium Besu QBFT
        K --- V1[Validateur 1]
        K --- V2[Validateur 2]
        K --- V3[Validateur 3]
        K --- V4[Validateur 4]
    end
    S --> A[Stockage hors chaîne privé]
    L --> G[Porte de certification]
    A --> G
    G --> I[Inférence sur copie privée des poids]
    I --> D[Décision et explication exacte]
    D --> O
    U[Console React française] --> API[FastAPI local]
    API --> S
    API --> L
```

Frontières de confiance : les travailleurs voient leurs partitions synthétiques et leur clé ; le serveur reçoit les mises à jour et les volumes déclarés. La passerelle est le seul compte autorisé à écrire sur la chaîne. Chaque validateur vérifie chaque bloc et garde sa propre copie, mais les quatre tournent sur la même machine. Sur un seul hôte, l'administrateur peut lire les fichiers de toutes les cliniques. Les signatures attribuent les contributions aux clés locales enregistrées, sans prouver un établissement réel. Le client HTTP n'impose jamais une identité par simple nom : le jeton du dépositaire autorise les actions de la clinique 1 ; les autres contributions sont signées dans leurs propres processus. Les lectures d'audit sont locales et publiques ; le déploiement réseau requiert authentification des lecteurs et TLS.

```mermaid
sequenceDiagram
    participant C as Processus cliniques
    participant S as Serveur
    participant O as Outbox durable
    participant L as Registre
    participant U as Utilisateur synthétique
    S->>O: Enveloppe du modèle initial
    O->>L: Ancrage et confirmation
    S->>C: Poids du parent et configuration
    C->>C: Entraînement local déterministe
    C->>S: Mises à jour et métadonnées signées
    S->>O: Contributions et dépendance au parent
    O->>L: Soumission idempotente, un bloc par preuve
    alt Registre indisponible
        O-->>S: En attente avec délai borné
        Note over S,O: Agrégation suspendue, reprise après redémarrage
    else Toutes les contributions confirmées
        L-->>S: Reçus confirmés
        S->>S: Vérifier les mises à jour puis agréger
        S->>O: Modèle, métriques et exclusions
        O->>L: Ancrage du modèle
        L-->>S: Confirmation
        S->>S: Publication de la référence déployée
    end
    U->>S: Cas synthétique
    S->>S: Charger une copie et recalculer SHA 256
    S->>L: Vérifier le modèle exact
    L-->>S: Certification confirmée
    S->>S: Inférer et sérialiser l'explication exacte
    S->>O: Décision liée au modèle et à l'explication
    O->>L: Ancrage de décision
    S-->>U: Résultat et état confirmé ou en attente
    U->>L: Parcourir décision, parents et contributions
```

L'outbox conserve pending, submitted, confirmed et failed. Une erreur permanente de validation produit failed et demande une correction explicite ; une panne temporaire conserve pending. Une recherche par ID avant renvoi récupère une soumission dont la réponse s'est perdue. Les décisions générées et les enveloppes de modèle sont sauvegardées avant mise en file : la reprise conserve leurs octets, timestamps et signatures. La boucle serveur ne travaille qu'avec un verrou local ; lancer un seul worker Uvicorn par répertoire de stockage. Aucun coordinateur multi-serveur n'est implémenté.

Côté blockchain, le client essaie les validateurs dans l'ordre et garde le premier dont la chaîne avance. Si aucun n'a produit de bloc depuis 15 secondes, le registre est déclaré indisponible : l'outbox conserve les preuves et la porte de certification refuse les prédictions. Un enregistrement confirmé est définitif : il n'est lu qu'une fois, puis la liste est seulement complétée.
