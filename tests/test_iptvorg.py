import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import iptvorg  # noqa: E402
import xmltvfr_tuliprox as x  # noqa: E402

FR = '''#EXTM3U x-tvg-url="https://epg.example/guide.xml.gz"
#EXTINF:-1 tvg-id="arte.fr@SD",arte (1080p)
http://5.180.164.197:8080/ARTEFR/index.m3u8
#EXTINF:-1 tvg-id="Arte.fr@SD",Arte (720p) [Geo-blocked]
https://artesimulcast.akamaized.net/hls/live/2031003/artelive_fr/index.m3u8
#EXTINF:-1 tvg-id="France24.fr@SD",France 24 English (1080p)
https://live.france24.com/hls/live/2037218/F24_EN_HI_HLS/master_5000.m3u8
#EXTINF:-1 tvg-id="France24.fr@SD",France 24 French (720p)
https://live.france24.com/hls/live/2037179/F24_FR_HI_HLS/master_2300.m3u8
#EXTINF:-1 tvg-id="France24.fr@SD",France 24 French (1080p)
https://live.france24.com/hls/live/2037179/F24_FR_HI_HLS/master_5000.m3u8
#EXTINF:-1 tvg-id="France24.fr@SD",France 24 French (360p)
https://live.france24.com/hls/live/2037179/F24_FR_HI_HLS/master_500.m3u8
#EXTINF:-1 tvg-id="TF1.fr@SD",TF1 (1080p)
https://r.eu.cdn-redge.media/livehls/oeu/mt/live/tf1/live.livx/playlist.m3u8
#EXTINF:-1 tvg-id="TFX.fr@SD",TFX (1080p)
https://d1.cloudfront.net/v1/master/abc/cc-x/TFX.m3u8
#EXTINF:-1 tvg-id="LEquipe.fr@SD",L'Equipe (1080p)
#EXTVLCOPT:http-referrer=https://www.lequipe.fr/
https://dq37unyetkpcz.cloudfront.net/v1/master/abc/lequipe.m3u8
#EXTINF:-1 tvg-id="BFMTV.fr@SD",BFM TV (576p) [Not 24/7]
https://live-cdn-stream-euw1.bfmtv.bct.nextradiotv.com/master.m3u8
#EXTINF:-1 tvg-id="Other.fr@SD",Other (1080p)
https://live.france24.com/other.m3u8
'''
IDS = {'Arte.fr', 'France24.fr', 'TF1.fr', 'NT1.fr', 'LEquipe21.fr', 'BFMTV.fr'}


class TestIptvorg(unittest.TestCase):
    def setUp(self):
        self.corr = iptvorg.lire_correspondances(os.path.join(os.path.dirname(x.__file__), 'iptvorg.txt'))
        self.choix = iptvorg.choisir([FR], IDS, self.corr)

    def test_seulement_les_sources_officielles(self):
        self.assertEqual(self.choix['Arte.fr'], ['https://artesimulcast.akamaized.net/hls/live/2031003/artelive_fr/index.m3u8'])
        self.assertNotIn('TF1.fr', self.choix)          # rediffusion d'un serveur inconnu
        self.assertNotIn('BFMTV.fr', self.choix)        # pas en continu
        self.assertNotIn('LEquipe21.fr', self.choix)    # demande des en-têtes que Tuliprox ne passerait pas
        self.assertNotIn('Other.fr', self.choix)        # pas dans le guide

    def test_langue_et_resolution(self):
        self.assertEqual(self.choix['France24.fr'], [
            'https://live.france24.com/hls/live/2037179/F24_FR_HI_HLS/master_5000.m3u8',
            'https://live.france24.com/hls/live/2037179/F24_FR_HI_HLS/master_2300.m3u8'])

    def test_correspondance(self):
        self.assertEqual(self.choix['NT1.fr'], ['https://d1.cloudfront.net/v1/master/abc/cc-x/TFX.m3u8'])

    def test_fichiers(self):
        with tempfile.TemporaryDirectory() as d:
            x.build_iptvorg(['fr'], IDS, {'France24.fr': 'France 24', 'NT1.fr': 'TFX'}, 'xfr.', d,
                            fetch=lambda url: FR)
            with open(os.path.join(d, 'iptvorg.m3u'), encoding='utf-8') as fh:
                m3u = fh.read()
            with open(os.path.join(d, 'iptvorg-failover.yml'), encoding='utf-8') as fh:
                secours = fh.read()
        self.assertIn('#EXTINF:-1 tvg-id="xfr.France24.fr" tvg-name="France 24 (iptv-org)" group-title="iptv-org",'
                      'France 24 (iptv-org)\nhttps://live.france24.com/hls/live/2037179/F24_FR_HI_HLS/master_5000.m3u8', m3u)
        self.assertIn('France 24 (iptv-org 2)', m3u)
        self.assertIn('tvg-id="xfr.NT1.fr" tvg-name="TFX (iptv-org)"', m3u)
        self.assertIn('- { input: iptvorg, name: "TFX (iptv-org)" }', secours)

    def test_noms_du_guide(self):
        noms = {}
        import io
        x.rewrite(['g'], None, 'xfr.', io.StringIO(), fetch=lambda u: io.StringIO(
            '<tv>\n<channel id="NT1.fr">\n<display-name lang="fr">TFX</display-name>\n</channel>\n</tv>\n'), names=noms)
        self.assertEqual(noms, {'NT1.fr': 'TFX'})

    def test_desactivation(self):
        os.environ['IPTVORG_SOURCES'] = 'off'
        try:
            self.assertEqual(x.iptvorg_settings()[0], [])
        finally:
            del os.environ['IPTVORG_SOURCES']


if __name__ == '__main__':
    unittest.main()
