"""Ten Title Strip skins for scene language v2: six trims of one slip strip, and four scenes.

All skins keep square corners (rounded capsules were tried in 0.9 and removed: they read as
buttons, not as a strip of film). Coordinates are thousandths of frame width. The time wash is always clipped
at 1000*p, independently of the silhouette, seams and playhead decoration.
The caller supplies place, scale, lift and the optional rider.
"""
from . import common as c


DEFAULT_TALL = {
    'tape': 17,
    'sprocket': 19,
    'ink': 17,
    'pixel': 16.5,
    'tabs': 16,
    'paper': 17,
    'train': 22,
    'tide': 22,
    'press': 18,
    'city': 24,
}


def _segment(base, **extra):
    """True chapter spans. Decorative insets never change the time map."""
    return c.lets(c.segment(base, gap='0'), rim='min(1.2*scale,bh/5)',
                  rimY='mix(by+bh-rim,by,up)', **extra)


def _box(seg, x='sx', y='by', w='sw', h='bh', **extra):
    return {'draw': 'box', 'each': 'chapter', 'let': seg,
            'x': x, 'y': y, 'w': w, 'h': h, **extra}


def _wash(spec, shape, bridge=False, ground_floor=None):
    """Ground, chapter tint and a vertically clipped copy of the full shape.

    The faint bridge beneath capsules keeps progress visible through their
    gaps. Only the foreground tint changes on a cut, including in quiet mode.
    """
    boost = '0.24' if spec['light'] else '0.16'
    ground = '0.72*ground' if bridge else 'ground'
    if ground_floor:
        ground = f'max({ground},{ground_floor})'
    tint = '0.65*dim' if bridge else f'dim+{boost}*active'
    played = '0.66*played' if bridge else 'played'
    return [
        {**shape, 'color': spec['ground'], 'opacity': ground},
        {**shape, 'color': spec['colours'], 'opacity': tint},
        {**shape, 'color': spec['colours'], 'opacity': played,
         'clipLeft': 'sx', 'clipRight': 'min(1000*right,px)', 'when': 'px>sx'},
    ]


def _accent(spec, seg, **geometry):
    """The active chapter has an immediate, picture-side edge, with names only: on the narrow
    strip that edge is a whole pixel row of a few, and it would stop that row reading as a track
    (contract P5 on a phone); the brighter tint still marks the chapter there."""
    return _box(seg, **{'y': 'rimY', 'h': 'rim', **geometry},
                color=spec['colours'], when='active*(names==0)')


def _seam(spec, seg, points, weight='1.1*scale', opacity=0.72, color=None):
    return {'draw': 'line', 'each': 'chapter', 'let': seg, 'when': 'i>0',
            'points': points, 'weight': weight, 'color': color or spec['ink'],
            'opacity': opacity}


def _finish(spec, names, tall, thin, base, seg, layers, note, *,
            text=0.54, tall_min=10, label_y='mid', label_x='cxm',
            label_size='text*bh', label_width='sw-6*scale',
            bottom='by+bh', needle_h='bh', needle_w='1.6*scale', tip=None):
    # The playhead goes under the names: a name being read stays whole, and the needle still shows
    # above and below it at exactly t/d.
    layers.extend(c.needle(spec, base, h=needle_h, w=needle_w))
    layers.extend(c.labels(spec, seg, x=label_x, y=label_y, size=label_size,
                           max_width=f'max(0,{label_width})'))
    if tip is not None:
        layers.append(tip)
    controls = c.controls(spec, names, tall, thin, text=text, tall_min=tall_min)
    return c.Skin(layers, controls, note, top='by', bottom=bottom, frame=base)


def _trim(layers):
    """Give each layer only the lets it reads: a repeated mark pays for every let it carries."""
    import json
    out = []
    for layer in layers:
        if 'let' in layer:
            body = json.dumps({k: v for k, v in layer.items() if k != 'let'})
            layer = {**layer, 'let': c.needed(layer['let'], [body])}
        out.append(layer)
    return out


def _glow(spec, seg, opacity):
    """A faint wash of the chapter's colour over the played part of the whole band: the light a
    scene leaves behind it. It carries progress across the full height, so it still reads on a phone."""
    lift = '+0.22' if spec['light'] else ''
    return _box(seg, color=spec['colours'], opacity=f'{opacity}{lift}',
                clipLeft='sx', clipRight='min(sx+sw,px)', when='px>sx')


