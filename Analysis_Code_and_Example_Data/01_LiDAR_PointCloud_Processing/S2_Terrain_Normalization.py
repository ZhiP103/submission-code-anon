import argparse
import math
import os
import pickle

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from sklearn.linear_model import LinearRegression, RANSACRegressor
from sklearn.neighbors import NearestNeighbors

import S0_Common as config
from S0_Common import read_ply_xyz, write_las


def grid_min_candidates(points, cell, k):
    if points.size == 0:
        return points
    origin = points[:, :2].min(axis=0)
    index = np.floor((points[:, :2] - origin) / cell).astype(np.int64)
    key = index[:, 0] * 1000003 + index[:, 1]
    order = np.lexsort((points[:, 2], key))

    keep = []
    start = 0
    while start < order.size:
        end = start + 1
        while end < order.size and key[order[end]] == key[order[start]]:
            end += 1
        take = order[start:min(end, start + k)]
        keep.append(take)
        start = end
    return points[np.concatenate(keep)]


def normal_filter(points, k_nn=24, angle_thr_deg=10.0):
    if points.shape[0] < max(k_nn, 3):
        return points
    model = NearestNeighbors(n_neighbors=min(k_nn, points.shape[0]))
    model.fit(points[:, :2])
    index = model.kneighbors(points[:, :2], return_distance=False)

    keep = []
    for i, neighbours in enumerate(index):
        patch = points[neighbours]
        values, vectors = np.linalg.eigh(np.cov(patch.T))
        normal = vectors[:, 0]
        angle = math.degrees(math.acos(min(abs(normal[2]), 1.0)))
        if angle <= angle_thr_deg:
            keep.append(i)
    if not keep:
        return points
    return points[np.asarray(keep, dtype=int)]


def fit_ground_plane(points, residual_thr=0.05, max_trials=200):
    if points.shape[0] < 3:
        raise ValueError('at least three ground candidates are needed')
    x = points[:, :2]
    y = points[:, 2]
    min_samples = max(3, min(points.shape[0], int(0.1 * points.shape[0])))
    base = LinearRegression()
    try:
        ransac = RANSACRegressor(estimator=base, residual_threshold=residual_thr,
                                 max_trials=max_trials, min_samples=min_samples,
                                 random_state=10)
    except TypeError:
        ransac = RANSACRegressor(base_estimator=base, residual_threshold=residual_thr,
                                 max_trials=max_trials, min_samples=min_samples,
                                 random_state=10)
    try:
        ransac.fit(x, y)
        a, b = ransac.estimator_.coef_
        c = ransac.estimator_.intercept_
    except Exception as exc:
        print('  [warn] robust fit failed (%s), using ordinary least squares' % exc)
        least = LinearRegression().fit(x, y)
        a, b = least.coef_
        c = least.intercept_
    tilt = math.degrees(math.atan(math.sqrt(a * a + b * b)))
    print('  plane: a=%.6f b=%.6f c=%.3f tilt=%.3f deg' % (a, b, c, tilt))
    return (float(a), float(b), float(c))


def heights_above_plane(points, plane):
    a, b, c = plane
    surface = a * points[:, 0] + b * points[:, 1] + c
    return points[:, 2] - surface


def plot_classification(points, heights, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ground = heights < config.GROUND_HEIGHT_THR
    fig, ax = plt.subplots(figsize=(8, 6), facecolor='white')
    ax.scatter(points[ground, 0], points[ground, 1], s=1, c='#1F77B4', linewidths=0)
    ax.scatter(points[~ground, 0], points[~ground, 1], s=1, c='#2CA02C', linewidths=0)
    ax.set_aspect('equal')
    ax.set_xlabel('X coordinate (m)')
    ax.set_ylabel('Y coordinate (m)')
    ax.set_title('ground %d / %d points' % (int(ground.sum()), ground.size))
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor='white')
    plt.close(fig)


def parameters_for_density(density):
    if density >= 8000:
        cell, k_lowest, k_nn, angle = 0.20, 3, 24, 10
    elif density >= 3000:
        cell, k_lowest, k_nn, angle = 0.25, 2, 16, 15
    else:
        cell, k_lowest, k_nn, angle = 0.30, 2, 16, 15
    return cell, k_lowest, k_nn, angle


def normalise_plot(ply_path, out_las, cache_path=None, density=config.POINT_DENSITY,
                   with_class_image=True):
    points = read_ply_xyz(ply_path)
    if points.shape[0] == 0:
        print('  [skip] empty cloud: %s' % os.path.basename(ply_path))
        return False

    plane = None
    if cache_path and os.path.exists(cache_path):
        with open(cache_path, 'rb') as handle:
            plane = pickle.load(handle)

    if plane is None:
        cell, k_lowest, k_nn, angle = parameters_for_density(density)
        candidates = grid_min_candidates(points, cell, k_lowest)
        ground = normal_filter(candidates, k_nn, angle)
        print('  candidates %d -> ground %d' % (candidates.shape[0], ground.shape[0]))
        if ground.shape[0] < 3:
            print('  [skip] too few ground candidates')
            return False
        plane = fit_ground_plane(ground)
        if cache_path:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, 'wb') as handle:
                pickle.dump(plane, handle)

    heights = heights_above_plane(points, plane)
    os.makedirs(os.path.dirname(out_las), exist_ok=True)
    write_las(out_las, points, heights)

    if with_class_image:
        stem = os.path.splitext(os.path.basename(out_las))[0]
        stem = stem.replace('_height_data', '_class')
        plot_classification(points, heights,
                            os.path.join(os.path.dirname(out_las), stem + '.png'))
    return True


def normalise_campaign(campaign_dir, out_root=config.HIGH_DIR,
                       plane_dir=config.PLANE_DIR, density=config.POINT_DENSITY):
    campaign = os.path.basename(os.path.normpath(campaign_dir))
    out_dir = os.path.join(out_root, campaign)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(plane_dir, exist_ok=True)

    names = sorted(n for n in os.listdir(campaign_dir) if n.lower().endswith('.ply'))
    if not names:
        print('no PLY file in %s' % campaign_dir)
        return 0, 0

    done = 0
    for name in names:
        stem = os.path.splitext(name)[0]
        print(' [%d/%d] %s' % (names.index(name) + 1, len(names), name))
        ok = normalise_plot(os.path.join(campaign_dir, name),
                            os.path.join(out_dir, '%s_height_data.las' % stem),
                            os.path.join(plane_dir, '%s_plane.pkl' % stem),
                            density)
        done += int(ok)
    print('campaign %s: %d of %d plots normalised' % (campaign, done, len(names)))
    return done, len(names)


def main():
    parser = argparse.ArgumentParser(description='Terrain normalisation')
    parser.add_argument('--plot-dir', default=config.PLOT_DIR)
    parser.add_argument('--out-dir', default=config.HIGH_DIR)
    parser.add_argument('--plane-dir', default=config.PLANE_DIR)
    parser.add_argument('--density', type=float, default=config.POINT_DENSITY)
    args = parser.parse_args()

    config.ensure_dirs()
    campaigns = sorted(d for d in os.listdir(args.plot_dir)
                       if os.path.isdir(os.path.join(args.plot_dir, d)))
    if not campaigns:
        print('no campaign folder in %s' % args.plot_dir)
        return
    for campaign in campaigns:
        print('=' * 60)
        print('campaign: %s' % campaign)
        normalise_campaign(os.path.join(args.plot_dir, campaign),
                           args.out_dir, args.plane_dir, args.density)


if __name__ == '__main__':
    main()
