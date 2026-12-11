import argparse
import os

import numpy as np
import pandas as pd
from matplotlib.path import Path
from scipy.interpolate import griddata

try:
    import laspy
except ImportError:
    raise ImportError('laspy is required by this module, install it with: '
                      'pip install laspy')

import S0_Common as config
from S1_Segmentation import read_boundaries


def _grid_shape(header, res):
    x0 = float(header.mins[0])
    y0 = float(header.mins[1])
    nx = int(np.ceil((float(header.maxs[0]) - x0) / res)) + 1
    ny = int(np.ceil((float(header.maxs[1]) - y0) / res)) + 1
    return x0, y0, nx, ny


def _accumulate(path, x0, y0, nx, ny, res, mode, ground_only=False,
                chunk=config.CHUNK_POINTS):
    fill = -np.inf if mode == 'max' else np.inf
    grid = np.full((ny, nx), fill, dtype=np.float64)
    count = np.zeros((ny, nx), dtype=np.int64)
    ground_seen = 0
    total_seen = 0

    with laspy.open(path) as reader:
        for points in reader.chunk_iterator(chunk):
            x = np.asarray(points.x, dtype=np.float64)
            y = np.asarray(points.y, dtype=np.float64)
            z = np.asarray(points.z, dtype=np.float64)
            if z.size == 0:
                continue
            total_seen += z.size

            if ground_only:
                try:
                    keep = np.asarray(points.classification) == config.GROUND_CLASS
                except Exception:
                    keep = np.zeros(z.size, dtype=bool)
                if not np.any(keep):
                    continue
                ground_seen += int(keep.sum())
                x, y, z = x[keep], y[keep], z[keep]

            ix = np.floor((x - x0) / res).astype(np.int64)
            iy = np.floor((y - y0) / res).astype(np.int64)
            valid = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
            if not np.any(valid):
                continue
            ix, iy, z = ix[valid], iy[valid], z[valid]
            if mode == 'max':
                np.maximum.at(grid, (iy, ix), z)
            else:
                np.minimum.at(grid, (iy, ix), z)
            np.add.at(count, (iy, ix), 1)

    return grid, count, ground_seen, total_seen


def _ground_from_cells(path, grid_min, x0, y0, nx, ny, res,
                       z_tol=0.05, max_points=300000, seed=42):
    picked = []
    with laspy.open(path) as reader:
        for points in reader.chunk_iterator(config.CHUNK_POINTS):
            x = np.asarray(points.x, dtype=np.float64)
            y = np.asarray(points.y, dtype=np.float64)
            z = np.asarray(points.z, dtype=np.float64)
            if z.size == 0:
                continue
            ix = np.floor((x - x0) / res).astype(np.int64)
            iy = np.floor((y - y0) / res).astype(np.int64)
            valid = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
            if not np.any(valid):
                continue
            ix, iy, x, y, z = ix[valid], iy[valid], x[valid], y[valid], z[valid]
            lowest = grid_min[iy, ix]
            keep = np.isfinite(lowest) & (z <= lowest + z_tol)
            if np.any(keep):
                picked.append(np.column_stack((x[keep], y[keep], z[keep])))
    if not picked:
        return np.empty((0, 3))
    cloud = np.vstack(picked)
    if cloud.shape[0] > max_points:
        rng = np.random.default_rng(seed)
        cloud = cloud[rng.choice(cloud.shape[0], size=max_points, replace=False)]
    return cloud


def _normal_filter(points, k_nn=16, angle_thr_deg=15.0):
    from sklearn.neighbors import NearestNeighbors

    if points.shape[0] < max(k_nn, 3):
        return points
    model = NearestNeighbors(n_neighbors=min(k_nn, points.shape[0]))
    model.fit(points[:, :2])
    index = model.kneighbors(points[:, :2], return_distance=False)
    keep = []
    for i, neighbours in enumerate(index):
        values, vectors = np.linalg.eigh(np.cov(points[neighbours].T))
        normal = vectors[:, 0]
        angle = np.degrees(np.arccos(np.clip(abs(normal[2]), 0.0, 1.0)))
        if angle <= angle_thr_deg:
            keep.append(i)
    return points[np.asarray(keep, dtype=int)]


def _rasterise_ground(points, x0, y0, nx, ny, res):
    grid = np.full((ny, nx), np.inf, dtype=np.float64)
    if points.size == 0:
        return grid
    ix = np.floor((points[:, 0] - x0) / res).astype(np.int64)
    iy = np.floor((points[:, 1] - y0) / res).astype(np.int64)
    valid = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
    if not np.any(valid):
        return grid
    np.minimum.at(grid, (iy[valid], ix[valid]), points[valid, 2])
    return grid


def _fill_gaps(grid, valid):
    out = grid.copy()
    if valid.sum() == 0:
        raise ValueError('the grid holds no valid cell')
    unknown = ~valid
    if not np.any(unknown):
        return out

    ny, nx = grid.shape
    yy, xx = np.mgrid[0:ny, 0:nx]
    known_points = np.column_stack((yy[valid], xx[valid]))
    known_values = grid[valid]
    query = np.column_stack((yy[unknown], xx[unknown]))

    interpolated = griddata(known_points, known_values, query, method='linear')
    filled = out[unknown]
    filled[:] = interpolated
    missing = np.isnan(filled)
    if np.any(missing):
        nearest = griddata(known_points, known_values, query, method='nearest')
        filled[missing] = nearest[missing]
    out[unknown] = filled
    return out