def tape(spec, names, tall, thin):
    """Washi strips with alternating corner cuts, double seams and stitches."""
    base = c.lets(c.frame(), outer='by+up*bh', inward='1-2*up',
                  pin='min(2.6*scale,0.2*bh)')
    seg = _segment(base, notch='min(0.9*scale,0.16*sw)', tooth='min(2.4*scale,0.2*sw)',
                   seamX='sx+min(0.95*scale,0.2*sw)+tooth')
    # Torn tape ends: each end is a zigzag of TEETH points, like tape pulled off a roll.
    TEETH = 3
    ys = [f'by+bh*{k / (2 * TEETH):.3f}' for k in range(2 * TEETH + 1)]
    right = [['sx+sw-tooth' if k % 2 else 'sx+sw', ys[k]] for k in range(2 * TEETH + 1)]
    left = [['sx' if k % 2 else 'sx+tooth', ys[k]] for k in range(2 * TEETH, -1, -1)]
    shape = {'draw': 'polygon', 'each': 'chapter', 'let': seg, 'points': right + left}
    layers = _wash(spec, shape)
    layers += [
        _accent(spec, seg, x='sx+tooth', w='sw-2*tooth'),
        *[{'draw': 'box', 'each': 80,
           'let': c.lets(base, dx='1000/count', stitch='1.15*scale'),
           'x': '(i+0.22)*dx', 'w': '0.56*dx',
           'y': y, 'h': 'stitch',
           'color': spec['needle'], 'when': '(names==0)*(bh>=10)',
           'opacity': 'mix(0.42,0.9,(i+0.5)*dx<1000*p)'}
          for y in ('by+1.3*scale', 'by+bh-1.3*scale-stitch')],
        _seam(spec, seg, [['sx', 'by'], ['sx', 'by+bh']], opacity=0.65),
        _seam(spec, seg, [['seamX', 'by'], ['seamX', 'by+bh']],
              weight='0.8*scale', opacity=0.42,
              color=spec['halo'] if spec['light'] else spec['paper']),
    ]
    tip = {'draw': 'polygon', 'let': base, 'color': spec['needle'],
           'points': [['1000*p', 'outer'],
                      ['1000*p+1.6*scale', 'outer+inward*pin/2'],
                      ['1000*p', 'outer+inward*pin'],
                      ['1000*p-1.6*scale', 'outer+inward*pin/2']]}
    return _finish(spec, names, tall, thin, base, seg, layers,
                   'Translucent washi tape with running stitches and a sewing-pin playhead.',
                   text=0.5, label_y='by+bh*(0.46+0.08*up)',
                   label_size='min(text,0.54)*bh', needle_w='1.5*scale', tip=tip)


def sprocket(spec, names, tall, thin):
    """A single outer perforation rail leaves the entire narrow bar solid."""
    base = c.lets(c.frame(), rail='3.4*scale*(names==0)',
                  bodyY='by+(1-up)*rail', bodyH='bh-rail',
                  railY='by+up*bodyH', outer='by+up*bh', inward='1-2*up')
    seg = _segment(base)
    layers = [
        {'draw': 'box', 'let': base, 'x': 0, 'w': 1000, 'y': 'railY',
         'h': 'rail', 'color': spec['ground'], 'opacity': 'ground+0.14',
         'when': 'rail>0'},
    ]
    layers += _wash(spec, _box(seg, y='bodyY', h='bodyH'))
    layers += [
        {'draw': 'box', 'each': 80, 'let': base,
         'x': 'i*12.5+3.5', 'w': 5.5, 'y': 'railY+0.7*scale',
         'h': 'max(0,rail-1.4*scale)',
         'when': 'rail>0', 'color': spec['ink'] if spec['light'] else spec['paper'],
         'opacity': 'mix(0.38,0.84,i*12.5+6.25<1000*p)'},
        _accent(spec, seg),
        _seam(spec, seg, [['sx', 'by'], ['sx', 'by+bh']],
              weight='min(1.6*scale,0.35*sw)', opacity=0.9,
              color=spec['ink'] if spec['light'] else spec['ground']),
    ]
    tip = {'draw': 'polygon', 'let': base, 'when': 'rail>0',
           'color': spec['needle'],
           'points': [['1000*p-2*scale', 'outer'], ['1000*p+2*scale', 'outer'],
                      ['1000*p', 'outer+inward*2.2*scale']]}
    return _finish(spec, names, tall, thin, base, seg, layers,
                   'Tinted film cells, a single perforation rail and dark reel splices.',
                   tall_min=14, label_y='bodyY+bodyH/2', label_size='text*bodyH', tip=tip)


