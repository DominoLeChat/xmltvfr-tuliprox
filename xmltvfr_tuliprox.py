#!/usr/bin/env python3
"""xmltvfr-tuliprox : sert le guide xmltvfr.fr à Tuliprox sans qu'il se mélange au guide du fournisseur.

Le guide xmltvfr.fr et celui d'un fournisseur IPTV utilisent souvent les mêmes identifiants de chaînes
(« TF1.fr » / « tf1.fr »). Tuliprox fusionne alors les deux sources et garde les programmes des deux,
décalés d'une ou deux minutes : le guide affiche des doublons. Ce service télécharge xmltvfr.fr, ne garde
que les chaînes demandées, ajoute un préfixe à leurs identifiants (« xfr.TF1.fr ») et sert le résultat en
HTTP. Les chaînes de la grille pointent vers les identifiants préfixés : chacune ne reçoit plus qu'un guide.

Bibliothèque standard Python uniquement. Réglages par variables d'environnement :
  XMLTVFR_SOURCES   URLs séparées par des virgules, la première l'emporte pour une même chaîne
                    (défaut : guide complet puis guide France, ce dernier ajoute RMC Sport Access)
  XMLTVFR_PREFIX    préfixe des identifiants (défaut « xfr. »)
  XMLTVFR_CHANNELS  identifiants à garder, séparés par des virgules ; « all » pour tout garder
                    (défaut : le fichier channels.txt, une chaîne par ligne)
  XMLTVFR_INTERVAL  heures entre deux mises à jour (défaut 12)
  XMLTVFR_PORT      port HTTP (défaut 8080)
  XMLTVFR_DATA      dossier du fichier produit (défaut /data)
"""
import gzip
import http.server
import io
import os
import re
import sys
import tempfile
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SOURCES = 'https://xmltvfr.fr/xmltv/xmltv.xml.gz,https://xmltvfr.fr/xmltv/xmltv_fr.xml.gz'
CHANNEL = re.compile(r'<channel\b[^>]*?\bid="([^"]+)"')
PROGRAMME = re.compile(r'(<programme\b[^>]*?\bchannel=")([^"]+)(")')
OUTPUT_NAME = 'xmltvfr.xml.gz'


def log(*parts):
    print(time.strftime('%Y-%m-%d %H:%M:%S'), *parts, flush=True)


def load_channels(value, channels_file):
    """Ensemble des identifiants à garder, ou None pour tout garder."""
    if value and value.strip().lower() == 'all':
        return None
    if value and value.strip():
        return {v.strip() for v in value.split(',') if v.strip()}
    with open(channels_file, encoding='utf-8') as fh:
        return {line.strip() for line in fh if line.strip() and not line.startswith('#')}


def lines_of(url):
    """Lignes du guide (gzip ou XML brut), lues en flux sans tout charger en mémoire."""
    req = urllib.request.Request(url, headers={'User-Agent': 'xmltvfr-tuliprox/1.0'})
    with urllib.request.urlopen(req, timeout=300) as resp:
        raw = io.BufferedReader(resp)
        stream = gzip.GzipFile(fileobj=raw) if raw.peek(2)[:2] == b'\x1f\x8b' else raw
        yield from io.TextIOWrapper(stream, encoding='utf-8')


def rewrite(sources, keep, prefix, out, fetch=None):
    """Écrit le guide filtré et préfixé dans `out` (texte). Renvoie (chaînes, programmes, ids trouvés)."""
    seen = set()
    channels = programmes = 0
    out.write('<?xml version="1.0" encoding="UTF-8"?>\n<tv source-info-name="xmltvfr.fr">\n')
    for url in sources:
        here = set()
        block, block_id, kind = [], None, None
        for line in (fetch or lines_of)(url):
            if block_id is None:
                c = CHANNEL.search(line)
                p = PROGRAMME.search(line)
                if c and (not p or c.start() < p.start()):
                    block_id, kind, block = c.group(1), 'channel', [line]
                elif p:
                    block_id, kind, block = p.group(2), 'programme', [line]
                else:
                    continue
            else:
                block.append(line)
            # fin du bloc : balise fermante, ou balise ouvrante auto-fermée sur une seule ligne
            if ('</%s>' % kind) not in block[-1] and not (len(block) == 1 and block[0].rstrip().endswith('/>')):
                continue
            wanted = keep is None or block_id in keep
            # une source suivante ne complète que les chaînes absentes des sources précédentes
            if wanted and (block_id in here or block_id not in seen):
                here.add(block_id)
                text = ''.join(block)
                if kind == 'channel':
                    text = CHANNEL.sub(lambda m: m.group(0).replace('"%s"' % block_id, '"%s%s"' % (prefix, block_id)), text, count=1)
                    channels += 1
                else:
                    text = PROGRAMME.sub(lambda m: m.group(1) + prefix + m.group(2) + m.group(3), text, count=1)
                    programmes += 1
                out.write(text if text.endswith('\n') else text + '\n')
            block, block_id, kind = [], None, None
        seen |= here
    out.write('</tv>\n')
    return channels, programmes, seen


