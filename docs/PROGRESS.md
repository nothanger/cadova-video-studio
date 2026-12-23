# Journal de la 0.2

Base 956e484, neuf commits après la 0.1. Audit initial du moteur, de l’API, de React, des scripts et des tests. La détection de scènes ignorait les chiffres des horodatages. Le démarrage de cette analyse annonçait Whisper. Corrections couvertes par un test de changement de plan. Autres lacunes constatées : annulation sans rétablissement, origine HTTP non contrôlée, absence de sauvegarde portable et de distribution, texte en lecture seule, appels bloquants, copies intégrales du projet pendant le suivi.

## Montage et rendu

Découpe au curseur et par scène, retrait, renommage, rendu MP4 CPU 720p25 H.264/AAC à partir des plages, prévisualisation et téléchargement. Sept tests Linux passés dont vérification des couleurs après coupe, sources muettes et audio seul. Chromium a téléchargé OTIO et MP4. Verify.ps1 reste à valider sur Windows.
