"""Render the Title Strip skins and check their geometry and scene budgets."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'commission'))
from score import Score  # noqa: E402
from strip_parts import common, palettes, skins  # noqa: E402

LAST_TRAIN = ROOT / 'examples' / 'last-train.json'


def project(count, duration=24):
    return {'duration': duration,
            'chapters': [{'start': duration*i/count, 'title': f'Part {i+1}'}
                         for i in range(count)]}


def wrap(key, skin, place='top'):
    # Score.check_controls requires at least two options, even for a rider
    # that is disabled. No rider layers are added by this wrapper.
    return {
        'version': 2, 'name': f'Title Strip {key}', 'edge': '@place', 'band': 60,
        'controls': {
            'place': {'type': 'choice', 'label': 'Edge', 'value': place,
                      'options': ['top', 'bottom']},
            'rider': {'type': 'choice', 'label': 'Rider', 'value': 'none',
                      'options': ['none', 'crab']},
            **skin.controls,
            'scale': {'type': 'number', 'label': 'Size', 'value': 1.0,
                      'min': 0.6, 'max': 2.4, 'step': 0.05},
            'lift': {'type': 'number', 'label': 'Edge inset', 'value': 0,
                     'min': 0, 'max': 120, 'step': 2},
        },
        'layers': list(skin.layers),
    }


def make_skin(key, family='original', names='inside'):
    return skins.SKINS[key](palettes.resolve(family), names, skins.DEFAULT_TALL[key], 7)


class StripSkins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train = json.loads(LAST_TRAIN.read_text(encoding='utf8'))

    def test_registry_and_controls(self):
        expected = {'tape', 'sprocket', 'ink', 'pixel', 'tabs', 'paper', 'train', 'tide', 'press', 'city'}
        self.assertEqual(set(skins.SKINS), expected)
        self.assertEqual(set(skins.DEFAULT_TALL), expected)
        self.assertEqual(set(skins.TRIMS) | set(skins.SCENES), expected)
        self.assertFalse(set(skins.TRIMS) & set(skins.SCENES))
        for key in skins.SCENES:
            with self.subTest(skin=key):
                skin = make_skin(key)
                self.assertTrue(skin.note.strip())
                self.assertLessEqual(skins.DEFAULT_TALL[key], 24)
                self.assertTrue({'names', 'tall', 'thin', 'text', 'played', 'ground', 'dim'}
                                <= skin.controls.keys())
                self.assertEqual(skin.controls['names']['options'], ['inside', 'none'])
                for label in (layer for layer in skin.layers if layer['draw'] == 'text'):
                    self.assertEqual(label['field'], 'fit')
                    self.assertEqual(label['each'], 'chapter')
                    self.assertIn(label['order'], (['bar', 'title', 'short'], ['number']))
        for key in skins.TRIMS:
            with self.subTest(skin=key):
                skin = make_skin(key)
                self.assertIsInstance(skin, common.Skin)
                self.assertTrue(skin.note.strip())
                self.assertLessEqual(skins.DEFAULT_TALL[key], 20)
                self.assertTrue({'up', 'bh', 'by'} <= skin.frame.keys())
                self.assertTrue({'names', 'tall', 'thin', 'text', 'played', 'ground', 'dim'}
                                <= skin.controls.keys())
                self.assertEqual(skin.controls['names']['options'], ['inside', 'none'])
                self.assertEqual(skin.controls['thin']['value'], 7)
                labels = [layer for layer in skin.layers if layer['draw'] == 'text']
                self.assertEqual(len(labels), 3)
                for label in labels:
                    self.assertEqual(label['field'], 'fit')
                    self.assertEqual(label['order'], ['bar', 'title', 'short'])
                    self.assertEqual(label['each'], 'chapter')
                    self.assertIn('clipLeft', label)
                    self.assertIn('clipRight', label)

    def test_every_palette_mode_and_edge_renders(self):
        duration = self.train['duration']
        times = (0.0, self.train['chapters'][len(self.train['chapters'])//2]['start'],
                 max(0.0, duration-0.1))
        for key in skins.SKINS:
            for family in palettes.FAMILIES:
                for names in ('inside', 'none'):
                    skin = make_skin(key, family, names)
                    for place in ('top', 'bottom'):
                        with self.subTest(skin=key, palette=family, names=names, place=place):
                            score = Score(self.train, wrap(key, skin, place))
                            for t in times:
                                frame, _, warnings = score.frame(t, 640, 360)
                                self.assertEqual(warnings, [], t)
                                box = frame.getbbox()
                                self.assertIsNotNone(box, t)
                                self.assertGreater(box[2]-box[0], 600, t)
                                if place == 'top':
                                    self.assertLessEqual(box[3], 39, t)
                                else:
                                    self.assertGreaterEqual(box[1], 321, t)

    def test_forty_chapters_with_fourteen_rider_layers(self):
        film = project(40)
        for key in skins.SKINS:
            with self.subTest(skin=key):
                skin = make_skin(key)
                scene = wrap(key, skin)
                self.assertLessEqual(len(skin.layers), 18)
                cost = common.budget(scene, len(film['chapters']))
                self.assertLessEqual(cost['marks'], 1450, cost)
                self.assertLessEqual(cost['text'], 120, cost)
                # Exercise the same frame and both extent expressions a rider
                # consumes. These are fourteen single marks, not chapter loops.
                for i in range(14):
                    scene['layers'].append({
                        'draw': 'box', 'let': skin.frame, 'x': 100+i,
                        'y': f'up*(({skin.top})-2)+(1-up)*(({skin.bottom})+1)',
                        'w': 1, 'h': 1, 'color': '#000000',
                    })
                combined = common.budget(scene, len(film['chapters']))
                self.assertTrue(combined['fits'], combined)
                self.assertEqual(combined['marks'], cost['marks']+14)
                self.assertEqual(combined['text'], cost['text'])
                self.assertLessEqual(len(json.dumps(scene).encode('utf8')), 128000)
                # Score also enforces the vertex and expression-work budgets.
                Score(film, scene)

    def test_narrow_track_plays_to_the_exact_column(self):
        # One chapter keeps the active tint constant. At interior columns the
        # alpha at t=0 and t=d gives an independent unplayed/played reference.
        film = project(1, duration=1)
        for key in skins.TRIMS:
            with self.subTest(skin=key):
                scene = wrap(key, make_skin(key, names='none'))
                score = Score(film, scene)

                def row(t):
                    image, _, warnings = score.frame(t, 1000, 100)
                    self.assertEqual(warnings, [])
                    a = image.getchannel('A').crop((0, 3, 1000, 4))
                    return [a.getpixel((x, 0)) for x in range(a.width)]

                start, end = row(0), row(1)
                for t in (0.233, 0.547, 0.801):
                    current = row(t)
                    front = round(1000*t)
                    # Exclude only the backed needle and its immediate AA edge.
                    for x in range(6, 994):
                        if abs(x-front) <= 3:
                            continue
                        self.assertGreater(end[x]-start[x], 20, (key, t, x))
                        played = abs(current[x]-end[x]) < abs(current[x]-start[x])
                        self.assertEqual(played, x < front, (key, t, x))

                # Isolate the main wash to catch a deliberately shifted or
                # quantised fill hiding behind an otherwise correct needle.
                wash = [layer for layer in scene['layers'] if layer.get('opacity') == 'played']
                self.assertEqual(len(wash), 1)
                isolated = Score(film, {**scene, 'layers': wash})
                for t in (0.233, 0.547, 0.801):
                    image = isolated.frame(t, 1000, 100)[0]
                    self.assertEqual(image.getbbox()[2], round(1000*t), t)

    def test_phone_thickness_and_cut_signal(self):
        # Equal neighbouring hues force the seam and the active-state change
        # to carry information even when the palette itself cannot do so.
        film = project(2, duration=10)
        spec = palettes.resolve(custom=['#E0A458'])
        for key, build in ((k, skins.SKINS[k]) for k in skins.TRIMS):
            skin = build(spec, 'none', skins.DEFAULT_TALL[key], 7)
            for place in ('top', 'bottom'):
                with self.subTest(skin=key, place=place):
                    score = Score(film, wrap(key, skin, place))
                    before = score.frame(5-1/24, 1000, 100)[0]
                    at = score.frame(5, 1000, 100)[0]
                    y = 3 if place == 'top' else 96
                    self.assertGreater(at.getpixel((750, y))[3]-before.getpixel((750, y))[3], 12)
                    end = score.frame(10, 1000, 100)[0]
                    reference = end.getpixel((510, y))
                    separation = max(sum(abs(a-b) for a, b in zip(end.getpixel((x, y)), reference))
                                     for x in range(498, 503))
                    self.assertGreater(separation, 20)
                    # Count rows that actually change with progress in the
                    # first chapter, away from the cut, cap and needle.
                    start = score.frame(0, 390, 220)[0].getchannel('A')
                    played = score.frame(4, 390, 220)[0].getchannel('A')
                    rows = sum(played.getpixel((80, j))-start.getpixel((80, j)) > 10
                               for j in range(220))
                    self.assertGreaterEqual(rows, 2)

    def test_scenes_play_to_the_exact_column(self):
        # A scene draws progress its own way (a line, water, reversed type, lit windows), so compare
        # whole colours, not alpha: on the narrow strip some row must change at exactly the playhead,
        # in every column, on either edge and over light and dark palettes.
        film = project(1, duration=1)
        for key in skins.SCENES:
            for family in ('original', 'vellum'):
                for place in ('top', 'bottom'):
                    with self.subTest(skin=key, palette=family, place=place):
                        score = Score(film, wrap(key, make_skin(key, family, names='none'), place))

                        def frame(t):
                            image, _, warnings = score.frame(t, 1000, 100)
                            self.assertEqual(warnings, [])
                            return image

                        start, end = frame(0), frame(1)
                        rows = range(0, 8) if place == 'top' else range(92, 100)

                        def gap(a, b, x, y):
                            return sum(abs(p-q) for p, q in zip(a.getpixel((x, y)), b.getpixel((x, y))))

                        # the row where played and unplayed differ most, across the interior
                        y = max(rows, key=lambda j: min(gap(start, end, x, j) for x in range(20, 980, 7)))
                        self.assertGreater(min(gap(start, end, x, y) for x in range(20, 980)), 40, y)
                        for t in (0.233, 0.547, 0.801):
                            current, front = frame(t), round(1000*t)
                            for x in range(20, 980):
                                if abs(x-front) <= 6:
                                    continue
                                played = gap(current, end, x, y) < gap(current, start, x, y)
                                self.assertEqual(played, x < front, (t, x, y))

    def test_scenes_show_a_cut_between_equal_colours(self):
        # With one hue for both chapters, the cut itself must still be drawn, and progress must
        # change at least two rows of the narrow strip.
        film = project(2, duration=10)
        spec = palettes.resolve(custom=['#E0A458'])
        for key in skins.SCENES:
            skin = skins.SKINS[key](spec, 'none', skins.DEFAULT_TALL[key], 7)
            for place in ('top', 'bottom'):
                with self.subTest(skin=key, place=place):
                    score = Score(film, wrap(key, skin, place))
                    for t in (2, 10):
                        image = score.frame(t, 1000, 100)[0]
                        rows = range(0, 8) if place == 'top' else range(92, 100)
                        mark = max(max(sum(abs(a-b) for a, b in zip(image.getpixel((x, j)), image.getpixel((470, j))))
                                       for x in range(497, 504)) for j in rows)
                        self.assertGreater(mark, 40, t)
                    start, played = score.frame(0, 390, 220)[0], score.frame(4, 390, 220)[0]
                    rows = sum(sum(abs(a-b) for a, b in zip(played.getpixel((80, j)), start.getpixel((80, j)))) > 30
                               for j in range(220))
                    self.assertGreaterEqual(rows, 2)

    def test_rider_extents_follow_the_raised_tabs(self):
        # A sentinel outside the picture-side extent must clear all tab ink.
        film = project(2)
        for names, height in (('inside', 19.2), ('none', 8.5)):
            for place in ('top', 'bottom'):
                with self.subTest(names=names, place=place):
                    skin = make_skin('tabs', names=names)
                    scene = wrap('tabs', skin, place)
                    scene['layers'] = [{
                        'draw': 'box', 'let': skin.frame, 'x': 100, 'w': 4, 'h': 1,
                        'y': f'up*(({skin.top})-2)+(1-up)*(({skin.bottom})+1)',
                    }]
                    marker = Score(film, scene).frame(0, 1000, 100)[0].getbbox()
                    expected = height+1 if place == 'top' else 100-height-2
                    self.assertAlmostEqual(marker[1], expected, delta=1)


if __name__ == '__main__':
    unittest.main()
