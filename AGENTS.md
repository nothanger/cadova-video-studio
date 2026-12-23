# Contribuer à Cadova Video Studio

- Préserver le fonctionnement local sur CPU et les originaux. Conserver les intervalles en millisecondes, fin exclue.
- Garder les traitements dans engine.py et les transactions dans app.py. Lancer Uvicorn avec un seul worker.
- Exécuter npm ci, npm run build et python -m pytest -q. Pour une modification d'interface, lancer aussi python smoke.py avec Playwright et Chromium.
- Générer les médias en dossier temporaire. Simuler les modèles lourds. Aucun secret, modèle, rush, cache ou environnement dans Git.
- Documenter séparément résultats Cloud et validations VIRG. Ne pas supposer de contrat Cadova Voice Studio.
