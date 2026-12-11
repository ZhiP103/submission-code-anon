import argparse
import csv
import os

import numpy as np

try:
    import laspy
except ImportError:
    raise ImportError('laspy is required by this module, install it with: '
                      'pip install laspy')

import S0_Common as config
import S0_Common as base
import S3_PH_CHM as plant_height_chm
import S4_Porosity as porosity_model
import S5_Volume as volume_model
import S6_Surface_Area as surface_model
import S7_Projected_Area as projected_model
from S0_Common import read_las_xyz

HEADER = ['file', 'n_points', 'plant_height', 'porosity', 'volume',
          'surface_area', 'projected_area']


def _point_count(path):
    with laspy.open(path) as reader:
        return int(reader.header.point_count)


def subsample(path, max_mb=config.MAX_FILE_MB, target_mb=config.TARGET_FILE_MB,
              seed=0):
    size_mb = os.path.getsize(path) / (1024.0 * 1024.0)
    if size_mb <= max_mb:
        return path

    cloud = laspy.read(path)
    total = len(cloud.points)
    keep = int(total * target_mb / size_mb)
    if keep <= 0:
        return path

    rng = np.random.default_rng(seed)
    index = np.sort(rng.choice(total, size=keep, replace=False))
    reduced = laspy.create(point_format=cloud.point_format,
                           file_version=cloud.header.version)
    reduced.x = np.asarray(cloud.x, dtype=np.float64)[index]
    reduced.y = np.asarray(cloud.y, dtype=np.float64)[index]
    reduced.z = np.asarray(cloud.z, dtype=np.float64)[index]

    out = path[:-4] + '_reduced.las'
    reduced.write(out)
    print('  subsampled %d -> %d points' % (total, keep))
    return out


def summarise_campaign(campaign_dir, ph_table, out_csv,
                       flush_rows=config.FLUSH_ROWS):
    names = sorted(n for n in os.listdir(campaign_dir)
                   if n.lower().endswith('_height_data.las'))
    if not names:
        print('no terrain-removed cloud in %s' % campaign_dir)
        return 0

    rows = []
    written = 0
    with open(out_csv, 'w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()

        for i, name in enumerate(names, start=1):
            path = os.path.join(campaign_dir, name)
            print(' [%d/%d] %s' % (i, len(names), name))
            path = subsample(path)

            try:
                count = _point_count(path)
            except Exception as exc:
                print('  [skip] header not readable: %s' % exc)
                continue
            if count == 0:
                print('  [skip] empty cloud')
                continue

            points = read_las_xyz(path)
            if points.shape[0] == 0:
                continue
            voxel = base.voxel_edge()
            metrics = {
                'porosity': porosity_model.porosity(points),
                'volume': volume_model.volume(points, voxel),
                'surface_area': surface_model.surface_area(points, voxel),
                'projected_area': projected_model.projected_area(points, voxel),
            }

            rows.append({
                'file': name,
                'n_points': count,
                'plant_height': plant_height_chm.height_from_filename(name, ph_table),
                'porosity': metrics['porosity'],
                'volume': metrics['volume'],
                'surface_area': metrics['surface_area'],
                'projected_area': metrics['projected_area'],
            })
            written += 1

            if len(rows) >= flush_rows:
                writer.writerows(rows)
                rows.clear()

        if rows:
            writer.writerows(rows)
    return written


def main():
    parser = argparse.ArgumentParser(description='Indicator summary (S7)')
    parser.add_argument('--high-dir', default=config.HIGH_DIR)
    parser.add_argument('--ph-dir', default=config.PH_DIR)
    parser.add_argument('--out-dir', default=config.TABLE_DIR)
    parser.add_argument('--flush', type=int, default=config.FLUSH_ROWS)
    args = parser.parse_args()

    config.ensure_dirs()
    campaigns = sorted(d for d in os.listdir(args.high_dir)
                       if os.path.isdir(os.path.join(args.high_dir, d)))
    if not campaigns:
        print('no campaign folder in %s' % args.high_dir)
        return

    for campaign in campaigns:
        print('=' * 60)
        print('campaign: %s' % campaign)
        ph_table = plant_height_chm.load_height_table(
            os.path.join(args.ph_dir, campaign + '.csv'))
        if not ph_table:
            print('  [warn] no height table, the plant height column stays empty')
        out_csv = os.path.join(args.out_dir, campaign + '.csv')
        count = summarise_campaign(os.path.join(args.high_dir, campaign),
                                   ph_table, out_csv, args.flush)
        print('  %d plots written to %s' % (count, out_csv))


if __name__ == '__main__':
    main()