def ink(spec, names, tall, thin):
    """Layered watercolour and a deterministic hand-ruled picture-side edge."""
    base = c.lets(c.frame(), edgeY='mix(by+bh,by,up)', inward='2*up-1',
                  pen='mix(1.3,0.9,names==1)*scale',
                  amplitude='mix(1,0.5,names==1)*scale')
    seg = _segment(base, lean='min(0.4*scale,0.15*sw)', wt='mix(1.7,0.3,names==1)*scale',
                   wa='by+1.05*wt')
    # A wash never stops on a ruled line: its free edge wanders, differently per chapter.
    N = 3
    top = [[f'sx+sw*{k / N:.3f}', f'wa+wt*sin({1.9 * k:.2f}+2.3*i)'] for k in range(N + 1)]
    bot = [['sx+sw', 'by+bh'], ['sx', 'by+bh']]   # the picture-side edge is the ruled line below
    wash = {'draw': 'polygon', 'each': 'chapter', 'let': seg, 'points': top + bot}
    layers = _wash(spec, wash)
    layers += [
        # pigment pools where the wash dried: a darker tide line along the wandering top edge
        {'draw': 'line', 'each': 'chapter', 'let': seg, 'points': top, 'weight': '1.2*scale',
         'color': spec['ink'], 'opacity': '0.45*(names==0)'},
    ]
    layers += [
        _box(seg, y='by+1.4*scale', h='bh-2.8*scale',
             color=spec['colours'], opacity='played*0.22',
             clipLeft='sx', clipRight='min(1000*right,px)', when='px>sx'),
        _accent(spec, seg),
    ]
    curve = {'draw': 'curve', 'let': base, 'samples': 180, 'x': '1000*s',
             'y': 'edgeY+inward*(pen+(0.3*sin(s*37)+0.16*sin(s*89+1.4))*amplitude)'}
    layers += [
        {**curve, 'weight': '0.95*scale', 'color': spec['needle'], 'opacity': 0.55},
        {**curve, 'weight': 'mix(1.55,1.2,names==1)*scale', 'color': spec['ink'],
         'opacity': 0.88, 'clipLeft': 0, 'clipRight': '1000*p'},
        _seam(spec, seg, [['sx+lean', 'by+0.5*scale'],
                          ['sx-lean', 'by+bh-0.5*scale']], weight='1.2*scale'),
    ]
    nib = 'mix(by+bh-1.4*scale,by+1.4*scale,up)'
    tip = {'draw': 'polygon', 'let': base, 'color': spec['needle'],
           'points': [['1000*p', f'{nib}-1.6*scale'], ['1000*p+1.4*scale', nib],
                      ['1000*p', f'{nib}+1.6*scale'], ['1000*p-1.4*scale', nib]]}
    return _finish(spec, names, tall, thin, base, seg, layers,
                   'Two watercolour washes with a hand-ruled edge and ink nib.',
                   text=0.52, label_y='mid+inward*0.45*scale',
                   label_size='min(text,0.56)*bh', needle_w='1.8*scale', tip=tip)


def pixel(spec, names, tall, thin):
    """Stepped corners and played bevels without snapping the time front."""
    base = c.lets(c.frame(), pu='min(2.6*scale,bh/4.5)')
    seg = _segment(base, ins='pu*(sw>=4*pu)', endX='sx+sw')
    shape = {'draw': 'polygon', 'each': 'chapter', 'let': seg, 'points': [
        ['sx+ins', 'by'], ['endX-ins', 'by'],
        ['endX-ins', 'by+ins'], ['endX', 'by+ins'],
        ['endX', 'by+bh-ins'], ['endX-ins', 'by+bh-ins'],
        ['endX-ins', 'by+bh'], ['sx+ins', 'by+bh'],
        ['sx+ins', 'by+bh-ins'], ['sx', 'by+bh-ins'],
        ['sx', 'by+ins'], ['sx+ins', 'by+ins'],
    ]}
    layers = _wash(spec, shape)
    for y, color, alpha in (
            ('by', spec['paper'], 0.42),
            ('by+bh-pu', spec['ink'] if spec['light'] else spec['ground'], 0.5)):
        # 8-bit bevel on every cell: a light top row and a dark bottom row, a whole pixel unit each
        layers.append(_box(seg, x='sx+ins', w='sw-2*ins', y=y, h='pu',
                           color=color, opacity=alpha, when='names==0'))
    layers += [
        _accent(spec, seg, x='sx+ins', w='sw-2*ins'),
        _seam(spec, seg, [['sx', 'by+ins'], ['sx', 'by+bh-ins']],
              weight='min(pu,0.3*sw)', opacity=0.84),
    ]
    return _finish(spec, names, tall, thin, base, seg, layers,
                   'Stepped arcade cells with a bright bevel and square playhead.',
                   text=0.5, label_size='min(text,0.54)*bh',
                   label_width='sw-4*pu', needle_w='pu')


def tabs(spec, names, tall, thin):
    """Index tabs with an instantaneous raised cap on the picture side."""
    # Define rise before by, which references it. The rider can reuse all of
    # these lets without any chapter-dependent variables or a moving anchor.
    base = c.lets({'rise': 'mix(3.2,1.5,names==1)*scale'}, c.frame('rise'),
                  baseY='by+up*rise', edgeY='mix(by+bh,by+rise,up)',
                  tipY='mix(by+bh+rise,by,up)')
    seg = _segment(base, sl='min(2*scale,0.22*sw)')
    layers = _wash(spec, _box(seg, y='baseY'))
    layers += [
        {'draw': 'polygon', 'each': 'chapter', 'let': seg, 'when': 'active',
         'points': [['sx', 'edgeY'], ['sx+sl', 'tipY'],
                    ['sx+sw-sl', 'tipY'], ['sx+sw', 'edgeY']],
         'color': spec['colours'], 'opacity': 0.96},
        _seam(spec, seg, [['sx+sl/2', 'baseY'], ['sx-sl/2', 'baseY+bh']],
              weight='1.15*scale', opacity=0.68),
    ]
    return _finish(spec, names, tall, thin, base, seg, layers,
                   'Angled index tabs with the current chapter raised toward the picture.',
                   text=0.52, label_y='baseY+bh/2',
                   label_size='min(text,0.54)*bh*(1+0.06*active)',
                   label_width='sw-2*sl-3*scale', bottom='by+bh+rise',
                   needle_h='bh+rise', needle_w='1.5*scale')


