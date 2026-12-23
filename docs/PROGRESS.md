# Journal de la 0.2

Base 956e484, neuf commits après la 0.1. Audit initial du moteur, de l’API, de React, des scripts et des tests. La détection de scènes ignorait les chiffres des horodatages. Le démarrage de cette analyse annonçait Whisper. Corrections couvertes par un test de changement de plan. Autres lacunes constatées : annulation sans rétablissement, origine HTTP non contrôlée, absence de sauvegarde portable et de distribution, texte en lecture seule, appels bloquants, copies intégrales du projet pendant le suivi.

## Montage et rendu

Découpe au curseur et par scène, retrait, renommage, rendu MP4 CPU 720p25 H.264/AAC à partir des plages, prévisualisation et téléchargement. Sept tests Linux passés dont vérification des couleurs après coupe, sources muettes et audio seul. Chromium a téléchargé OTIO et MP4. Verify.ps1 reste à valider sur Windows.

## Distribution

Inno Setup par utilisateur avec raccourcis et interface compilée, lanceur contrôlant FFmpeg et Python, installation pip au premier démarrage, workflow Windows avec tests et artefact. Le dossier de données reste hors du répertoire désinstallé. Vérification Linux de l’import du lanceur. EXE et installation sur PC à confirmer.

## Persistance

Rétablissement, annulation et ordre des sources conservés. Une sauvegarde ZIP contient le document et les médias. La restauration crée une copie avec de nouveaux identifiants, les plages, l’option audio et les mots. Elle écarte les caches et l’historique de l’ancien projet. Contrôle d’origine, d’hôte et du redémarrage après interruption. Huit tests Linux passés.

## Audio

Seuil adaptatif calculé sur les crêtes des 60 premières secondes, marge réglable pour protéger les respirations, aperçu WAV avant/après et filtres FFmpeg facultatifs sur le MP4 par source. Neuf tests passés. La normalisation en une passe vise −16 LUFS par extrait, sans garantie de mesure sur tout le programme. OTIO référence le son original.

## Whisper

Six modèles autorisés, état du cache, téléchargement volontaire, suivi par segment, annulation coopérative et correction des mots en conservant les horodatages. Dix tests et Chromium passés. La première transcription réelle avec PyAV 19.1 échouait sur metadata_errors. PyAV 16.1 fixé, test de décodage ajouté. Tiny téléchargé hors Git (75 Mo) a reconnu les 14 mots anglais de la voix synthétique FFmpeg flite sur CPU. Les cinq autres modèles, le français et CUDA restent à vérifier.

## Assistance

Onze tests et Chromium passés. Contrat HTTP de LM Studio testé par transport simulé, refus des plages invalides et validation humaine. Aucun modèle de conversation réel connecté. Routes pour agent désactivées par défaut. Voir API.md.

## Habillage

Licence Remotion 4.0.551 vérifiée dans LICENSE.md du paquet et sur le dépôt officiel. Gratuité pour particuliers, organismes sans but lucratif et sociétés de trois employés au plus, sous conditions. Lecteur chargé à la demande. Les événements de montage alimentent le lecteur React et un export ASS via FFmpeg. Les rendus ne sont pas identiques au pixel près. Douze tests Linux et parcours navigateur jusqu’au second MP4 passés.

## Installation

Le premier build Windows e12b628 a produit un EXE. Le téléchargement direct des artefacts Actions depuis le Cloud a renvoyé HTTP 403. Le workflow vérifie maintenant aussi l’installation et la désinstallation silencieuses, puis joint le binaire et son SHA-256 uniquement à la release brouillon existante.

## Résilience

Whisper tourne dans un processus jetable par tentative. Libération de la mémoire GPU à sa fermeture et repli CPU en mode auto si la tentative CUDA plante. La transcription Tiny réelle isolée a retrouvé les 14 mots. Annulation vérifiée dans les processus de transcription et de traitement FFmpeg. Treize tests Linux passés. La détection du niveau ambiant et la requête HTTP LM Studio peuvent attendre leur délai maximal avant arrêt.

## Interface

Préférences centralisées, persistées dans le navigateur, catalogue et installation de modèle avant import. Chromium a appliqué une marge de 180 ms puis lancé les deux rendus. Le test différencie la fenêtre active des boîtes de dialogue fermées.

## Lanceur

Le raccourci propose WinGet si FFmpeg ou Python manque, avec accord local avant installation. Le mode --verify installe les dépendances comme au premier lancement puis lance les tests sans démarrer le navigateur. La CI le teste depuis le répertoire installé.

## Mesure et sous-titres

Sur Linux, une mesure de engine.export sur 1 000 plages de 2 600 ms espacées de 400 ms et 30 000 mots de 80 ms tous les 100 ms est passée de 2,836 à 0,117 s. Pic du processus mesuré avec getrusage, 37 580 puis 37 452 Kio. Les tailles OTIO et SRT sont restées identiques. Mesure ponctuelle, sans média, inférence ou encodage vidéo. Les exports et les effets avancent désormais dans les mots par ordre temporel. Suivi d’état compact et historique omis de la réponse UI. WebVTT activé sur le montage. Quatorze tests et Chromium passés.

## Vérification hors ligne facultative

Avec Tiny en cache et FFmpeg incluant flite, python -m qa.real_whisper a généré une phrase anglaise, importé le WAV via l’API, transcrit 14 mots sur CPU dans le processus isolé, corrigé le premier mot, appliqué deux coupes, vérifié le VTT et le SRT puis produit le MP4 et décodé intégralement sa variante animée.

## Point de reprise 0.2

La révision e05b9ce a passé le workflow Windows [51229836389](https://github.com/nothanger/cadova-video-studio/actions/runs/51229836389), y compris le premier démarrage en mode vérification dans le dossier installé, la préparation du venv, Verify.ps1 et la désinstallation. L’EXE intermédiaire f676e73 a été téléchargé depuis la release brouillon et son SHA-256 confirmé. La suite ajoute WebVTT, l’optimisation de parcours et la vérification Tiny facultative.

La PR #1 cible main sans fusion. Les contrôles du dernier commit sont accessibles dans son onglet Checks. La release v0.2.0 doit rester en brouillon. Reprendre par les essais VIRG de ROADMAP.md. Le serveur GitHub Actions Windows ne remplace ni le PC physique, ni Kdenlive, ni CUDA. Les autres moteurs Whisper, le débit réel de la 4070 SUPER et LM Studio ne sont pas validés. Pas de connecteur Voice Studio.

Les builds Windows préparent également une archive portable contenant dist, les modules et le lanceur. Comparer les deux fichiers avec SHA256SUMS.txt dans la release brouillon. L’archive portable ne contient aucun modèle ni environnement Python.
