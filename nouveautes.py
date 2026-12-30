#!/usr/bin/env python3
"""Ajoute à catalog.json les nouveautés des artistes, sans Claude (lancé par GitHub Actions).

1. API publique d'Apple Music (iTunes) : derniers titres de chaque artiste, avec la vraie date de sortie.
2. Piped (service public et gratuit) : retrouve la piste officielle YouTube de chaque titre.
   Une piste n'est gardée que si le titre, l'artiste et la durée correspondent.

apple.json associe chaque artiste à son identifiant Apple Music.
Un artiste sans titres reçoit d'abord ses morceaux les plus écoutés.
Le passage est limité dans le temps : les artistes vérifiés il y a le plus longtemps (champ « v »)
passent en premier, les autres au passage suivant.

Usage : python3 nouveautes.py [--top "Artiste 1,Artiste 2"]
Aucune dépendance.
"""
import datetime, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

ROOT = __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'
CAT, APPLE = ROOT + '/catalog.json', ROOT + '/apple.json'
RECENT = 60      # jours : au-delà, ce n'est plus une nouveauté
RATTRAPAGE = 120  # jours, pour un artiste tout juste ajouté ou demandé avec --top
MAX_NEW = 25     # titres ajoutés au plus par artiste et par passage
N_TOP = 12       # morceaux les plus écoutés pour un artiste tout juste ajouté (le double avec --top)
PIPED = ['https://api.piped.private.coffee']
MINUTES = 30     # durée maximale d'un passage
SKIP = re.compile(r'\(mixed\)|\bmixed\b|instrumental|sped up|slowed|speed up|karaok|a ?cappella|commentary|\bskit\b', re.I)


