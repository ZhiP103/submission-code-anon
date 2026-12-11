import argparse
import os

import S0_Common as config
import S8_Indicator_Summary as indicator_summary
import S3_PH_CHM as plant_height_chm
import S1_Segmentation as plot_segmentation
import S2_Terrain_Normalization as terrain_normalization
import S9_Visual_Check as visual_check


def main():
    parser = argparse.ArgumentParser(description='Point cloud pipeline')
    parser.add_argument('--skip-segmentation', action='store_true',
                        help='reuse the plot clouds already in work/plots')
    parser.add_argument('--las-dir', default=config.LAS_DIR)
    parser.add_argument('--shape-ln', default=config.SHAPE_LN)
    parser.add_argument('--shape-nn', default=config.SHAPE_NN)
    args = parser.parse_args()

    config.ensure_dirs()

    campaigns = sorted(d for d in os.listdir(config.PLOT_DIR)
                       if os.path.isdir(os.path.join(config.PLOT_DIR, d))) \
        if os.path.isdir(config.PLOT_DIR) else []

    if args.skip_segmentation:
        if not campaigns:
            print('no campaign folder in %s' % config.PLOT_DIR)
            return
        print('segmentation skipped, %d campaign folders reused' % len(campaigns))
    else:
        print('=' * 70)
        print('step 1/5  segmentation')
        boundary_sets = [('LN', args.shape_ln), ('NN', args.shape_nn)]
        names = sorted(n for n in os.listdir(args.las_dir)
                       if n.lower().endswith(('.las', '.laz')))
        if not names:
            print('no LAS file in %s' % args.las_dir)
            return
        for name in names:
            plot_segmentation.segment_campaign(os.path.join(args.las_dir, name),
                                               boundary_sets, config.PLOT_DIR)
        campaigns = sorted(d for d in os.listdir(config.PLOT_DIR)
                           if os.path.isdir(os.path.join(config.PLOT_DIR, d)))

    print('=' * 70)
    print('step 2/5  terrain normalisation')
    for campaign in campaigns:
        terrain_normalization.normalise_campaign(
            os.path.join(config.PLOT_DIR, campaign))

    print('=' * 70)
    print('step 3/5  plant height')
    boundary_sets = [('LN', args.shape_ln), ('NN', args.shape_nn)]
    names = sorted(n for n in os.listdir(args.las_dir)
                   if n.lower().endswith(('.las', '.laz'))) if os.path.isdir(args.las_dir) else []
    if names:
        for name in names:
            table = plant_height_chm.extract_campaign(os.path.join(args.las_dir, name),
                                                      boundary_sets)
            if not table.empty:
                table.to_csv(os.path.join(config.PH_DIR,
                                          os.path.splitext(name)[0] + '.csv'),
                             index=False, encoding='utf-8-sig')
    else:
        print('no full-field LAS, the plant height column will stay empty')

    print('=' * 70)
    print('step 4/5  indicator summary')
    for campaign in campaigns:
        ph_table = plant_height_chm.load_height_table(
            os.path.join(config.PH_DIR, campaign + '.csv'))
        indicator_summary.summarise_campaign(
            os.path.join(config.HIGH_DIR, campaign), ph_table,
            os.path.join(config.TABLE_DIR, campaign + '.csv'))

    print('=' * 70)
    print('step 5/5  visual check')
    for campaign in campaigns:
        visual_check.campaign_height_image(
            os.path.join(config.HIGH_DIR, campaign),
            os.path.join(config.CHECK_DIR, campaign + '_height_map.png'))

    print('=' * 70)
    print('done, results in %s' % config.OUT_DIR)


if __name__ == '__main__':
    main()
