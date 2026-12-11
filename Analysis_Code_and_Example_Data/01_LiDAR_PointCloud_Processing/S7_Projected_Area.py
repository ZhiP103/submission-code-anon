import numpy as np

import S0_Common as base


def projected_area(points, voxel):
    cells = base.filled(points, voxel)
    if cells.shape[0] == 0:
        return 0.0
    columns = np.unique(cells[:, :2], axis=0)
    return float(columns.shape[0]) * voxel ** 2