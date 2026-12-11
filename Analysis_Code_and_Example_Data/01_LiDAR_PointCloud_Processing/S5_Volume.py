import S0_Common as base


def volume(points, voxel):
    cells = base.filled(points, voxel)
    return float(cells.shape[0]) * voxel ** 3