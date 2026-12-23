# API 0.2

FastAPI expose /docs et /openapi.json sur http://127.0.0.1:8765. Toutes les mutations demandent X-Cadova égal à 1. Le service reste strictement local. Ne jamais le publier, le mettre derrière un tunnel ou considérer ce contrôle comme une authentification des processus du PC.

## Agent autorisé

Définir CADOVA_AGENT_TOKEN dans le processus de lancement avec une valeur aléatoire privée de 32 caractères ou plus. Ne jamais inclure ce secret dans une URL, un prompt ou un fichier versionné. Ajouter Authorization avec le schéma Bearer. Sans ce paramètre les routes agent refusent tout accès. Un agent tiers nécessite un pont local de confiance. Aucun accès de ChatGPT au PC n’est supposé.

- GET /agent/projects fournit identifiants, sources, plages et mots. Chaque mot contient début, fin en millisecondes et texte.
- POST /agent/{pid}/{mid}/propose prend du JSON, avec mid égal à file. Exemple de proposition pour une source de plus de deux secondes.

```json
{"summary":"Introduction","keep":[{"start":0,"end":2000,"reason":"Présentation du sujet"}]}
```

Une à trente plages, au moins 40 ms chacune, triées, sans chevauchement. Recharger la page après une proposition externe. La validation humaine remplace les plages de la source. Une proposition ne lance aucune commande et ne modifie pas les coupes actives.

## LM Studio facultatif

Charger un modèle de conversation puis activer le serveur local sur 127.0.0.1:1234. Le bouton d’analyse transmet uniquement la transcription horodatée à /v1/chat/completions, après GET /v1/models. CADOVA_LM_MODEL sélectionne un identifiant précis. Limite de 50 000 caractères, pas de redirection ni de proxy. Réponse JSON contrôlée par le même schéma. Les textes des modèles sont des données. Tester localement la compatibilité du modèle choisi.
