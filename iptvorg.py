"""Liste iptv-org filtrée pour Tuliprox : les sources officielles gratuites des chaînes du guide.

iptv-org (https://github.com/iptv-org/iptv) recense des milliers de flux. Pour les chaînes françaises, la plupart
sont des rediffusions de serveurs inconnus qui disparaissent vite. On ne garde que :
  - les chaînes du guide (channels.txt), reconnues par leur identifiant iptv-org (« Arte.fr@SD ») ou par la table
    de correspondance iptvorg.txt quand les deux projets ne les nomment pas pareil (TFX = NT1.fr) ;
  - les flux servis par la chaîne elle-même ou une plateforme gratuite officielle (liste HOTES_OFFICIELS) ;
  - dans la langue de la chaîne, diffusés en continu, sans en-têtes particuliers (que Tuliprox ne transmettrait pas).

Chaque flux reçoit l'identifiant préfixé du guide (« xfr.Arte.fr ») : il partage le guide de la chaîne, et un nom
unique (« Arte (iptv-org) ») qui permet de l'ajouter au groupe de secours de la chaîne dans Tuliprox. Le fichier
iptvorg-failover.yml donne ces lignes prêtes à coller.
"""
import os
import re
import urllib.parse
import urllib.request

DEFAULT_SOURCES = ','.join(
    f'https://raw.githubusercontent.com/iptv-org/iptv/master/streams/{nom}.m3u'
    for nom in ('fr', 'fr_pluto', 'fr_rakuten', 'fr_samsung', 'mc'))

# Serveurs des chaînes elles-mêmes et des plateformes gratuites officielles (Samsung TV Plus, Pluto TV, Rakuten TV…).
HOTES_OFFICIELS = (
    'live.france24.com', 'artesimulcast.akamaized.net', 'nextradiotv.com', 'cdn-euronews.akamaized.net',
    '6cloud.fr', 'tv5monde.com', 'francetv.fr', 'dailymotion.com', 'dmcdn.net', 'infomaniak.com',
    'amagi.tv', 'wurl.com', 'wurl.tv', 'jmp2.uk', 'pluto.tv', 'samsung.wurl.tv',
)
# Flux de chaînes officielles relevés par le projet ParaTV (CNews, LCP, Equidia…).
PREFIXES_OFFICIELS = ('https://raw.githubusercontent.com/Paradise-91/ParaTV/',)
LANGUE_ETRANGERE = re.compile(
    r'\b(English|Arabic|Espa[ñn]ol|Spanish|German|Italian|Portuguese|Russian|Greek|Hungarian|Bulgaria|Czechia|'
    r'Germany|Hungary|Italy|Portugal|Romania|Serbia|Spain|Turkiye|UK)\b', re.I)
PAR_CHAINE = 2
NOM_FICHIER = 'iptvorg.m3u'
NOM_SECOURS = 'iptvorg-failover.yml'


def officiel(url, hotes=HOTES_OFFICIELS):
    if url.startswith(PREFIXES_OFFICIELS):
        return True
    parts = urllib.parse.urlsplit(url)
    hote = (parts.hostname or '').lower()
    if any(hote == h or hote.endswith('.' + h) for h in hotes):
        return True
    # chaînes gratuites diffusées par AWS MediaTailor (Samsung TV Plus, Rakuten TV…)
    return hote.endswith('.cloudfront.net') and parts.path.startswith('/v1/master/')


def lire_correspondances(chemin):
    """{identifiant iptv-org en minuscules : identifiant xmltvfr}."""
    table = {}
    if not os.path.exists(chemin):
        return table
    with open(chemin, encoding='utf-8') as fh:
        for ligne in fh:
            ligne = ligne.split('#', 1)[0].strip()
            if ligne:
                iptv, _, xmltv = ligne.partition('=')
                if xmltv.strip():
                    table[iptv.strip().lower()] = xmltv.strip()
    return table


def entrees(texte):
    """[(tvg-id sans @variante, nom affiché, url, options)] d'une liste M3U."""
    res, extinf, options = [], None, []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if ligne.startswith('#EXTINF'):
            extinf, options = ligne, []
        elif ligne.startswith('#') and extinf:
            if ligne.startswith(('#EXTVLCOPT', '#KODIPROP', '#EXTHTTP')):
                options.append(ligne)
        elif ligne and extinf:
            tid = re.search(r'tvg-id="([^"]*)"', extinf)
            nom = extinf.rsplit(',', 1)[1].strip() if ',' in extinf else ''
            res.append(((tid.group(1) if tid else '').split('@')[0], nom, ligne, options))
            extinf, options = None, []
    return res


def hauteur(nom):
    m = re.search(r'\((\d{3,4})[pi]\)', nom)
    return int(m.group(1)) if m else 0


def choisir(listes, ids, correspondances, hotes=HOTES_OFFICIELS):
    """{identifiant xmltvfr : [urls, meilleure résolution d'abord]} pour les chaînes de `ids`."""
    par_min = {i.lower(): i for i in ids}
    trouve = {}
    for texte in listes:
        for tid, nom, url, options in entrees(texte):
            cible = correspondances.get(tid.lower()) or par_min.get(tid.lower())
            if not cible or cible not in ids or options or not officiel(url, hotes):
                continue
            if '[Not 24/7]' in nom or LANGUE_ETRANGERE.search(nom):
                continue
            trouve.setdefault(cible, [])
            if url not in (u for _h, u in trouve[cible]):
                trouve[cible].append((hauteur(nom), url))
    return {c: [u for _h, u in sorted(v, key=lambda x: -x[0])[:PAR_CHAINE]] for c, v in sorted(trouve.items())}


def nom_source(nom_chaine, rang):
    return f'{nom_chaine} (iptv-org{"" if rang == 1 else " " + str(rang)})'


def ecrire(choix, noms, prefixe, dossier, entree='iptvorg'):
    """Écrit la liste M3U et les lignes des groupes de secours. Renvoie le nombre de flux."""
    m3u = ['#EXTM3U']
    secours = [f'# Sources gratuites iptv-org : ajoutez chaque ligne aux membres du groupe de la chaîne',
               f'# (failover.yml de Tuliprox, entrée « {entree} »). La 1re ligne de chaque bloc est le guide de la chaîne.']
    total = 0
    for chaine, urls in choix.items():
        nom = noms.get(chaine) or chaine.rsplit('.', 1)[0]
        secours.append(f'# {nom} : guide {prefixe}{chaine}')
        for rang, url in enumerate(urls, 1):
            n = nom_source(nom, rang)
            m3u.append(f'#EXTINF:-1 tvg-id="{prefixe}{chaine}" tvg-name="{n}" group-title="iptv-org",{n}')
            m3u.append(url)
            secours.append(f'- {{ input: {entree}, name: "{n}" }}')
            total += 1
    for nom_fichier, lignes in ((NOM_FICHIER, m3u), (NOM_SECOURS, secours)):
        chemin = os.path.join(dossier, nom_fichier)
        with open(chemin + '.tmp', 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(lignes) + '\n')
        os.replace(chemin + '.tmp', chemin)
    return total


def telecharger(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'xmltvfr-tuliprox/1.0'})
    with urllib.request.urlopen(req, timeout=120) as rep:
        return rep.read().decode('utf-8', 'replace')