def paper(spec, names, tall, thin):
    """Cut paper: each chapter a scissor-cut slip laid over the last, with a soft cast shadow.

    The cuts are straight lines at a small fixed slant per chapter (no rounded corner anywhere); the
    slant never moves the time map, since sx and sw stay the true span and the wash is clipped at px.
    """
    base = c.lets(c.frame(), inward='1-2*up', drop='mix(1.3,0.8,names==1)*scale')
    # Deterministic per-chapter slants: top and bottom edges tilt a little, ends are cut on a bias.
    seg = _segment(base, cut='min(1.5*scale,0.16*bh)', ta='cut*sin(i*2.39+0.6)', tb='cut*sin(i*1.73+2.1)',
                   ea='min(1.8*scale,0.2*sw)*((i%3)-1)', eb='min(1.8*scale,0.2*sw)*(((i+1)%3)-1)')
    outline = [['sx+ea', 'by+ta'], ['sx+sw', 'by-ta'], ['sx+sw+eb', 'by+bh+tb'], ['sx', 'by+bh-tb']]
    # The current slip lifts off the page on its cut: its shadow falls longer and darker.
    seg['hover'] = 'drop*(1+1.1*active)'
    shadow = {'draw': 'polygon', 'each': 'chapter', 'let': seg, 'color': '#120E0B',
              'opacity': 'mix(0.42,0.3,names==1)+0.2*active',
              'points': [[x, f'{y}+inward*hover'] for x, y in [['sx+ea+hover', 'by+ta'], ['sx+sw+hover', 'by-ta'],
                                                              ['sx+sw+eb+hover', 'by+bh+tb'], ['sx+hover', 'by+bh-tb']]]}
    shape = {'draw': 'polygon', 'each': 'chapter', 'let': seg, 'points': outline}
    # Paper is nearly opaque: with names, the ground under each slip is at least 0.78 opaque, so footage
    # does not show through (the narrow strip keeps its light wash, where the alpha itself carries progress).
    layers = [shadow] + _wash(spec, shape, ground_floor='0.78*(names==0)')
    layers += [
        _accent(spec, seg),
        # The cut edge of each slip, so a cut shows even between two chapters of the same colour.
        _seam(spec, seg, [['sx+ea', 'by+ta'], ['sx', 'by+bh-tb']], weight='1.1*scale', opacity=0.7,
              color='#120E0B'),
        # Paper grain: fixed fibres scattered along the strip, lighter where it is played.
        {'draw': 'box', 'each': 90, 'let': c.lets(base, gx='(i*83.17+31)%1000', gy='((i*37.3)%10)/10'),
         'x': 'gx', 'w': '0.55*scale', 'y': 'by+bh*(0.15+0.7*gy)', 'h': '0.3*scale',
         'color': spec['paper'], 'when': '(names==0)*(bh>=10)',
         'opacity': 'mix(0.10,0.22,gx<1000*p)'},
    ]
    flag = 'mix(by,by+bh,up)'
    tip = {'draw': 'polygon', 'let': base, 'color': spec['needle'],
           'points': [['1000*p-0.8*scale', flag], ['1000*p+2.6*scale', f'{flag}+inward*1.3*scale'],
                      ['1000*p-0.8*scale', f'{flag}+inward*2.6*scale']]}
    return _finish(spec, names, tall, thin, base, seg, layers,
                   'Scissor-cut paper slips laid one over the next, each with a soft shadow, and a paper pennant playhead.',
                   text=0.5, label_size='min(text,0.54)*bh', label_width='sw-5*scale', tip=tip)


