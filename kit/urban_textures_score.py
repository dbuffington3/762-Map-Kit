"""Score the kit's urban textures against the game's own, and draw them side by side.

    python kit/urban_textures_score.py <game dir> <out dir> [--before <folder of earlier PNGs>] [--save <folder>]
                                       [--family name,name]

<out dir> gets one sheet per family (game on the left), scores.md and scores.json.  The sheets show the game's own
pictures: keep the out dir out of any repository.  --save writes our textures as PNG, to pass as --before later.

Every picture is first resampled to 40 texels per metre of wall, using the repeat size the shipped levels give the
game's texture and METRES below for ours, so that the numbers compare what a player sees and not pixel counts.

    light      mean luminance, 0-255
    sat        mean colour saturation, 0-1
    contrast   standard deviation of luminance
    detail     mean strength of features under about 7 cm
    wear       standard deviation of features between about 7 cm and 80 cm (mottling, stains, chips)
    repeat     strength of blotches over 40 cm that are not straight bands, times how often the picture repeats in
               10 m: what the eye picks out as tiling
    texels/m   the texture's own resolution on the wall

A metric scores 10 when ours lies within the game's range for the family and falls a point for each step outside
(see SPREAD).  The overall score is the mean, weighted towards the worst three: one bad property spoils a texture.
The numbers cannot judge drawing, lettering or whether a thing is recognisable; look at the sheets for that.
"""
import json
import os
import pickle
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
import images
import maps
import vfs
import urban_textures as ut
import urban_textures_props      # noqa: F401  (registers its textures)
import urban_textures_landmarks  # noqa: F401

TOWNS = ('Santa_Mariya', 'Sagrada', 'KaliKantinos', 'Olvidad', 'CiudadDeOro')
TPM = 40.0                       # the texels per metre everything is compared at
# family -> (the game's nearest textures, our keys)
FAMILIES = {
    'plaster': (['wall_out_stucco_wt01', 'wall_stone@church_02', 'wall_stone@concrete_002j', 'wall_stucko_25',
                 'wall_stone@brick_010n'],
                ['plaster_cream_worn', 'plaster_ochre_worn', 'plaster_rose_wrecked', 'plaster_white_clean',
                 'plaster_blue_worn']),
    'facade': (['wall_stone@back_building_001', 'wall_stone@back_building_005', 'wall_stone@back_building_011',
                'wall_stone@stucco_015j', 'wall_stone@stucco_015j-1', 'wall_stone@wall_001j-1'],
               ['facade_windows_cream', 'facade_balcony_ochre', 'facade_office_grey', 'facade_boarded_rose',
                'facade_shopfront_blue', 'facade_windows_terracotta', 'facade_wide_windows_cream',
                'facade_wide_boarded_rose']),
    'brick': (['wall_brick_07', 'wall_stone@brick_002j', 'wall_stone@brick_013a', 'wall_stone@brick_014a',
               'wall_stone@concrete_007j-1'],
              ['brick_red', 'brick_brown', 'brick_pale', 'brick_sooty', 'block']),
    'concrete': (['wall_stone@concrete_002j', 'wall_stone@concrete_003a', 'universal_concrete_01',
                  'wall_stone@concrete_007j'],
                 ['concrete_plain', 'concrete_stained', 'concrete_panels']),
    'roof': (['roof_tile_dcn_3', 'roof_metal@metal_002j', 'roof_metal@metal_001j', 'roof_metal@shifer_03a',
              'roof_metal@shifer_01j', 'roof_stone@stone_001j'],
             ['rooftile', 'rooftile_old', 'corrugated_rust', 'corrugated_galv', 'corrugated_red', 'tar']),
    'ground': (['gound_asfalt2_noalpha', 'gound_dirt', 'universal_concrete_01', 'floor_stone_x01',
                'wall_stone@brick_004a'],
               ['asphalt_plain', 'asphalt_cracked', 'sidewalk', 'pavers', 'cobbles', 'paving_grey', 'paving_terra']),
    'wood': (['wall_wood@wood_003n', 'wall_wood@wood_005j', 'wall_wood@fence_002a', 'wall_wood@wood_008j',
              'door_wood@door002j'],
             ['wood_bare', 'wood_dark', 'wood_green', 'shutter_green', 'shutter_brown']),
    'metal': (['wall_metal@flat_002j', 'wall_metal@flat_003n', 'wall_metal@flat_005n', 'door_metal@door001j',
               'roof_metal@metal_005j'],
              ['paint_red', 'paint_green', 'paint_white', 'iron', 'roller', 'rust']),
    'cloth': (['obj_misc@tent_004j', 'obj_cloth_tent_a01', 'obj_misc@camonet_01j'],
              ['awning_red', 'awning_blue', 'canvas_cream']),
    'signs': (['obj_title_shop_a01', 'sign', 'wood_aduana_sign_001', 'banner-wshop', 'wall_paper@paper_posters_002'],
              ['signs', 'posters']),
    'crates': (['obj_wood@boxes_001j', 'obj_wood@weaponcrates_001', 'obj_wood@barrel_01'],
               ['crate', 'crate_stencil', 'goods']),
    'decals': (['wall_paper@paper_posters_002', 'obj_metal_signs', 'wall_stone@brick_007j'],
               ['graffiti', 'wall_ads', 'bills', 'grime', 'patches']),
}
METRES = {'plaster': 3.0, 'facade': 3.0, 'facade_wide_windows_cream': 6.0, 'facade_wide_boarded_rose': 6.0, 'brick': 3.0, 'block': 3.0, 'concrete': 3.0, 'rooftile': 2.5, 'tar': 2.5,
          'corrugated': 2.5, 'asphalt': 4.0, 'sidewalk': 2.0, 'pavers': 2.0, 'cobbles': 2.0, 'paving': 2.0,
          'wood': 2.0, 'shutter': 2.2, 'paint': 2.5, 'iron': 2.5, 'roller': 2.5, 'rust': 2.5, 'awning': 2.0,
          'canvas': 2.0, 'signs': 6.4, 'posters': 2.8, 'crate': 1.0, 'goods': 2.0, 'graffiti': 6.0,
          'wall_ads': 6.0, 'bills': 4.0, 'grime': 6.0, 'patches': 4.0}
