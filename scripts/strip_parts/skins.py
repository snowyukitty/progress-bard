"""Six Title Strip skins for scene language v2.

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
    layers.extend(c.labels(spec, seg, x=label_x, y=label_y, size=label_size,
                           max_width=f'max(0,{label_width})'))
    layers.extend(c.needle(spec, base, h=needle_h, w=needle_w))
    if tip is not None:
        layers.append(tip)
    controls = c.controls(spec, names, tall, thin, text=text, tall_min=tall_min)
    return c.Skin(layers, controls, note, top='by', bottom=bottom, frame=base)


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


SKINS = {'tape': tape, 'sprocket': sprocket,
         'ink': ink, 'pixel': pixel, 'tabs': tabs, 'paper': paper}