def train(spec, names, tall, thin):
    """A route map: the film is one railway line, every chapter starts at a station, and a small
    train carries the playhead. Played track is thick and takes the chapter's line colour; stations
    already reached are filled, the ones ahead are open rings; the door opens at each station."""
    base = c.lets(c.frame(), inward='1-2*up', show='names==0',
                  ty='mix(mix(by+0.71*bh,by+0.29*bh,up),by+bh/2,names==1)',
                  ny='mix(by+0.31*bh,by+0.70*bh,up)',
                  line='mix(4.2*scale,0.62*bh,names==1)', ring='mix(3.3*scale,0.5*bh,names==1)')
    seg = _segment(base)
    whole = {'draw': 'box', 'let': base, 'x': 0, 'w': 1000, 'y': 'by', 'h': 'bh'}
    layers = [
        # the paper the map is printed on, one sheet, firm enough to read over any footage
        {**whole, 'color': spec['ground'], 'opacity': 'max(ground,0.8*show+0.5*(names==1))'},
        # the stretch already travelled keeps a little of each line's colour
        _glow(spec, seg, 'mix(0.2,0.34,names==1)'),
        # track ahead: a fine ruled line
        {**whole, 'y': 'ty-0.45*scale', 'h': '0.9*scale', 'color': spec['paper'], 'opacity': 0.55},
        # track behind: the chapter's line colour, thick, exactly to the playhead
        _box(seg, y='ty-line/2', h='line', color=spec['colours'], opacity=1,
             clipLeft='sx', clipRight='min(sx+sw,px)', when='px>sx'),
        # stations: a ring at every chapter start, filled once the train has passed it
        _box(seg, x='sx-ring', w='2*ring', y='ty-ring', h='2*ring', draw='ellipse',
             color=spec['paper'], opacity=1),
        _box(seg, x='sx-0.58*ring', w='1.16*ring', y='ty-0.58*ring', h='1.16*ring', draw='ellipse',
             color=spec['colours'], when='px>=sx'),
        _box(seg, x='sx-0.58*ring', w='1.16*ring', y='ty-0.58*ring', h='1.16*ring', draw='ellipse',
             color=spec['ground'], opacity=1, when='px<sx'),
        # the terminus: a buffer stop
        {'draw': 'box', 'let': base, 'x': '1000-1.1*ring', 'w': '1.1*ring', 'y': 'ty-1.2*ring', 'h': '2.4*ring',
         'color': spec['paper'], 'opacity': 1},
    ]
    # station names, set beside their station like a printed line map
    name = {'draw': 'text', 'each': 'chapter', 'let': seg, 'field': 'fit', 'order': c.WORDS,
            'align': 'left', 'x': 'sx+0.9*ring', 'y': 'ny', 'size': 'text*bh',
            'maxWidth': 'max(0,sw-1.8*ring)', 'when': 'show'}
    layers += [
        {**name, 'color': spec['paper'], 'opacity': 'mix(0.66,1,active)'},
    ]
    # the train: a cab whose nose is the playhead, two windows, and a door that opens at each station
    # the train sits on the line, its nose on the playhead (cy: the height of its middle)
    cab = c.lets(base, car='mix(13,4,names==1)*scale', ch='mix(5.6*scale,0.8*bh,names==1)', px='1000*p',
                 cy='ty')
    layers += [
        {'draw': 'box', 'let': cab, 'x': 'px-car', 'w': 'car', 'y': 'cy-ch/2', 'h': 'ch',
         'color': spec['needle'], 'opacity': 1},
        {'draw': 'polygon', 'let': cab, 'color': spec['needle'],
         'points': [['px', 'cy-ch/2'], ['px+0.5*ch', 'cy+0.1*ch'], ['px+0.5*ch', 'cy+ch/2'], ['px', 'cy+ch/2']]},
        {'draw': 'box', 'each': 2, 'let': cab, 'x': 'px-car+(0.12+0.3*i)*car', 'w': '0.2*car',
         'y': 'cy-ch/2+0.22*ch', 'h': '0.3*ch', 'color': spec['halo'], 'opacity': 0.85, 'when': 'show'},
        {'draw': 'box', 'let': cab, 'x': 'px-0.3*car', 'w': '0.16*car', 'y': 'cy-ch/2+0.18*ch',
         'h': '0.82*ch', 'color': spec['ground'], 'opacity': 1, 'when': 'elapsed<0.9'},
    ]
    controls = c.controls(spec, names, tall, thin, text=0.34, tall_min=14)
    return c.Skin(_trim(layers), controls,
                  'A route map: chapters are stations on one line, the played track takes each line colour, '
                  'and a small train carries the playhead.', top='by', bottom='by+bh', frame=base)