GAME_METRES = {'obj_title_shop_a01': 1.6, 'sign': 1.6, 'wood_aduana_sign_001': 3.0, 'banner-wshop': 1.8,
               'wall_paper@paper_posters_002': 3.0, 'obj_cloth_tent_a01': 3.0, 'obj_misc@tent_004j': 3.0,
               'obj_wood@boxes_001j': 1.5, 'obj_wood@weaponcrates_001': 2.0, 'obj_wood@barrel_01': 1.5,
               'obj_metal_signs': 4.0}
METRICS = ('light', 'sat', 'contrast', 'detail', 'wear', 'repeat', 'texels/m')
SPREAD = {'light': 7.0, 'sat': 0.03, 'contrast': 2.5, 'detail': 0.8, 'wear': 1.5, 'repeat': 4.0, 'texels/m': 10.0}


def _density(game_dir, cache):
    """game texture -> median metres per repeat, by area, in the shipped towns."""
    if os.path.exists(cache):
        with open(cache, 'rb') as f:
            return pickle.load(f)
    import gamemodels as gm
    use = {}
    for town in TOWNS:
        with open(os.path.join(game_dir, 'Data', 'Media.pack', town + '_geom.mesh'), 'rb') as f:
            data = f.read()
        for m in maps.meshes(data):
            at = gm._uv_offset(data, m)
            faces = np.array(gm.triangles(data, m))
            if at is None or not len(faces):
                continue
            raw = np.frombuffer(data, np.uint8, m['nv'] * m['stride'], m['vo']).reshape(m['nv'], m['stride'])
            v = raw[:, :12].copy().view('<f4').astype(float)
            uv = raw[:, at:at + 8].copy().view('<f4').astype(float)
            area = np.linalg.norm(np.cross(v[faces[:, 1]] - v[faces[:, 0]], v[faces[:, 2]] - v[faces[:, 0]]),
                                  axis=1) / 2
            a, b = uv[faces[:, 1]] - uv[faces[:, 0]], uv[faces[:, 2]] - uv[faces[:, 0]]
            ua = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
            sub = np.frombuffer(data, '<u4', len(faces), m['ao'])
            for k, t in enumerate(m['textures']):
                pick = (sub == k) if len(m['textures']) > 1 else slice(None)
                name = t.split('\\')[-1].rsplit('.', 1)[0].lower()
                use.setdefault(name, []).append(np.stack([area[pick], ua[pick]], 1))
    out = {}
    for name, parts in use.items():
        a = np.concatenate(parts)
        a = a[(a[:, 0] > 1e-4) & (a[:, 1] > 1e-8)]
        if len(a):
            rep = np.sqrt(a[:, 1] / a[:, 0])
            order = np.argsort(rep)
            run = np.cumsum(a[order, 0])
            out[name] = float(1.0 / rep[order][np.searchsorted(run, run[-1] / 2)])
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, 'wb') as f:
        pickle.dump(out, f)
    return out


