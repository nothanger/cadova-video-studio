# Décisions 0.2

| Sujet | Choix et conséquence |
| --- | --- |
| Local | Un serveur, une origine et SQLite. Déploiement simple. Un seul worker Uvicorn pour éviter les courses entre files. |
| Données | Copies immuables et document JSON rétrocompatible. Les plages remplacent le découpage physique. L’espace disque et la taille des documents sont à surveiller. |
| Audio | Le détecteur d’énergie reste indépendant de Silero. Les marges protègent les pauses courtes. Les traitements de voix sont facultatifs et appliqués au rendu. |
| GPU | Une inférence à la fois, CUDA FP16 ou CPU INT8. Pas de lot imposé ni de présomption de mémoire libre sur VIRG. Les processus isolés libèrent les ressources mais rechargent le modèle. |
| Versions | PyAV fixé à 16.1.0 après échec réel de Faster-Whisper 1.2.1 avec 19.1.0. Rejouer qa.real_whisper avant toute montée de version. |
| Suggestions | Aucune commande proposée par un LLM. Intervalles structurés, validés et soumis à une confirmation. LM Studio reste facultatif. |
| Export | Profil 720p25 pour une première sortie portable. Le noir et le silence comblent les pistes absentes. Le fichier OTIO reste indépendant de l’encodage. |
| Animations | Remotion Player 4.0.551 en aperçu, FFmpeg/libass à l’export pour éviter de distribuer Chromium et Node. Respecter REMOTION-LICENSE.md et réévaluer avant tout changement de version ou d’usage. |
| Installation | EXE non signé, par utilisateur, dépendances téléchargées à la première utilisation. La désinstallation laisse les projets et modèles. Le brouillon reste non publié. |