def tide(spec, names, tall, thin):
    """A woodcut tide: played time is water that has come in, its top a slow swell cut like a
    woodblock, and at the playhead one wave breaks forward with a curl of foam and a buoy on the
    exact moment. Ahead lies calm, flat water and the chapter names; posts mark each harbour."""
    base = c.lets(c.frame(), inward='1-2*up', show='names==0',
                  sea='mix(mix(by+0.74*bh,by+0.26*bh,up),by+0.4*bh,names==1)',
                  deep='mix(by+bh,by,up)', amp='mix(2.0,0.9,names==1)*scale',
                  ny='mix(by+0.3*bh,by+0.72*bh,up)')
    foam = spec['halo'] if spec['light'] else spec['paper']
    seg = _segment(base, ph='0.09*sx+i', kk='0.09*sw')
    N = 8
    crest = [[f'sx+sw*{k / N:.3f}', f'sea-inward*amp*(1+sin({k / N:.3f}*kk+ph))'] for k in range(N + 1)]
    water = {'draw': 'polygon', 'each': 'chapter', 'let': seg,
             'points': crest + [['sx+sw', 'deep'], ['sx', 'deep']],
             'clipLeft': 'sx', 'clipRight': 'min(sx+sw,px)', 'when': 'px>sx'}
    whole = {'draw': 'box', 'let': base, 'x': 0, 'w': 1000, 'y': 'by', 'h': 'bh'}
    layers = [
        {**whole, 'color': spec['ground'], 'opacity': 'max(ground,0.78*show+0.5*(names==1))'},
        _glow(spec, seg, 'mix(0.14,0.3,names==1)'),
        # the stretch of coast being played catches the light, above the waterline, from its first frame
        _box(seg, h='sea-by-2*amp', color=spec['paper'], opacity=0.16, when='active*show*(up==0)'),
        _box(seg, y='sea+2*amp', h='by+bh-sea-2*amp', color=spec['paper'], opacity=0.16, when='active*show*up'),
        # calm water ahead: a flat line at sea level
        {**whole, 'y': 'sea-0.4*scale', 'h': '0.8*scale', 'color': spec['paper'], 'opacity': 0.45},
        # the tide that has come in, each chapter its own colour of water
        {**water, 'color': spec['colours'], 'opacity': 0.95},
        # woodcut grain: two swell lines cut into the water
        *[{'draw': 'line', 'each': 'chapter', 'let': seg, 'weight': '0.7*scale', 'color': spec['halo'],
           'opacity': 0.4, 'clipLeft': 'sx', 'clipRight': 'min(sx+sw,px)-3*scale', 'when': 'px>sx',
           'points': [[f'sx+sw*{k / N:.3f}',
                       f'sea+inward*({off}*bh)-inward*0.6*amp*(1+sin({k / N:.3f}*kk+ph+{q}))']
                      for k in range(N + 1)]} for off, q in ((0.2, 1.2),)],
        # harbour posts at every chapter start
        _box(seg, x='sx-0.9*scale', w='1.8*scale', y='mix(sea-2.5*scale,by,up)', h='mix(by+bh-sea+2.5*scale,sea+2.5*scale-by,up)',
             when='i>0', color=spec['paper'], opacity=0.85),
    ]
    # the breaking wave at the playhead: a curl leaning forward, foam on its lip, the buoy on the moment
    # with names shown the crest stops at the band's midline, under the text line, so the wave breaks
    # below the name being read and never through it
    w = c.lets(base, px='1000*p', hw='mix(11,6,names==1)*scale',
               top='mix(mix(sea,mix(by,by+bh,up),0.75),by+0.5*bh,show)')
    # a breaking wave: back slope, crest, a lip curling forward and down, and the hollow barrel under it
    curl = [['px-1.00*hw', 'mix(sea,top,0.00)'],
            ['px-0.72*hw', 'mix(sea,top,0.22)'],
            ['px-0.48*hw', 'mix(sea,top,0.55)'],
            ['px-0.24*hw', 'mix(sea,top,0.86)'],
            ['px+0.00*hw', 'mix(sea,top,1.00)'],
            ['px+0.24*hw', 'mix(sea,top,0.97)'],
            ['px+0.40*hw', 'mix(sea,top,0.82)'],
            ['px+0.44*hw', 'mix(sea,top,0.62)'],
            ['px+0.33*hw', 'mix(sea,top,0.66)'],
            ['px+0.22*hw', 'mix(sea,top,0.76)'],
            ['px+0.10*hw', 'mix(sea,top,0.72)'],
            ['px+0.02*hw', 'mix(sea,top,0.52)'],
            ['px+0.05*hw', 'mix(sea,top,0.28)'],
            ['px+0.16*hw', 'mix(sea,top,0.08)'],
            ['px+0.24*hw', 'mix(sea,top,0.00)'],
            ['px+0.24*hw', 'deep'], ['px-hw', 'deep']]
    layers += [
        {'draw': 'polygon', 'let': w, 'points': curl, 'color': foam, 'opacity': 0.97},
        # woodcut gouge lines on the wave's face
        {'draw': 'polygon', 'let': w, 'color': spec['ink'] if spec['light'] else spec['halo'], 'opacity': 0.22,
         'points': [['px-0.62*hw', 'mix(sea,top,0.30)'], ['px-0.36*hw', 'mix(sea,top,0.68)'], ['px-0.12*hw', 'mix(sea,top,0.90)'], ['px+0.00*hw', 'mix(sea,top,0.84)'], ['px-0.20*hw', 'mix(sea,top,0.60)'], ['px-0.42*hw', 'mix(sea,top,0.32)']]},
        {'draw': 'box', 'each': 5, 'let': w, 'x': 'px-hw*(0.25+0.17*i)', 'w': '0.9*scale',
         'y': 'mix(sea,top,0.62)-inward*(0.4+0.3*sin(i*2.1))*scale', 'h': '0.9*scale', 'color': foam,
         'opacity': 0.9, 'when': 'show'},
        # the needle: the full band without names; with names, from the crest into the water only
        {'draw': 'box', 'let': w, 'x': 'px-0.6*scale', 'w': '1.2*scale',
         'y': 'mix(by,mix(top,deep,up),show)', 'h': 'mix(bh,mix(deep-top,top-deep,up),show)',
         'color': spec['needle'], 'opacity': 0.95},
    ]
    # Names last, over a soft halo: the wave breaks behind the name being read, never through it.
    name = {'draw': 'text', 'each': 'chapter', 'let': seg, 'field': 'fit', 'order': c.WORDS,
            'align': 'left', 'x': 'sx+2*scale', 'y': 'ny', 'size': 'text*bh',
            'maxWidth': 'max(0,sw-4*scale)', 'when': 'show'}
    layers += [{**name, 'x': 'sx+2.5*scale', 'y': 'ny+0.5*scale', 'color': spec['halo'], 'opacity': spec['halo_opacity']},
               {**name, 'color': spec['paper'], 'opacity': 'mix(0.68,1,active)'}]
    controls = c.controls(spec, names, tall, thin, text=0.36, tall_min=14)
    return c.Skin(_trim(layers), controls,
                  'A woodcut tide: played time is water that has come in, and at the playhead one wave breaks '
                  'forward over calm water ahead.', top='by', bottom='by+bh', frame=base)

