# Consignes permanentes

- Continuer sur cadova-studio-v0.2. Comparer les branches distantes, lire docs/PROGRESS.md et vérifier la PR avant modification. Ne pas modifier main ou cadova-studio-v0.1, publier la release ni fusionner sans autorisation.
- Préserver les projets existants et les originaux. Les intervalles sont en millisecondes, fin exclue. Les nouveaux champs JSON restent facultatifs. Tester les projets plus anciens, le redémarrage, la restauration dans une copie et les corrections après coupe.
- Réserver FastAPI à la boucle locale, avec un seul processus. Aucun shell ni URL arbitraire relégué au modèle. Ne jamais appliquer automatiquement une proposition IA. Ne pas supposer de contrat Cadova Voice Studio.
- Au dépôt les sources et tests uniquement. Aucun secret, média, modèle, environnement, binaire ou cache suivi. Ne pas journaliser de transcription privée. Les seuls tests utilisant des poids réels sont facultatifs, locaux et hors ligne.
- Voir README pour les prérequis. À chaque fonctionnalité, écrire et exécuter des tests ciblés, puis python -m pytest -q. Pour l’interface lancer npm ci, npm run build et python smoke.py. Vérifier les exports en les relisant. Pour l’installateur attendre le contrôle Windows sur la révision finale.
- Séparer commits par fonction. Mettre à jour docs/PROGRESS.md, CHANGELOG.md et les décisions. Indiquer clairement la distinction entre tests Linux, serveur Windows CI et validation physique sur VIRG. Ne pas confondre un test HTTP simulé avec un modèle réel.
