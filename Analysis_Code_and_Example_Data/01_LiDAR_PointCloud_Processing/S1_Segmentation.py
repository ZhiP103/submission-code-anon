import argparse
import json
import os
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.path import Path

import S0_Common as config
from S0_Common import read_las_xyz, write_ply_xyz

_ILLEGAL = re.compile(r'[\\/:*?"<>|]+')


def sanitize(text):
    text = _ILLEGAL.sub('_', str(text).strip())
    return text if text else 'unnamed'


def _polygon_parts(geometry):
    kind = geometry.get('type')
    coords = geometry.get('coordinates') or []
    if kind == 'Polygon':
        rings = [[(float(p[0]), float(p[1])) for p in ring] for ring in coords]
        return [(rings, '')] if rings and len(rings[0]) >= 3 else []
    if kind == 'MultiPolygon':
        out = []
        for k, poly in enumerate(coords, start=1):
            rings = [[(float(p[0]), float(p[1])) for p in ring] for ring in poly]
            if rings and len(rings[0]) >= 3:
                out.append((rings, '_%d' % k))
        return out
    return []


def _read_geojson(path, id_field):
    with open(path, 'r', encoding='utf-8') as handle:
        data = json.load(handle)
    out = []
    features = data.get('features') or []
    for index, feature in enumerate(features):
        props = feature.get('properties') or {}
        value = props.get(id_field)
        pid = sanitize(value if value is not None else 'FID_%d' % index)
        for rings, tag in _polygon_parts(feature.get('geometry') or {}):
            out.append((pid, tag, rings))
    return out


def _read_shapefile(path, id_field):
    try:
        import fiona
    except ImportError:
        fiona = None

    out = []
    if fiona is not None:
        with fiona.open(path) as source:
            for index, feature in enumerate(source):
                value = feature['properties'].get(id_field)
                pid = sanitize(value if value is not None else 'FID_%d' % index)
                for rings, tag in _polygon_parts(feature['geometry']):
                    out.append((pid, tag, rings))
        return out

    import shapefile

    reader = shapefile.Reader(path)
    names = [f[0] for f in reader.fields[1:]]
    for index, shape in enumerate(reader.shapes()):
        record = reader.record(index)
        value = record[names.index(id_field)] if id_field in names else None
        pid = sanitize(value if value is not None else 'FID_%d' % index)
        points = [(float(x), float(y)) for x, y in shape.points]
        parts = list(shape.parts) + [len(points)]
        rings = [points[parts[k]:parts[k + 1]] for k in range(len(parts) - 1)]
        rings = [ring for ring in rings if len(ring) >= 3]
        if rings:
            out.append((pid, '', rings))
    return out


def read_boundaries(path, id_field=config.ID_FIELD):
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.geojson', '.json'):
        return _read_geojson(path, id_field)
    return _read_shapefile(path, id_field)


def points_in_rings(points, rings):
    if points.size == 0:
        return points[:0]
    xs = np.array([p[0] for p in rings[0]])
    ys = np.array([p[1] for p in rings[0]])
    inside = ((points[:, 0] >= xs.min()) & (points[:, 0] <= xs.max())
              & (points[:, 1] >= ys.min()) & (points[:, 1] <= ys.max()))
    if not np.any(inside):
        return points[:0]
    index = np.flatnonzero(inside)
    candidate = points[index]

    mask = Path(rings[0], closed=True).contains_points(candidate[:, :2])
    index = index[mask]
    candidate = points[index]
    for hole in rings[1:]:
        if candidate.size == 0:
            break
        hole_mask = Path(hole, closed=True).contains_points(candidate[:, :2])
        index = index[~hole_mask]
        candidate = points[index]
    return points[index]


def plot_overlay(points, boundaries, out_path, sample=config.OVERVIEW_SAMPLE):
    draw = points
    if points.shape[0] > config.OVERVIEW_LIMIT:
        keep = max(1, int(points.shape[0] * sample))
        rng = np.random.default_rng(42)
        draw = points[rng.choice(points.shape[0], size=keep, replace=False)]

    fig, ax = plt.subplots(figsize=(12, 12), facecolor='white')
    ax.scatter(draw[:, 0], draw[:, 1], s=0.1, color='0.55', linewidths=0)
    colors = plt.get_cmap('tab10')
    for i, (pid, tag, rings) in enumerate(boundaries):
        ring = np.asarray(rings[0])
        ax.plot(ring[:, 0], ring[:, 1], linewidth=0.8, color=colors(i % 10))
        ax.text(ring[:, 0].mean(), ring[:, 1].mean(), pid, fontsize=5,
                color='black', ha='center', va='center')
    margin = 10.0
    ax.set_xlim(points[:, 0].min() - margin, points[:, 0].max() + margin)
    ax.set_ylim(points[:, 1].min() - margin, points[:, 1].max() + margin)
    ax.set_aspect('equal')
    ax.set_xlabel('X coordinate (m)')
    ax.set_ylabel('Y coordinate (m)')
    ax.set_title(os.path.basename(out_path))
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, facecolor='white')
    plt.close(fig)


def segment_campaign(las_path, boundary_sets, out_dir, id_field=config.ID_FIELD,
                     min_points=config.MIN_POINTS):
    points = read_las_xyz(las_path)
    stem = os.path.splitext(os.path.basename(las_path))[0]
    campaign = os.path.join(out_dir, stem)
    os.makedirs(campaign, exist_ok=True)
    written = 0

    for prefix, shp_path in boundary_sets:
        if not shp_path or not os.path.exists(shp_path):
            print('[skip] boundary file not found: %s' % shp_path)
            continue
        boundaries = read_boundaries(shp_path, id_field=id_field)
        if not boundaries:
            print('[skip] no polygon in %s' % shp_path)
            continue

        print('[%s] %d polygons in %s' % (prefix, len(boundaries), os.path.basename(shp_path)))
        plot_overlay(points, boundaries,
                     os.path.join(campaign, 'overview_%s.png' % prefix))

        for pid, tag, rings in boundaries:
            subset = points_in_rings(points, rings)
            if subset.shape[0] < min_points:
                print('  [skip] %s%s: %d points' % (pid, tag, subset.shape[0]))
                continue
            name = '%s_%s%s.ply' % (prefix, pid, tag)
            write_ply_xyz(os.path.join(campaign, name), subset)
            written += 1
            print('  [ok] %s: %d points' % (name, subset.shape[0]))

    return written


def main():
    parser = argparse.ArgumentParser(description='Plot-wise segmentation (S1)')
    parser.add_argument('--las-dir', default=config.LAS_DIR)
    parser.add_argument('--shape-ln', default=config.SHAPE_LN)
    parser.add_argument('--shape-nn', default=config.SHAPE_NN)
    parser.add_argument('--out-dir', default=config.PLOT_DIR)
    parser.add_argument('--id-field', default=config.ID_FIELD)
    args = parser.parse_args()

    config.ensure_dirs()
    boundary_sets = [('LN', args.shape_ln), ('NN', args.shape_nn)]
    names = sorted(n for n in os.listdir(args.las_dir)
                   if n.lower().endswith(('.las', '.laz')))
    if not names:
        print('no LAS file in %s' % args.las_dir)
        return

    total = 0
    for name in names:
        print('=' * 60)
        print('campaign: %s' % name)
        total += segment_campaign(os.path.join(args.las_dir, name),
                                 boundary_sets, args.out_dir, args.id_field)
    print('plots written: %d' % total)


if __name__ == '__main__':
    main()
