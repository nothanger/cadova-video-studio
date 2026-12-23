# Cadova Video Studio 0.2

Studio local de pré-montage et d’export pour Windows 11 x64. Travail sur copies, sauvegarde automatique, transcription hors ligne et rendu FFmpeg. Aucun compte d’IA payant requis.

## Installer sur VIRG

1. Sur [GitHub Releases](https://github.com/nothanger/cadova-video-studio/releases), ouvrir le brouillon 0.2 avec le compte du dépôt. Télécharger **Cadova-Video-Studio-0.2.exe** et **SHA256SUMS.txt**. Le brouillon est réservé aux personnes autorisées. Le binaire est non signé. Comparer la sortie de `Get-FileHash .\Cadova-Video-Studio-0.2.exe -Algorithm SHA256` avec le fichier fourni.
2. Exécuter l’installateur. Ouvrir le raccourci **Cadova Video Studio**. Le lanceur vérifie FFmpeg, FFprobe et Python 3.12 x64. S’il propose WinGet, choisir O pour installer le composant manquant puis rouvrir le raccourci. Si nécessaire, installer manuellement `Python.Python.3.12` avec le lanceur py et `Gyan.FFmpeg` avec WinGet. Les commandes ffmpeg et ffprobe doivent être dans le PATH.
3. Garder la console ouverte. La première exécution crée un environnement Python local et télécharge les dépendances. Une connexion Internet est nécessaire à cette étape. L’interface compilée est incluse, Node.js est inutile pour l’EXE. Le navigateur ouvre http://127.0.0.1:8765. Ctrl+C dans la console arrête le serveur.
4. Créer un projet, ouvrir **Paramètres**, choisir tiny puis **Télécharger**. Le téléchargement est volontaire, environ 75 Mo pour Tiny. Tester avant de passer à base, small, medium, large-v3 ou turbo. Les réglages du navigateur persistent localement. Le montage, les exports sans transcription et les analyses FFmpeg fonctionnent sans modèle.

Le ZIP portable du brouillon s’extrait dans un dossier utilisateur accessible en écriture. Lancer Cadova.cmd depuis ce dossier. Il utilise les mêmes prérequis que l’EXE. Le ZIP du code source nécessite la compilation décrite plus bas.

## Réaliser une vidéo

1. Importer des fichiers locaux fiables. Les copies et la base studio.db résident dans `%USERPROFILE%\.cadova-video` ou CADOVA_HOME. Prévoir de la place pour les copies, les fichiers temporaires et deux rendus. Les codecs du navigateur peuvent limiter l’aperçu source.
2. Détecter les silences. Le réglage automatique évalue les 60 premières secondes. « Garder » remplace les plages de la source, avec une marge de respiration réglable. Zéro plage exclut la source. Rétablir la durée pour la réinclure.
3. Détecter les scènes puis utiliser leurs marqueurs ou la découpe automatique. Cliquer sur un extrait dans V1 ou A1 pour rejoindre son début. Couper au curseur, ajuster les bornes en secondes, retirer un extrait ou déplacer une source. Annuler et rétablir concernent les plages et l’ordre, jusqu’à 50 changements.
4. Dans Voix, comparer jusqu’à 12 secondes avant/après depuis le curseur. Appliquer le traitement au MP4 si souhaité. Les sources et le son référencé par OTIO restent intacts.
5. Transcrire chaque source sonore. Cliquer sur un mot pour corriger son texte à temps constant. Une nouvelle transcription remplace les corrections. Sauvegarder avant de la relancer. LM Studio facultatif peut proposer des extraits à vérifier. Voir [API et agents](docs/API.md).
6. Créer le MP4 puis ouvrir **Voir le montage** pour la lecture continue avec sous-titres WebVTT. Télécharger la version standard ou ouvrir **Habillage** pour produire un second MP4 avec titre, fondus et mots incrustés. Le rendu est en 1280 × 720, 25 i/s, H.264 et AAC stéréo. Conserver au moins 40 ms par extrait. Une piste absente donne du noir ou du silence.
7. Pour poursuivre dans Kdenlive, télécharger OTIO et SRT, importer la timeline puis le SRT à l’origine du projet. Les références OTIO sont des chemins absolus. Vérifier la cadence, le son et les coupes dans la version de Kdenlive installée. Les effets MP4 ne sont pas dans l’OTIO.

## Sauvegarde et dépannage

- Sauvegarder exporte un ZIP avec rushes et document. Restaurer crée une nouvelle copie avec montage, corrections et choix de traitement audio. Les anciennes analyses, l’historique et les rendus ne sont pas réimportés. Protéger ces archives privées. Pour conserver tout l’état, copier le dossier de données serveur arrêté.
- Après interruption, les projets redeviennent disponibles. Relancer la tâche interrompue. La désinstallation laisse les données utilisateur et les modèles en cache. Fermer Cadova avant toute mise à jour ou suppression.
- Le serveur est réservé à la boucle locale. Ne pas l’exposer à Internet ni l’utiliser sur une machine partagée avec des processus non fiables.
- En mode auto, la transcription tente CUDA FP16 si un GPU est visible, puis CPU INT8 en cas d’échec. La RTX 4070 SUPER 12 Go nécessite un pilote et des bibliothèques CUDA/cuBLAS et cuDNN compatibles avec [CTranslate2](https://opennmt.net/CTranslate2/installation.html). Aucun CUDA requis pour utiliser le CPU. FFmpeg encode avec le CPU.
- Depuis le dossier installé, `.\Start.ps1 -Device cpu` force le CPU. Utiliser cuda pour diagnostiquer le GPU. L’option `-Model 'D:\Modeles\whisper'` accepte un dossier CTranslate2 complet en choisissant le modèle par défaut. Après le premier démarrage, `.\Verify.ps1 -SpeechFile 'D:\Tests\phrase.wav' -Device auto -Model tiny` vérifie la chaîne sur un court fichier parlé. Vérifier aussi la qualité du texte dans l’interface.

## Depuis les sources

Python 3.12, FFmpeg avec libx264 et libass, Node.js 24 LTS et npm sont nécessaires.

```powershell
.\Install.ps1 -WithWhisper -Model tiny
.\Start.ps1 -Model tiny
```

Sous Linux, à la racine du dépôt,

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
npm ci
npm run build
python -m pytest -q
pip install playwright
python -m playwright install chromium
python smoke.py
python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

Test facultatif avec Tiny déjà en cache et filtre FFmpeg flite disponible, `python -m qa.real_whisper`. Les tests ordinaires ne téléchargent aucun modèle IA.

[Avancement vérifié](docs/PROGRESS.md) · [Architecture](docs/ARCHITECTURE.md) · [Décisions](docs/DECISIONS.md) · [Feuille de route](ROADMAP.md) · [Historique](CHANGELOG.md)

Remotion 4 est utilisé pour l’aperçu animé. Sa [licence](docs/REMOTION-LICENSE.md) prévoit notamment la gratuité pour les particuliers et les sociétés de trois employés au plus. Vérifier son éligibilité avant usage professionnel. Kdenlive et LM Studio sont des logiciels externes facultatifs.