def build_chm(path, res=config.CHM_RES):
    with laspy.open(path) as reader:
        x0, y0, nx, ny = _grid_shape(reader.header, res)

    dtm, ground_count, ground_seen, total_seen = _accumulate(
        path, x0, y0, nx, ny, res, 'min', ground_only=True)
    ratio = float(ground_seen) / total_seen if total_seen else 0.0

    if ground_seen == 0 or ratio < config.MIN_GROUND_RATIO:
        print('  classified ground points %.3f%%, using cell minima instead'
              % (ratio * 100.0))
        cell_min, _, _, _ = _accumulate(path, x0, y0, nx, ny, res, 'min')
        candidates = _ground_from_cells(path, cell_min, x0, y0, nx, ny, res)
        candidates = _normal_filter(candidates)
        dtm = _rasterise_ground(candidates, x0, y0, nx, ny, res)
        valid = np.isfinite(dtm)
    else:
        valid = ground_count > 0

    dtm = _fill_gaps(dtm, valid)

    dsm, all_count, _, _ = _accumulate(path, x0, y0, nx, ny, res, 'max')
    dsm = _fill_gaps(dsm, all_count > 0)

    chm = dsm - dtm
    chm[chm < 0] = 0.0
    print('  grid %d x %d at %.2f m, CHM max %.3f m' % (ny, nx, res, np.nanmax(chm)))
    return chm, {'x0': x0, 'y0': y0, 'nx': nx, 'ny': ny, 'res': res}


def plot_height(chm, meta, rings):
    x0, y0 = meta['x0'], meta['y0']
    nx, ny, res = meta['nx'], meta['ny'], meta['res']
    ring = np.asarray(rings[0])

    ix0 = max(0, int(np.floor((ring[:, 0].min() - x0) / res)) - 1)
    ix1 = min(nx - 1, int(np.ceil((ring[:, 0].max() - x0) / res)) + 1)
    iy0 = max(0, int(np.floor((ring[:, 1].min() - y0) / res)) - 1)
    iy1 = min(ny - 1, int(np.ceil((ring[:, 1].max() - y0) / res)) + 1)
    if ix1 < ix0 or iy1 < iy0:
        return None

    block = chm[iy0:iy1 + 1, ix0:ix1 + 1]
    yy, xx = np.mgrid[iy0:iy1 + 1, ix0:ix1 + 1]
    centres = np.column_stack((x0 + (xx.ravel() + 0.5) * res,
                               y0 + (yy.ravel() + 0.5) * res))
    inside = Path(ring, closed=True).contains_points(centres)
    values = block.ravel()[inside]
    values = values[~np.isnan(values)]

    vegetation = values[values > config.VEG_THR]
    if vegetation.size == 0:
        return {'PH': np.nan, 'n_vegetation': 0, 'p95': np.nan,
                'max_chm': np.nan, 'n_cells': int(values.size)}

    low = np.percentile(vegetation, config.PCT_LO)
    high = np.percentile(vegetation, config.PCT_HI)
    band = vegetation[(vegetation >= low) & (vegetation <= high)]
    return {'PH': float(np.mean(band)),
            'n_vegetation': int(vegetation.size),
            'p95': float(low),
            'max_chm': float(vegetation.max()),
            'n_cells': int(values.size)}


def extract_campaign(las_path, boundary_sets, res=config.CHM_RES,
                     id_field=config.ID_FIELD):
    chm, meta = build_chm(las_path, res)
    rows = []
    for prefix, shp_path in boundary_sets:
        if not shp_path or not os.path.exists(shp_path):
            print('[skip] boundary file not found: %s' % shp_path)
            continue
        for pid, tag, rings in read_boundaries(shp_path, id_field=id_field):
            stats = plot_height(chm, meta, rings)
            if stats is None:
                continue
            rows.append(dict(Id='%s_%s%s' % (prefix, pid, tag), **stats))
    table = pd.DataFrame(rows)
    if not table.empty:
        print('  %d plots, %d with a valid height' % (len(table), table['PH'].notna().sum()))
    return table


def load_height_table(csv_path):
    if not os.path.exists(csv_path):
        return {}
    table = pd.read_csv(csv_path)
    if 'Id' not in table.columns or 'PH' not in table.columns:
        return {}
    return {str(row['Id']): float(row['PH']) for _, row in table.iterrows()
            if pd.notna(row['PH'])}


def height_from_filename(name, table):
    stem = os.path.basename(name)
    for suffix in ('_height_data.las', '_height_data_reduced.las', '.las'):
        if stem.lower().endswith(suffix):
            stem = stem[:len(stem) - len(suffix)]
            break
    parts = stem.split('_')
    if len(parts) >= 2:
        key = '%s_%s' % (parts[0].upper(), parts[1])
        if key in table:
            return table[key]
    return table.get(stem, np.nan)


def main():
    parser = argparse.ArgumentParser(description='Plant height from the CHM (S2)')
    parser.add_argument('--las-dir', default=config.LAS_DIR)
    parser.add_argument('--shape-ln', default=config.SHAPE_LN)
    parser.add_argument('--shape-nn', default=config.SHAPE_NN)
    parser.add_argument('--out-dir', default=config.PH_DIR)
    parser.add_argument('--res', type=float, default=config.CHM_RES)
    args = parser.parse_args()

    config.ensure_dirs()
    boundary_sets = [('LN', args.shape_ln), ('NN', args.shape_nn)]
    names = sorted(n for n in os.listdir(args.las_dir)
                   if n.lower().endswith(('.las', '.laz')))
    if not names:
        print('no LAS file in %s' % args.las_dir)
        return

    for name in names:
        print('=' * 60)
        print('campaign: %s' % name)
        table = extract_campaign(os.path.join(args.las_dir, name), boundary_sets, args.res)
        if table.empty:
            continue
        out_csv = os.path.join(args.out_dir, os.path.splitext(name)[0] + '.csv')
        table.to_csv(out_csv, index=False, encoding='utf-8-sig')
        print('  written %s' % out_csv)


if __name__ == '__main__':
    main()
