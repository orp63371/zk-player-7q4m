# Zik — lecteur de musique perso (PWA pour iPhone)

Site statique servi par GitHub Pages : https://orp63371.github.io/zk-player-7q4m/

## Fichiers
- `index.html` : toute l'appli (HTML, CSS et JS dans un seul fichier, pas de build).
  Sons à la demande via le lecteur YouTube intégré (youtube-nocookie), titres libres Audius,
  radios en direct (radio-browser), MP3 importés stockés sur le téléphone.
  Personnalisation stockée sur le téléphone (localStorage) : `follow` (artistes suivis, bouton « Suivre »)
  et `ytArt` (nombre d'écoutes par artiste). « Nouveautés de tes artistes » et « Playlist Sport » en découlent ;
  sans historique, on montre les artistes fr/ma.
- `catalog.json` : `{"updated":"AAAA-MM-JJ","artists":[{"n":nom,"c":"fr|ma|us","t":[[idVidéo, titre, âgeEnJours], ...]}]}`.
  L'âge est compté au jour de `updated` ; l'appli ajoute les jours écoulés depuis. Titres triés du plus récent au plus ancien.
- `channels.json` : artiste -> chaînes YouTube (chaîne officielle en premier, puis labels/VEVO).
- `update.py` : met à jour `catalog.json` depuis les flux RSS publics de ces chaînes, ou à défaut leur page « Vidéos »
  (lue en français pour les artistes fr/ma, en anglais pour les us, pour garder les titres d'origine). Sans dépendance.

## Tâches courantes (peu coûteuses)
- Mettre le catalogue à jour : `python3 update.py`, puis commit et push de `catalog.json`. C'est tout (quelques minutes, peu de tokens).
- Ajouter un artiste : l'ajouter dans `catalog.json` (`{"n":..., "c":..., "t":[]}`) et ses chaînes dans `channels.json`,
  puis `python3 update.py`. Trouver l'id de chaîne : page `https://www.youtube.com/@pseudo`, chercher `"externalId":"UC..."`.
- Ne garder que de la musique : le filtre `BAD`/`GOOD` de `update.py` retire teasers, vlogs, interviews, pubs et Shorts.

## Automatisation
- Une tâche Claude programmée lance `update.py` chaque lundi à 7 h 43 (Paris) et publie s'il y a du nouveau.

## Limites connues
- Les morceaux sortis seulement en audio (sans vidéo sur la chaîne de l'artiste) ne sont pas dans les flux RSS ;
  YouTube Music ne répond pas aux requêtes sans navigateur. Les ajouter à la main si besoin.
- Les pubs viennent du lecteur YouTube : ne pas les contourner. Solution : YouTube Premium + « Lire dans l'appli YouTube ».
- GitHub Actions ne peut pas faire la mise à jour : YouTube renvoie 503 aux serveurs de GitHub (testé le 23/12/2026).
- Réseau d'une session cloud Claude : `www.youtube.com` doit être autorisé ; trop de requêtes rapides donnent des erreurs 503.
