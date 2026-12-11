import numpy as np

import S0_Common as base


def surface_area(points, voxel):
    cells = base.filled(points, voxel)
    if cells.shape[0] == 0:
        return 0.0
    nx = int(cells[:, 0].max()) + 1
    ny = int(cells[:, 1].max()) + 1
    nz = int(cells[:, 2].max()) + 1
    key = (cells[:, 2] * ny + cells[:, 1]) * nx + cells[:, 0]
    order = np.argsort(key)
    cells = cells[order]
    keys = key[order]
    fx, fy, fz = cells[:, 0], cells[:, 1], cells[:, 2]

    exposed = 0
    for step, limit, values in ((1, nx, fx), (-1, nx, fx),
                                (nx, ny, fy), (-nx, ny, fy),
                                (nx * ny, nz, fz), (-nx * ny, nz, fz)):
        moved = values + (1 if step > 0 else -1)
        inside = (moved >= 0) & (moved < limit)
        absent = ~np.isin(keys + step, keys)
        exposed += int(np.sum(~inside)) + int(np.sum(inside & absent))
    return float(exposed) * voxel ** 2