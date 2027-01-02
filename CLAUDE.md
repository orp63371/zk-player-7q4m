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
- `nouveautes.py` + `apple.json` : nouveautés **sans Claude**. Pour chaque artiste d'`apple.json` (nom -> identifiant Apple Music),
  lit ses dernières sorties (API publique iTunes, vraie date), retrouve la piste officielle YouTube via Piped
  (titre, artiste et durée doivent correspondre) et l'ajoute à `catalog.json`. Champ `v` = dernier jour vérifié,
  `top` = ids des meilleurs titres (affichés en tête de la page artiste). Un artiste sans titres reçoit ses 12 meilleurs.
- `.github/workflows/nouveautes.yml` : lance `nouveautes.py` chaque vendredi matin, commit `catalog.json`, et se relance
  s'il reste des artistes (30 min par passage). Si les services sont en panne, le passage échoue et GitHub prévient par e-mail.
- `update.py` : met à jour `catalog.json` depuis les flux RSS publics de ces chaînes, ou à défaut leur page « Vidéos »
  (lue en français pour les artistes fr/ma, en anglais pour les us, pour garder les titres d'origine). Sans dépendance.

## Tâches courantes (peu coûteuses)
- Mettre le catalogue à jour : `python3 update.py`, puis commit et push de `catalog.json`. C'est tout (quelques minutes, peu de tokens).
- Ajouter un artiste (sans Claude) : une ligne dans `catalog.json` (`{"n":..., "c":..., "t":[]}`) et son identifiant dans
  `apple.json` (cherché sur `https://itunes.apple.com/search?term=NOM&entity=musicArtist&country=FR`), puis push : l'Action fait le reste.
- Ajouter les clips d'un artiste (avec `update.py`) : l'ajouter dans `catalog.json` (`{"n":..., "c":..., "t":[]}`) et ses chaînes dans `channels.json`,
  puis `python3 update.py`. Trouver l'id de chaîne : page `https://www.youtube.com/@pseudo`, chercher `"externalId":"UC..."`.
- Ne garder que de la musique : le filtre `BAD`/`GOOD` de `update.py` retire teasers, vlogs, interviews, pubs et Shorts.

## Automatisation
- GitHub Action « Nouveautés Zik » : chaque vendredi, sans Claude (voir plus haut). C'est la mise à jour principale.
- En complément, une tâche Claude programmée lance `update.py` chaque lundi à 7 h 43 (Paris) pour les clips des chaînes YouTube.

## Ouverture sur iPhone
- Depuis le 01/01/2027, l'icône de l'écran d'accueil ouvre Zik dans Safari (`display: browser`, pas de `apple-mobile-web-app-capable`) :
  le boss veut le même comportement de lecture que dans Safari, que l'appli en plein écran ne donne pas. Ne pas remettre `standalone`.

## Limites connues
- Les morceaux sortis seulement en audio (sans vidéo sur la chaîne de l'artiste) ne sont pas dans les flux RSS ;
  YouTube Music ne répond pas aux requêtes sans navigateur. Les ajouter à la main si besoin.
- Les pubs viennent du lecteur YouTube : ne pas les contourner. Solution : YouTube Premium + « Lire dans l'appli YouTube ».
- GitHub Actions ne peut pas lancer `update.py` : YouTube renvoie 503 aux serveurs de GitHub (testé le 23/12/2026).
  `nouveautes.py` y marche, car il passe par iTunes et Piped (testé le 30/12/2026). Piped renvoie parfois des erreurs 500 : le script réessaie au passage suivant.
- Réseau d'une session cloud Claude : `www.youtube.com` doit être autorisé ; trop de requêtes rapides donnent des erreurs 503.

## cadre/ (appli à part, sans lien avec Zik)
- `cadre/` : tableau de bord noir et or (jour, agenda, habitudes, objectifs, sport, argent, journal), page statique hors connexion (`sw.js`), sans Claude ni serveur. Données dans le téléphone seulement (`cadre.*`).
- Dépôt public : aucun planning, lieu ni donnée perso dans le code. Le planning se colle dans l'appli, à partir d'un texte privé.
- Après une modification, augmenter `cadre-2` dans `sw.js`.