def norm(s):
    s = unicodedata.normalize('NFD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r'[\W_]+', ' ', s).strip()


def base(title):
    """Titre sans (feat. …), [Outro], etc."""
    return norm(re.sub(r'[\(\[].*', '', title)) or norm(title)


def parts(title):
    """Formes comparables d'un titre du catalogue : « Artiste - Titre (feat. X) » -> {artiste, titre}."""
    t = re.sub(r'[\(\[].*', '', title) or title
    t = re.sub(r'\b(feat|ft)\b.*', '', t, flags=re.I)
    return {norm(p) for p in re.split(r'\s+[-–—|]\s+', t)} | {norm(t)}


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            return json.loads(urllib.request.urlopen(req, timeout=15).read())
        except Exception as err:
            last = err
            print('  … %s : %s' % (urllib.parse.urlsplit(url).netloc, err), flush=True)
            if i < tries - 1:
                time.sleep(5 * (i + 1))
    raise last


def songs(aid, country, recent):
    url = 'https://itunes.apple.com/lookup?id=%s&entity=song&limit=50&country=%s' % (aid, country)
    r = get(url + ('&sort=recent' if recent else ''))['results']
    out, seen = [], set()
    for x in r:
        if x.get('wrapperType') != 'track' or SKIP.search(x['trackName']) or 'DJ Mix' in x.get('collectionName', ''):
            continue
        k = base(x['trackName'])
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def names(artist):
    return [n for n in (norm(p) for p in re.split(r'\s*(?:,|&| x | feat\. )\s*', artist)) if n]


down = 0


def youtube(track, cache={}):
    """Identifiant YouTube de la piste officielle, ou None."""
    global down
    key = track['trackId']
    if key in cache:
        return cache[key]
    who, title, secs = names(track['artistName']), base(track['trackName']), track.get('trackTimeMillis', 0) / 1000
    found, repond = None, False
    for flt in ('music_songs', 'videos'):
        q = urllib.parse.quote(track['artistName'] + ' ' + re.sub(r'[\(\[].*', '', track['trackName']))
        items = None
        for host in PIPED:
            try:
                items = get('%s/search?q=%s&filter=%s' % (host, q, flt), 1).get('items') or []
                break
            except Exception:
                pass
        time.sleep(0.8)
        if items is None:
            continue
        repond = True
        for it in items:
            t, up = it.get('title') or '', ' %s ' % norm(it.get('uploaderName'))
            same = base(t) == title or (flt == 'videos' and norm(t).endswith(' ' + title))
            if (same and abs((it.get('duration') or 0) - secs) <= 5 and 'watch?v=' in it.get('url', '')
                    and any(' %s ' % n in up for n in who)):
                found = it['url'].split('v=')[1][:11]
                break
        if found:
            break
    down = 0 if repond else down + 1  # pannes d'affilée
    cache[key] = found
    return found


def main():
    cat, apple = json.load(open(CAT, encoding='utf-8')), json.load(open(APPLE, encoding='utf-8'))
    force = [n.strip() for n in sys.argv[2].split(',')] if len(sys.argv) > 2 and sys.argv[1] == '--top' else []
    today = datetime.datetime.now(datetime.timezone.utc).date()
    delta = (today - datetime.date.fromisoformat(cat['updated'])).days
    age = lambda t: t[2] if len(t) > 2 else None
    added = fails = missed = 0
    fin = time.time() + MINUTES * 60

    def save():
        with open(CAT, 'w', encoding='utf-8') as f:
            json.dump(cat, f, ensure_ascii=False, separators=(',', ':'))

    # Âges ramenés au jour d'aujourd'hui pour tout le monde, même ceux qui ne seront pas vérifiés
    for a in cat['artists']:
        a['t'] = [[t[0], t[1], t[2] + delta] if age(t) is not None else t for t in a['t']]
    cat['updated'] = today.isoformat()
    vus = 0
    # d'abord les artistes demandés, puis les moins récemment vérifiés
    for a in sorted(cat['artists'], key=lambda a: (a['n'] not in force, a.get('v', ''), not a['t'])):
        if time.time() > fin or down >= 6 or fails > 12:
            break
        vus += 1
        debut = time.time()
        tracks = list(a['t'])
        ids, titles = {t[0] for t in tracks}, [(parts(t[1]), t[0]) for t in tracks]
        known = lambda k: next((v for t, v in titles if k in t), None)
        aid, country, n = apple.get(a['n']), 'US' if a['c'] == 'us' else 'FR', 0

        def add(x):
            nonlocal n, added, missed
            days = (today - datetime.date.fromisoformat(x['releaseDate'][:10])).days
            vid = youtube(x)
            if not vid:
                missed += 1
                print('  introuvable :', x['artistName'], '-', x['trackName'])
                return None
            if vid not in ids:
                title = '%s - %s' % (x['artistName'], x['trackName'])
                tracks.append([vid, title, max(0, days)])
                ids.add(vid)
                titles.append((parts(title), vid))
                n, added = n + 1, added + 1
                print('+ %s : %s (%s)' % (a['n'], title, x['releaseDate'][:10]))
            return vid

        ok = bool(aid)
        if aid:
            full = a['n'] in force or not a['t']
            try:
                new = [x for x in songs(aid, country, True)
                       if 0 <= (today - datetime.date.fromisoformat(x['releaseDate'][:10])).days <= (RATTRAPAGE if full else RECENT)]
                time.sleep(3)
                top = songs(aid, country, False)[:N_TOP * (2 if a['n'] in force else 1)] if full else []
                if top:
                    time.sleep(3)
            except Exception as err:
                fails, ok = fails + 1, False
                new, top = [], []
                print('  Apple Music indisponible :', a['n'], err)
            for x in new:
                if down < 6 and n < MAX_NEW and not known(base(x['trackName'])):
                    add(x)
            best = [known(base(x['trackName'])) or (add(x) if down < 6 else None) for x in top]
            best = list(dict.fromkeys(v for v in best if v))
            if best:
                a['top'] = best
        a['t'] = sorted([t for t in tracks if age(t) is not None], key=age) + [t for t in tracks if age(t) is None]
        if ok and down < 6:
            a['v'] = today.isoformat()
        save()
        print('= %s : %d ajouté(s), %d s' % (a['n'], n, time.time() - debut), flush=True)
    print('%d artiste(s) vérifié(s) sur %d, %d titre(s) ajouté(s), %d introuvable(s), catalogue du %s'
          % (vus, len(cat['artists']), added, missed, today))
    reste = sum(a.get('v') != today.isoformat() for a in cat['artists'] if apple.get(a['n']))
    if os.environ.get('GITHUB_OUTPUT'):  # le workflow relance un passage s'il reste des artistes
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write('reste=%d\n' % (reste if down < 6 and fails <= 12 else 0))
    if (down >= 6 or fails > 12) and not added:
        sys.exit('Services indisponibles : rien ajouté aujourd\'hui.')  # GitHub prévient par e-mail


if __name__ == '__main__':
    main()