def build(sources, keep, prefix, data_dir):
    os.makedirs(data_dir, exist_ok=True)
    target = os.path.join(data_dir, OUTPUT_NAME)
    tmp = tempfile.NamedTemporaryFile(dir=data_dir, suffix='.tmp', delete=False)
    try:
        with gzip.open(tmp, 'wt', encoding='utf-8') as out:
            channels, programmes, seen = rewrite(sources, keep, prefix, out)
        if channels == 0:
            raise RuntimeError('aucune chaîne trouvée : guide vide ou liste de chaînes incorrecte')
        os.chmod(tmp.name, 0o644)
        os.replace(tmp.name, target)
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)
    missing = sorted(keep - seen) if keep is not None else []
    log(f'{channels} chaînes, {programmes} programmes ->', target,
        f'(absentes de xmltvfr : {", ".join(missing)})' if missing else '')


class Handler(http.server.BaseHTTPRequestHandler):
    data_dir = '/data'

    def do_GET(self):
        path = os.path.join(self.data_dir, OUTPUT_NAME)
        if self.path in ('/health', '/healthz'):
            ready = os.path.exists(path)
            self.send_response(200 if ready else 503)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'ok\n' if ready else b'not ready\n')
            return
        if self.path.split('?')[0] not in ('/', '/' + OUTPUT_NAME, '/xmltv.xml.gz'):
            self.send_error(404)
            return
        if not os.path.exists(path):
            self.send_error(503, 'Guide pas encore prêt')
            return
        stat = os.stat(path)
        self.send_response(200)
        self.send_header('Content-Type', 'application/gzip')
        self.send_header('Content-Length', str(stat.st_size))
        self.send_header('Last-Modified', self.date_time_string(stat.st_mtime))
        self.end_headers()
        with open(path, 'rb') as fh:
            while chunk := fh.read(1 << 16):
                self.wfile.write(chunk)

    def log_message(self, fmt, *args):
        log('HTTP', self.address_string(), fmt % args)


def main():
    sources = [s.strip() for s in os.environ.get('XMLTVFR_SOURCES', DEFAULT_SOURCES).split(',') if s.strip()]
    prefix = os.environ.get('XMLTVFR_PREFIX', 'xfr.')
    keep = load_channels(os.environ.get('XMLTVFR_CHANNELS', ''), os.path.join(HERE, 'channels.txt'))
    interval = float(os.environ.get('XMLTVFR_INTERVAL', '12')) * 3600
    port = int(os.environ.get('XMLTVFR_PORT', '8080'))
    Handler.data_dir = os.environ.get('XMLTVFR_DATA', '/data')

    def refresh_loop():
        while True:
            try:
                build(sources, keep, prefix, Handler.data_dir)
            except Exception as err:  # on garde le guide précédent si xmltvfr.fr est indisponible
                log('échec de la mise à jour, guide précédent conservé :', err)
            time.sleep(interval)

    threading.Thread(target=refresh_loop, daemon=True).start()
    log(f'xmltvfr-tuliprox : {len(keep) if keep is not None else "toutes les"} chaînes, préfixe « {prefix} », '
        f'mise à jour toutes les {interval / 3600:g} h, port {port}')
    http.server.ThreadingHTTPServer(('', port), Handler).serve_forever()


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'once':
        build([s.strip() for s in os.environ.get('XMLTVFR_SOURCES', DEFAULT_SOURCES).split(',') if s.strip()],
              load_channels(os.environ.get('XMLTVFR_CHANNELS', ''), os.path.join(HERE, 'channels.txt')),
              os.environ.get('XMLTVFR_PREFIX', 'xfr.'), os.environ.get('XMLTVFR_DATA', '/data'))
    else:
        main()
