import argparse
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

import S0_Common as config
from S0_Common import read_las_xyz


def campaign_height_image(campaign_dir, out_path,
                          cell=config.CHECK_CELL, zmax=config.CHECK_ZMAX):
    names = sorted(n for n in os.listdir(campaign_dir)
                   if n.lower().endswith('_height_data.las'))
    if not names:
        print('no terrain-removed cloud in %s' % campaign_dir)
        return None

    clouds = []
    for name in names:
        clouds.append(read_las_xyz(os.path.join(campaign_dir, name)))
    points = np.vstack(clouds)
    if points.shape[0] == 0:
        print('empty campaign')
        return None

    origin = points[:, :2].min(axis=0)
    index = np.floor((points[:, :2] - origin) / cell).astype(np.int64)
    width = int(index[:, 0].max()) + 1
    height = int(index[:, 1].max()) + 1
    grid = np.full((height, width), np.nan, dtype=np.float64)
    flat = index[:, 1] * width + index[:, 0]
    np.maximum.at(grid.reshape(-1), flat, points[:, 2])

    fig, ax = plt.subplots(figsize=(10, 8), facecolor='white')
    image = ax.imshow(grid, origin='lower', cmap='viridis', vmin=0.0, vmax=zmax)
    bar = fig.colorbar(image, ax=ax, pad=0.02)
    bar.set_label('Height above ground (m)')
    ax.set_xlabel('Grid column')
    ax.set_ylabel('Grid row')
    ax.set_title('%s, cell %.2f m' % (os.path.basename(os.path.normpath(campaign_dir)), cell))
    fig.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=200, facecolor='white')
    plt.close(fig)
    print('written %s' % out_path)
    return out_path


def main():
    parser = argparse.ArgumentParser(description='Visual check of heights (S8)')
    parser.add_argument('--high-dir', default=config.HIGH_DIR)
    parser.add_argument('--out-dir', default=config.CHECK_DIR)
    parser.add_argument('--cell', type=float, default=config.CHECK_CELL)
    parser.add_argument('--zmax', type=float, default=config.CHECK_ZMAX)
    args = parser.parse_args()

    config.ensure_dirs()
    campaigns = sorted(d for d in os.listdir(args.high_dir)
                       if os.path.isdir(os.path.join(args.high_dir, d)))
    for campaign in campaigns:
        campaign_height_image(os.path.join(args.high_dir, campaign),
                              os.path.join(args.out_dir, campaign + '_height_map.png'),
                              args.cell, args.zmax)


if __name__ == '__main__':
    main()