def press(spec, names, tall, thin):
    """Extra!: the chapters set as one line of newspaper type. Ahead is a white galley proof with
    black type; what has played is inked, reversed out of solid black; the playhead is a red
    composing rule. Each chapter opens with its number, printed in red."""
    base = c.lets(c.frame(), inward='1-2*up', show='names==0')
    seg = _segment(base, num='min(0.74*bh,0.4*sw)*show', lx='sx+num+1.2*scale*show+2*scale*(names==1)')
    ink_, sheet = '#141210', '#F6F1E6'
    whole = {'draw': 'box', 'let': base, 'x': 0, 'w': 1000, 'y': 'by', 'h': 'bh'}
    layers = [
        {**whole, 'color': sheet, 'opacity': 'max(ground,0.93*show+0.7*(names==1))'},
        {**whole, 'color': ink_, 'opacity': 0.97, 'clipRight': '1000*p'},
        # the chapter's colour as a thin register line on the outer edge, played part only
        _box(seg, y='mix(by,by+bh-1.4*scale,up)', h='1.4*scale', color=spec['colours'], opacity=1,
             clipLeft='sx', clipRight='min(sx+sw,px)', when='px>sx'),
        # column rules between chapters, in whichever ink is not under them
        _box(seg, x='sx-0.45*scale', w='0.9*scale', y='by+0.14*bh', h='0.72*bh', when='(i>0)*(px<sx)',
             color=ink_, opacity=0.8),
        _box(seg, x='sx-0.45*scale', w='0.9*scale', y='by+0.14*bh', h='0.72*bh', when='(i>0)*(px>=sx)',
             color=sheet, opacity=0.7),
    ]
    # the chapter number, set large and bold at each chapter start
    number = {'draw': 'text', 'each': 'chapter', 'let': seg, 'field': 'fit', 'order': ['number'], 'align': 'center',
              'x': 'sx+num/2+0.6*scale', 'y': 'mid', 'size': '0.64*bh', 'maxWidth': 'num', 'when': 'show'}
    title = {'draw': 'text', 'each': 'chapter', 'let': seg, 'field': 'fit', 'order': c.WORDS,
             'align': 'left', 'x': 'lx', 'y': 'mid', 'size': 'text*bh', 'maxWidth': 'max(0,sx+sw-lx-2*scale)',
             'when': 'show'}
    # the composing rule (playhead) with its two register marks, under the type so letters stay whole
    # with names shown the rule stops short of the type line (the two inks of the name mark the moment
    # there), so it never runs between letters
    rule = c.lets(base, px='1000*p', mk='mix(2.4,1.4,names==1)*scale', gap='0.27*bh*show')
    layers += [
        {'draw': 'box', 'let': rule, 'x': 'px-0.9*scale', 'w': '1.8*scale', 'y': 'by', 'h': 'mid-gap-by',
         'color': '#D2321E', 'opacity': 1},
        {'draw': 'box', 'let': rule, 'x': 'px-0.9*scale', 'w': '1.8*scale', 'y': 'mid+gap', 'h': 'by+bh-mid-gap',
         'color': '#D2321E', 'opacity': 1},
        {'draw': 'polygon', 'let': rule, 'color': '#D2321E',
         'points': [['px-mk', 'by'], ['px+mk', 'by'], ['px', 'by+mk']]},
        {'draw': 'polygon', 'let': rule, 'color': '#D2321E',
         'points': [['px-mk', 'by+bh'], ['px+mk', 'by+bh'], ['px', 'by+bh-mk']]},
    ]
    # the number is printed once, in the press's red, which reads on the white sheet and the black alike
    layers.append({**number, 'color': '#E2412A', 'opacity': 1})
    # the chapter being read is marked like a proof: a red rule along its outer edge, the moment it starts
    layers.append(_box(seg, y='mix(by,by+bh-mix(2,1.2,names==1)*scale,up)', h='mix(2,1.2,names==1)*scale',
                       color='#E2412A', opacity=1, when='active'))
    for layer in (title,):
        layers += [
            {**layer, 'color': ink_, 'opacity': 1, 'clipLeft': 'max(sx,px)', 'clipRight': 'sx+sw',
             'when': f"({layer.get('when', 1)})*(px<sx+sw)"},
            {**layer, 'color': sheet, 'opacity': 1, 'clipLeft': 'sx', 'clipRight': 'min(sx+sw,px)',
             'when': f"({layer.get('when', 1)})*(px>sx)"},
        ]
    controls = c.controls(spec, names, tall, thin, text=0.5, tall_min=10)
    return c.Skin(_trim(layers), controls,
                  'Extra!: chapters set as one line of newspaper type, inked in reverse as they play, '
                  'with a red composing rule for the playhead.', top='by', bottom='by+bh', frame=base)