def _blur(a, sigma):
    """Gaussian blur that wraps round, as the texture does."""
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.fftfreq(a.shape[1])[None, :]
    return np.real(np.fft.ifft2(np.fft.fft2(a) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))))


def _rgba(data):
    w, h, px = images.load(data)
    return np.frombuffer(bytes(px), np.uint8).reshape(h, w, 4).astype(float)


def _resize(img, w, h):
    """Area average down, bilinear up, per channel."""
    from PIL import Image
    box = Image.Resampling.BOX if w < img.shape[1] else Image.Resampling.BILINEAR
    return np.stack([np.asarray(Image.fromarray(img[..., k].astype(np.float32), mode='F').resize((w, h), box))
                     for k in range(img.shape[2])], -1).astype(float)


def measure(img, metres):
    """img: h x w x 4 floats; metres: the width one repeat covers."""
    h, w = img.shape[:2]
    nw = max(8, min(1024, int(round(metres * TPM))))
    nh = max(8, int(round(nw * h / w)))
    small = _resize(img, nw, nh)
    rgb, alpha = small[..., :3], small[..., 3] / 255.0
    solid = alpha > 0.5
    if solid.mean() < 0.02:
        solid = np.ones_like(solid)
    lum = rgb @ np.array((0.299, 0.587, 0.114))
    full = np.where(solid, lum, lum[solid].mean())
    hi, lo = rgb.max(-1), rgb.min(-1)
    fine, mid, big = _blur(full, 1.2), _blur(full, 12.0), _blur(full, 7.0)
    big = big - big.mean(0, keepdims=True) - big.mean(1, keepdims=True) + big.mean()   # bands are not repeats
    return {'light': float(lum[solid].mean()), 'sat': float(((hi - lo) / np.maximum(hi, 1))[solid].mean()),
            'contrast': float(lum[solid].std()), 'detail': float(np.abs(full - fine)[solid].mean()),
            'wear': float((fine - mid)[solid].std()), 'repeat': float(big.std() * 10.0 / max(metres, 1.0)),
            'texels/m': float(w / metres)}


def score(ours, refs):
    """Ten per metric inside the game's range (10th to 90th percentile), less a point per SPREAD outside it."""
    out = {}
    for m in METRICS:
        values = [r[m] for r in refs]
        low, high = np.percentile(values, 10), np.percentile(values, 90)
        over, under = ours[m] - high, low - ours[m]
        if m == 'repeat':
            under = 0.0                                   # less visible tiling is never worse
        if m == 'texels/m':
            over = max(0.0, over - 60.0)                  # sharper than the game is harmless up to a point
        out[m] = float(np.clip(10.0 - max(0.0, over, under) / SPREAD[m], 1.0, 10.0))
    worst = sorted(out.values())[:2]
    out['all'] = round(0.4 * float(np.mean(list(out.values()))) + 0.6 * float(np.mean(worst)), 1)
    return out


