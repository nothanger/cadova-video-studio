# Architecture 0.2

## Exécution

Cadova.cmd prépare le venv au premier démarrage puis appelle launch.py. Le serveur Uvicorn local ouvre le navigateur après écoute sur 127.0.0.1:8765. Start.ps1 fournit les options de diagnostic. FastAPI sert le build Vite et l’API sur la même origine. React garde la sélection et les préférences dans le navigateur. Preferences.tsx centralise les paramètres. Motion.tsx est chargé à la demande.

## Stockage

app.py encapsule SQLite et les transactions courtes. La table projects contient id et data, un document JSON. Chaque projet contient le nom, busy, status, la liste media, les piles facultatives history et redo et les versions de rendu. Une source contient un identifiant fichier UUID avec extension, un nom original, une durée, les pistes disponibles, des plages ordonnées et des mots [début, fin, texte]. Les intervalles sont semi-ouverts et exprimés en millisecondes.

L’import copie le flux sur disque puis FFprobe extrait les métadonnées. Une erreur supprime la copie incomplète. Les actions enregistrées modifient seulement le document. projects.py conserve les 50 derniers états de coupe et d’ordre. Il crée les ZIP, réanalyse les médias restaurés et attribue de nouveaux identifiants. Le dossier CADOVA_HOME ou ~/.cadova-video contient studio.db, les copies, le rendu et sa variante animée. Une sauvegarde de dossier complet exige un serveur arrêté.

## Traitements

Un ThreadPoolExecutor à un worker évite la concurrence d’inférence. Chaque projet occupé refuse les modifications. /api/status ne renvoie que les états. Un Event par tâche déclenche l’annulation coopérative. Au redémarrage, les tâches encore marquées busy deviennent interrompues. Il faut relancer la tâche. Aucune reprise d’inférence au milieu d’un fichier.

- engine.py appelle FFmpeg par liste d’arguments. Détection adaptative sur les crêtes de fenêtres de 100 ms pendant au plus 60 secondes. Vingtième percentile en dB augmenté de 7 dB et limité entre −55 et −30 dB. Les marges de respiration élargissent les plages puis fusionnent les recouvrements. Les scènes viennent de select et showinfo.
- models.py limite le catalogue à six modèles. Le téléchargement explicite utilise Hugging Face dans un sous-processus. speech.py lance une tentative isolée par moteur. Faster-Whisper utilise les poids disponibles localement et Silero VAD. Les morts natives du sous-processus CUDA permettent un nouvel essai CPU en mode auto. La progression suit les segments émis.
- assistant_api.py appelle exclusivement le serveur local LM Studio, sans redirection ni proxy. Le schéma Pydantic impose un résumé et une liste bornée de propositions. La confirmation utilise le même chemin que les coupes manuelles. Voir API.md.
- timeline.py sélectionne les mots par leur milieu, tronque les bornes, cumule les décalages et regroupe les lignes. Les mêmes plages alimentent SRT, WebVTT et effets. La correction textuelle conserve le temps du mot.
- OTIO utilise une unité de 1/1000 s, deux pistes synchronisées et des gaps pour les flux absents. Les références absolues pointent vers les copies locales.
- Le MP4 normalise chaque extrait dans un MKV temporaire H.264 et PCM. La quantification cumulée à 25 i/s évite la dérive des arrondis. Le multiplexage final copie la vidéo et encode l’AAC une seule fois. La chaîne audio facultative utilise highpass, afftdn, acompressor et loudnorm. Une modification de montage invalide les liens existants.
- Le lecteur Remotion et effects.py utilisent les mêmes événements temporels. Le rendu FFmpeg/libass écrit une deuxième vidéo avec mots, titre et fondus au noir. L’apparence exacte peut différer du lecteur. Un rendu terminé remplace sa version précédente par renommage.

## Distribution et frontières

Cadova.iss installe l’interface compilée et les sources Python pour l’utilisateur. Le workflow Windows lance les tests, produit l’artefact, vérifie son installation, les dépendances et la désinstallation. Seule la tâche dédiée aux poussées de la branche 0.2 peut joindre le fichier à une release déjà en brouillon. Aucun modèle, secret ou jeu de données utilisateur embarqué.

L’application suppose un poste de confiance et des médias locaux fiables. Les contrôles Host, Origin, Sec-Fetch-Site, les en-têtes de réponse et X-Cadova limitent les appels Web étrangers. Les endpoints agent ajoutent un jeton. L’API du studio n’est pas une frontière de sécurité entre programmes locaux. Ne pas l’exposer sur le réseau.

Cadova Voice Studio reste externe. Les fichiers audio standard sont importables. Aucun accès, protocole, format propriétaire ou identifiant n’est présumé.
