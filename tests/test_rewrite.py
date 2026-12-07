import gzip
import io
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import xmltvfr_tuliprox as x  # noqa: E402

FULL = '''<?xml version="1.0" encoding="UTF-8"?>
<tv source-info-name="XML TV Fr">
  <channel id="TF1.fr">
    <display-name>TF1</display-name>
    <icon src="https://img.example/tf1.png"/>
  </channel>
  <channel id="Other.fr">
    <display-name>Other</display-name>
  </channel>
  <programme start="20261207150000 +0100" stop="20261207160000 +0100" channel="TF1.fr">
    <title lang="fr">Un film</title>
    <icon src="https://img.example/film.jpg"/>
  </programme>
  <programme start="20261207150000 +0100" stop="20261207160000 +0100" channel="Other.fr">
    <title lang="fr">Ailleurs</title>
  </programme>
</tv>
'''
FRANCE = '''<tv>
  <channel id="TF1.fr"><display-name>TF1 (doublon)</display-name></channel>
  <channel id="Access.fr"><display-name>Access</display-name></channel>
  <programme start="20261207150000 +0100" stop="20261207153000 +0100" channel="TF1.fr"><title>Doublon</title></programme>
  <programme start="20261207150000 +0100" stop="20261207153000 +0100" channel="Access.fr"><title>Match</title></programme>
</tv>
'''


def fetch(url):
    return io.StringIO({'full': FULL, 'fr': FRANCE}[url])


class RewriteTest(unittest.TestCase):
    def run_rewrite(self, keep):
        out = io.StringIO()
        result = x.rewrite(['full', 'fr'], keep, 'xfr.', out, fetch=fetch)
        return result, ET.fromstring(out.getvalue())

    def test_filters_prefixes_and_completes_from_second_source(self):
        (channels, programmes, seen), root = self.run_rewrite({'TF1.fr', 'Access.fr'})
        self.assertEqual([c.get('id') for c in root.iter('channel')], ['xfr.TF1.fr', 'xfr.Access.fr'])
        titles = [(p.get('channel'), p.findtext('title')) for p in root.iter('programme')]
        # TF1 vient uniquement de la première source : pas de doublon décalé
        self.assertEqual(titles, [('xfr.TF1.fr', 'Un film'), ('xfr.Access.fr', 'Match')])
        self.assertEqual(root.find('programme').find('icon').get('src'), 'https://img.example/film.jpg')
        self.assertEqual((channels, programmes, seen), (2, 2, {'TF1.fr', 'Access.fr'}))

    def test_all_keeps_every_channel(self):
        (_, _, seen), root = self.run_rewrite(None)
        self.assertEqual(seen, {'TF1.fr', 'Other.fr', 'Access.fr'})
        self.assertTrue(all(c.get('id').startswith('xfr.') for c in root.iter('channel')))

    def test_build_keeps_previous_file_when_guide_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, x.OUTPUT_NAME)
            with gzip.open(target, 'wt') as fh:
                fh.write('ancien')
            original = x.lines_of
            x.lines_of = lambda url: iter(['<tv>\n', '</tv>\n'])
            try:
                with self.assertRaises(RuntimeError):
                    x.build(['vide'], {'TF1.fr'}, 'xfr.', tmp)
            finally:
                x.lines_of = original
            with gzip.open(target, 'rt') as fh:
                self.assertEqual(fh.read(), 'ancien')
            self.assertEqual(os.listdir(tmp), [x.OUTPUT_NAME])

    def test_channel_list_parsing(self):
        self.assertIsNone(x.load_channels('all', '/inexistant'))
        self.assertEqual(x.load_channels(' TF1.fr, M6.fr ', '/inexistant'), {'TF1.fr', 'M6.fr'})


if __name__ == '__main__':
    unittest.main()
