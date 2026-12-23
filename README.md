# Cadova Video Studio · 0.1

Studio local de pré-montage. Les sources restent sur la machine. Une fois les dépendances et le modèle installés, aucune clé ni aucun service payant ne sont nécessaires.

## Windows 11 / VIRG

Installer Python 3.12 x64 avec le lanceur py, Node.js 24 LTS avec npm, FFmpeg et FFprobe dans le PATH. Avec winget, les identifiants sont `Python.Python.3.12`, `OpenJS.NodeJS.LTS` et `Gyan.FFmpeg`. Rouvrir PowerShell à la racine du dépôt.

```powershell
.\Install.ps1 -WithWhisper
.\Start.ps1 -Device cpu
```

Ouvrir http://127.0.0.1:8765 après le démarrage. Ctrl+C arrête le serveur. Sans -WithWhisper, l'installation saute le téléchargement du modèle multilingue tiny. La transcription nécessite ce modèle en cache ou un dossier CTranslate2 complet fourni avec `-Model 'D:\Modeles\whisper'`. Le lancement active le mode hors ligne. Relancer Install après mise à jour des sources.

Pour la RTX 4070 SUPER 12 Go, vérifier le pilote et les bibliothèques CUDA/cuBLAS et cuDNN requises par la version installée de [CTranslate2](https://opennmt.net/CTranslate2/installation.html). Relancer avec `.\Start.ps1` pour la sélection automatique ou avec `-Device cuda` pour diagnostiquer le GPU sans repli. En cas de plantage natif, revenir à cpu.

## Premier montage

1. Créer un projet puis importer des fichiers locaux fiables. Les copies et studio.db occupent le dossier `%USERPROFILE%\.cadova-video` (modifiable via CADOVA_HOME). Prévoir de la place pour les copies et fichiers temporaires. Sauvegarder ce dossier serveur arrêté.
2. Sélectionner une source, détecter les silences puis appliquer « Garder ». Ajuster les bornes en secondes avec OK. Zéro extrait exclut la source. « Restaurer la durée » rétablit le fichier entier. Avancer et Reculer déplacent toute la source.
3. Transcrire chaque source sonore. Lire les extraits donne un aperçu approximatif de la sélection courante, soumis aux codecs et à la précision du navigateur. Le texte affiché concerne toute la source.
4. Télécharger OTIO et, après transcription, SRT. Importer la timeline dans une version de Kdenlive prenant en charge OTIO, puis le SRT à l'origine. Vérifier les pistes et la cadence avant le rendu dans Kdenlive. Les références absolues dépendent des copies locales. Un montage sans mot retenu produit un SRT vide.

## Développement et preuves

Sous Linux, depuis la racine avec Python 3.12, Node 24 et FFmpeg installés,

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
npm ci
npm run build
python -m pytest -q
python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

Sous Windows lancer les tests avec `.\.venv\Scripts\python.exe -m pytest -q`. Le parcours navigateur facultatif utilise Playwright Python et Chromium (installer avec `pip install playwright` puis `python -m playwright install chromium`), puis `python smoke.py` après compilation.

**Vérifié dans le Cloud Linux** — compilation stricte, cinq tests CPU et parcours Chromium de la création au téléchargement OTIO. MP4 synthétique de trois secondes avec pause, WAV, import invalide, intégrité des sources, bornes, ordre, piste vide compensée, relecture OTIO, SRT avec mots simulés, Silero réel sur silence, erreur de modèle, choix CPU et panne CUDA simulée. Aucun poids Whisper téléchargé.

**À valider sur VIRG** — PowerShell, transcription réelle en français hors ligne, précision des coupes et des sous-titres, GPU et VRAM, codecs Windows, longs rushes, import et synchronisation Kdenlive. Voir ROADMAP.md.