def city(spec, names, tall, thin):
    """Night Shift: the film is a street of pixel buildings at night. Each chapter is a block of
    houses; as the film plays, their windows light up, block by block, up to a searchlight at the
    playhead. Lanes of light separate the blocks; ahead the city is a dark silhouette. The city always
    stands upright, sky and names above the roofs, on either edge."""
    base = c.lets(c.frame(), inward='1-2*up', show='names==0',
                  roof='mix(by+0.42*bh,by,names==1)', street='by+bh', cell='max(1,mix(2.1,1.2,names==1)*scale)')
    seg = _segment(base)
    night = '#14121C'
    # buildings: 125 columns across the frame, each a fixed pseudo-random height
    def trimmed(extra, layer):
        full = c.lets(base, **extra)
        keys = [str(v) for k, v in layer.items() if k not in ('draw', 'each', 'color')]
        return {**layer, 'let': c.needed(full, keys + [str(v) for v in extra.values()])}
    bld = trimmed({'hgt': '0.3+0.7*((i*i*7+i*3)%11)/10'},
                  {'draw': 'box', 'each': 125, 'x': 'i*8', 'w': '8', 'color': '#07060B', 'opacity': 0.95,
                   'y': 'street-(street-roof)*hgt', 'h': '(street-roof)*hgt'})
    wins = [trimmed({'hgt': '0.3+0.7*((i*i*7+i*3)%11)/10'},
                    {'draw': 'box', 'each': 125, 'w': 'cell', 'h': 'cell', 'color': '#FFD36A', 'opacity': 0.95,
                     'x': f'i*8+{1.4 + 3.4 * row}',
                     'y': f'street-(street-roof)*hgt+{1.3 + 3.0 * row}*scale',
                     'when': f'(i*8<1000*p)*((street-roof)*hgt>{3.0 * row + 4}*scale)*((i*{37 + 11 * row})%5>0)'})
            for row in (0, 1)]
    whole = {'draw': 'box', 'let': base, 'x': 0, 'w': 1000, 'y': 'by', 'h': 'bh'}
    layers = [
        {**whole, 'color': night, 'opacity': 'max(ground,0.55*show+0.35*(names==1))'},
        _glow(spec, seg, 'mix(0.14,0.32,names==1)'),
        # the block being played: its sky catches the light of the street
        _box(seg, h='0.42*bh', color='#FFC85A', opacity=0.12, when='active*show'),
        bld,
        # played blocks: their facades catch the light, so progress reads even on the narrow strip
        {**bld, 'color': '#FFC85A', 'opacity': 'mix(0.2,0.5,names==1)', 'clipRight': '1000*p'},
        *wins,
        # each chapter's block is lit in its own colour along the street once played
        _box(seg, y='street-1.2*scale', h='1.2*scale', color=spec['colours'], opacity=1,
             clipLeft='sx', clipRight='min(sx+sw,px)', when='px>sx'),
        # lanes between blocks: a thin gap of light from the roofs to the street
        _box(seg, x='sx-0.6*scale', w='1.2*scale', y='roof', h='street-roof',
             when='i>0', color=spec['colours'], opacity=0.75),
    ]
    beam = c.lets(base, px='1000*p')
    layers += [
        {'draw': 'polygon', 'let': beam, 'color': '#FFE9A8', 'opacity': 0.28,
         'points': [['px-0.8*scale', 'street'], ['px+0.8*scale', 'street'], ['px+4*scale', 'roof'],
                    ['px-4*scale', 'roof']]},
        # the playhead: a lamp post from the street to the roofs, and a short mark on the sky's edge
        {'draw': 'box', 'let': beam, 'x': 'px-0.7*scale', 'w': '1.4*scale', 'y': 'roof', 'h': 'street-roof',
         'color': '#FFE9A8', 'opacity': 1},
        {'draw': 'box', 'let': beam, 'x': 'px-0.7*scale', 'w': '1.4*scale', 'y': 'by', 'h': '0.12*bh',
         'color': '#FFE9A8', 'opacity': 1, 'when': 'show'},
    ]
    # names hang in the sky above their block
    name = {'draw': 'text', 'each': 'chapter', 'let': seg, 'field': 'fit', 'order': c.WORDS,
            'align': 'left', 'x': 'sx+2*scale', 'y': 'by+0.22*bh', 'size': 'text*bh',
            'maxWidth': 'max(0,sw-4*scale)', 'when': 'show'}
    layers += [
        {**name, 'color': '#000000', 'opacity': 0.8, 'x': 'sx+2.4*scale', 'y': 'by+0.22*bh+0.4*scale'},
        {**name, 'color': '#F4EEDD', 'opacity': 'mix(0.62,1,active)'},
    ]
    controls = c.controls(spec, names, tall, thin, text=0.36, tall_min=14)
    return c.Skin(_trim(layers), controls,
                  'Night Shift: a pixel street at night whose windows light up block by block as the film plays, '
                  'with a searchlight at the playhead.', top='by', bottom='by+bh', frame=base)

SKINS = {'tape': tape, 'sprocket': sprocket, 'ink': ink, 'pixel': pixel, 'tabs': tabs, 'paper': paper,
         'train': train, 'tide': tide, 'press': press, 'city': city}
# Two families. The trims (0.9-0.10) share one composition, coloured slips, and differ at the edges; they
# stay so earlier commands reproduce. The scenes (0.11) each tell time with their own picture: a route
# map, a tide, a line of type, a street at night. Paper leads the trims and is the default.
TRIMS = ('tape', 'sprocket', 'ink', 'pixel', 'tabs', 'paper')
SCENES = ('train', 'tide', 'press', 'city')
FEATURED = ('paper', 'train', 'tide', 'press', 'city')
