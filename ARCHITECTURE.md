# Architecture locale

Un seul processus Uvicorn sur la boucle locale sert le build React/TypeScript et FastAPI. Les écritures demandent X-Cadova égal à 1. Pas d'authentification utilisateur. Garder le service privé et importer exclusivement des fichiers de confiance.

- main.tsx gère sélection, lecteur source, édition et suivi par interrogation toutes les 900 ms pendant un traitement.
- app.py stocke chaque projet comme document JSON dans SQLite. Les transactions courtes sérialisent les mutations. Les copies ont des noms UUID. L'import synchrone sonde le fichier avec FFprobe et supprime la copie en cas d'échec. Les imports multiples sont successifs.
- Une file en mémoire avec un seul worker limite la consommation de VRAM. Un projet occupé refuse les modifications. Le dernier état persiste, les tâches interrompues sont signalées au redémarrage. Pas de reprise automatique ni d'historique détaillé.
- engine.py isole FFmpeg, Faster-Whisper et OpenTimelineIO. FFmpeg détecte les silences de 400 ms à −35 dB sur le premier flux audio. Le filtre Silero VAD intégré à Faster-Whisper sert à la transcription. La sélection automatique essaie CUDA FP16 si détecté, puis CPU INT8 en cas d'erreur d'exécution ou de chargement compatible avec le repli. FFmpeg reste sur CPU.
- Chaque source conserve ses propositions, ses intervalles actifs ordonnés [début, fin[ en millisecondes et ses mots horodatés. L'export concatène les plages sur V1 et A1, avec des gaps si nécessaire. OTIO utilise 1 000 unités/seconde. Le SRT conserve les mots dont le milieu tombe dans la plage, tronque les bornes et applique le décalage cumulé.

## Extensions

Une future voix peut déjà entrer comme fichier audio ordinaire. Isoler tout futur adaptateur Cadova Voice Studio de la persistance et du lecteur. Attendre la documentation officielle et des exemples autorisés pour décider du mode d'échange. Aucun contrat ni accès supposé. Pour Remotion, prévoir un module de rendu séparé dont le résultat sera importable comme média. Aucun moteur d'animation livré ici.