def _sheet(path, game, ours, before):
    """Each tile covers the same stretch of wall (6 m square), so sizes and tiling can be compared by eye."""
    from PIL import Image, ImageDraw
    cell, span = 300, 6.0

    def tile(img, metres):
        h, w = img.shape[:2]
        tw = max(4, int(round(cell * metres / span)))
        th = max(4, int(round(tw * h / w)))
        one = Image.fromarray(img.astype(np.uint8), 'RGBA').resize((tw, th), Image.Resampling.LANCZOS)
        back = Image.new('RGBA', (cell, cell), (90, 110, 100, 255))
        for y in range(cell - th, -th, -th):
            for x in range(0, cell, tw):
                back.alpha_composite(one.crop((0, max(0, -y), tw, th)), (x, max(0, y)))
        return back.convert('RGB')
    rows = [('GAME', game)] + ([('BEFORE', before)] if before else []) + [('OURS', ours)]
    cols = max(len(r[1]) for r in rows)
    sheet = Image.new('RGB', (cols * (cell + 4), len(rows) * (cell + 18)), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for j, (title, items) in enumerate(rows):
        for i, (name, img, metres) in enumerate(items):
            x, y = i * (cell + 4), j * (cell + 18)
            draw.text((x + 2, y + 3), '%s  %s  (%.1f m)' % (title, name.split('@')[-1], metres), fill=(255, 255, 255))
            sheet.paste(tile(img, metres), (x, y + 18))
    sheet.save(path, quality=90)


def main(argv):
    opt = {}
    for flag in ('--before', '--save', '--family'):
        if flag in argv:
            at = argv.index(flag)
            opt[flag] = argv[at + 1]
            del argv[at:at + 2]
    game_dir, out = argv[0], os.path.abspath(argv[1])
    os.makedirs(out, exist_ok=True)
    game = vfs.Game(game_dir, mods=None)
    metres = _density(game_dir, os.path.join(out, 'game-density.pkl'))

    def game_image(name):
        for p in ('media/%s.dds' % name, 'media/%s.tga' % name):
            if game.has(p):
                return _rgba(game.read(p))
        return None
    wanted = opt.get('--family', ','.join(FAMILIES)).split(',')
    report, lines = {}, ['| family | texture | ' + ' | '.join(METRICS) + ' | score | before |',
                         '|---|---|' + '---|' * (len(METRICS) + 2)]
    for family in wanted:
        refs_wanted, keys = FAMILIES[family]
        refs, shown = [], []
        for name in refs_wanted:
            img = game_image(name)
            if img is None:
                continue
            m = GAME_METRES.get(name) or min(metres.get(name, 3.0), 14.0)
            refs.append(measure(img, m))
            shown.append((name, img, m))
        mine, olds, entries = [], [], {}
        for key in keys:
            if key not in ut.NAMES:
                continue
            tname = ut.NAMES[key]
            img = _rgba(ut.MAKERS[tname]())
            m = METRES.get(key) or METRES[key.split('_')[0]]
            values = measure(img, m)
            entry = {'values': values, 'score': score(values, refs)}
            mine.append((key, img, m))
            if '--save' in opt:
                os.makedirs(opt['--save'], exist_ok=True)
                with open(os.path.join(opt['--save'], key + '.png'), 'wb') as f:
                    f.write(images.png(images.load(ut.MAKERS[tname]())))
            old = os.path.join(opt.get('--before', ''), key + '.png')
            if '--before' in opt and os.path.exists(old):
                with open(old, 'rb') as f:
                    was = _rgba(f.read())
                entry['before'] = {'values': measure(was, m)}
                entry['before']['score'] = score(entry['before']['values'], refs)
                olds.append((key, was, m))
            entries[key] = entry
        span = {m: (float(np.percentile([r[m] for r in refs], 10)), float(np.percentile([r[m] for r in refs], 90)))
                for m in METRICS}
        report[family] = {'game': span, 'ours': entries}
        lines.append('| **%s** | *game range* | %s | | |' % (family, ' | '.join(
            ('%.2f-%.2f' if m == 'sat' else '%.0f-%.0f') % span[m] for m in METRICS)))
        for key, e in entries.items():
            lines.append('| | %s | %s | **%.1f** | %s |' % (key, ' | '.join(
                ('%.2f' if m == 'sat' else '%.0f') % e['values'][m] for m in METRICS), e['score']['all'],
                '%.1f' % e['before']['score']['all'] if 'before' in e else ''))
        _sheet(os.path.join(out, family + '.jpg'), shown, mine, olds)
    total = [e['score']['all'] for f in report.values() for e in f['ours'].values()]
    was = [e['before']['score']['all'] for f in report.values() for e in f['ours'].values() if 'before' in e]
    lines.append('')
    lines.append('Mean score %.2f over %d textures%s.' % (
        np.mean(total), len(total), '; before %.2f over %d' % (np.mean(was), len(was)) if was else ''))
    with open(os.path.join(out, 'scores.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    with open(os.path.join(out, 'scores.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=1)
    print('\n'.join(lines))


if __name__ == '__main__':
    main(sys.argv[1:])
