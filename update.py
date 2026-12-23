#!/usr/bin/env python3
"""Met à jour catalog.json avec les dernières vidéos musicales de chaque artiste.

Lit channels.json (artiste -> chaînes YouTube, la chaîne officielle en premier),
récupère le flux RSS public de chaque chaîne (15 dernières vidéos), ajoute les
nouveaux morceaux, recalcule l'âge en jours et retire ce qui n'est pas de la
musique (teasers, vlogs, interviews, pubs, Shorts).

Aucune dépendance : python3 update.py
"""
import datetime, html, json, re, sys, time, unicodedata, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

ROOT = __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'
CAT, CHANS = ROOT + '/catalog.json', ROOT + '/channels.json'
MAX_AGE = 365  # on n'ajoute pas de vidéo plus vieille qu'un an
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}

BAD = re.compile(r'live stream|diffusion en direct|la radio de|fashion show|\bvlog\b|trailer|teaser|'
                 r'bande[- ]annonce|making of|behind the scenes|\bbts\b|interview|entretien|'
                 r'r[ée]action album|sneakers|#reebok|on the set|unboxing|performed live|'
                 r'world of assassination|trunk sale|ultras|documentaire|documentary|annonce|'
                 r'day in the life|conf[ée]rence de presse|stade de france -|stade de france \d|'
                 r'world tour|exclu 20|extrait exclu|#shorts', re.I)
GOOD = re.compile(r'clip|official (music )?video|official audio|audio officiel|visuali[sz]er|'
                  r'freestyle|lyric|\[official au', re.I)


def norm(s):
    return unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()


def keys(name):
    if name.startswith('Ye '):
        return ['kanye', 'ye -', 'ye,', 'ye x']
    return [norm(name.split(' (')[0])]


def music(title):
    return not BAD.search(title) or bool(GOOD.search(title))


def feed(cid):
    url = 'https://www.youtube.com/feeds/videos.xml?channel_id=' + cid
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
            out = []
            for e in root.findall('a:entry', NS):
                link = e.find('a:link', NS).get('href')
                out.append((e.find('yt:videoId', NS).text, html.unescape(e.find('a:title', NS).text or ''),
                            e.find('a:published', NS).text[:10], '/shorts/' in link))
            return out
        except Exception as err:  # réseau ou chaîne indisponible : on réessaie puis on passe
            last = err
            time.sleep(5 * (i + 1))
    print('  flux indisponible', cid, last, file=sys.stderr)
    return None


def main():
    cat = json.load(open(CAT, encoding='utf-8'))
    chans = json.load(open(CHANS, encoding='utf-8'))
    today = datetime.datetime.now(datetime.timezone.utc).date()
    delta = (today - datetime.date.fromisoformat(cat['updated'])).days
    ids = sorted({c for v in chans.values() for c in v if c})
    with ThreadPoolExecutor(3) as ex:
        feeds = dict(zip(ids, ex.map(feed, ids)))
    if sum(f is None for f in feeds.values()) > len(ids) // 2:
        sys.exit('Trop de flux YouTube indisponibles, catalogue laissé tel quel.')

    added = 0
    for a in cat['artists']:
        age = lambda t: t[2] if len(t) > 2 and t[2] is not None else None
        tracks = [[t[0], t[1], t[2] + delta] if age(t) is not None else t for t in a['t']]
        idx = {t[0]: i for i, t in enumerate(tracks)}
        chs = chans.get(a['n'], [])
        for n, cid in enumerate(chs):
            for vid, title, pub, short in feeds.get(cid) or []:
                if short:
                    continue
                days = (today - datetime.date.fromisoformat(pub)).days
                if vid in idx:
                    tracks[idx[vid]] = [vid, tracks[idx[vid]][1], days]
                    continue
                if days > MAX_AGE or not music(title):
                    continue
                if n > 0 and not any(k in norm(title) for k in keys(a['n'])):
                    continue  # chaîne de label : seulement les titres de l'artiste
                tracks.append([vid, title, days])
                idx[vid] = len(tracks) - 1
                added += 1
                print(f'+ {a["n"]}: {title}')
        tracks = [t for t in tracks if music(t[1])]
        dated = sorted([t for t in tracks if age(t) is not None], key=age)
        a['t'] = dated + [t for t in tracks if age(t) is None]
    cat['updated'] = today.isoformat()
    with open(CAT, 'w', encoding='utf-8') as f:
        json.dump(cat, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{added} titre(s) ajouté(s), catalogue du {today}')


if __name__ == '__main__':
    main()
