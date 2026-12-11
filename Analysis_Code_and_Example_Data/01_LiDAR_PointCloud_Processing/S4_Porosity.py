import numpy as np

import S0_Common as config
import S0_Common as base


def porosity(points, coarse=config.VOXEL_COARSE, fine=config.VOXEL_FINE):
    volume_coarse = base.occupied(points, coarse).shape[0] * coarse ** 3
    volume_fine = base.occupied(points, fine).shape[0] * fine ** 3
    if volume_coarse <= 0:
        return np.nan
    return float(1.0 - volume_fine / volume_coarse)