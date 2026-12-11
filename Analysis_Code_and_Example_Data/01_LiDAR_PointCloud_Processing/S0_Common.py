import os

import numpy as np

try:
    import laspy
except ImportError:
    laspy = None


BASE = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE, 'data')
LAS_DIR = os.path.join(DATA_DIR, 'las')
SHAPE_DIR = os.path.join(DATA_DIR, 'shape')
SHAPE_LN = os.path.join(SHAPE_DIR, 'plots_LN.shp')
SHAPE_NN = os.path.join(SHAPE_DIR, 'plots_NN.shp')
ID_FIELD = 'Id'

WORK_DIR = os.path.join(BASE, 'work')
PLOT_DIR = os.path.join(WORK_DIR, 'plots')
HIGH_DIR = os.path.join(WORK_DIR, 'high_las')
PLANE_DIR = os.path.join(WORK_DIR, 'plane_models')

OUT_DIR = os.path.join(BASE, 'output')
PH_DIR = os.path.join(OUT_DIR, 'plant_height')
TABLE_DIR = os.path.join(OUT_DIR, 'indicator_tables')
CHECK_DIR = os.path.join(OUT_DIR, 'checks')

TARGET_EPSG = 32645
MIN_POINTS = 100
OVERVIEW_SAMPLE = 0.01
OVERVIEW_LIMIT = 200000

POINT_DENSITY = 10000
GROUND_HEIGHT_THR = 0.10

CHM_RES = 0.05
VEG_THR = 0.10
PCT_LO = 95.0
PCT_HI = 100.0
GROUND_CLASS = 2
MIN_GROUND_RATIO = 0.01
CHUNK_POINTS = 500000

VOXEL_COARSE = 0.10
VOXEL_FINE = 0.05
VOXEL_TARGET_DENSITY = 500

MAX_FILE_MB = 10.0
TARGET_FILE_MB = 1.25
FLUSH_ROWS = 10

CHECK_CELL = 0.10
CHECK_ZMAX = 1.20


def ensure_dirs():
    for path in (PLOT_DIR, HIGH_DIR, PLANE_DIR, PH_DIR, TABLE_DIR, CHECK_DIR):
        os.makedirs(path, exist_ok=True)


_PLY_TYPES = {
    'char': 'i1', 'uchar': 'u1', 'int8': 'i1', 'uint8': 'u1',
    'short': 'i2', 'ushort': 'u2', 'int16': 'i2', 'uint16': 'u2',
    'int': 'i4', 'uint': 'u4', 'int32': 'i4', 'uint32': 'u4',
    'float': 'f4', 'float32': 'f4', 'double': 'f8', 'float64': 'f8',
}


def read_ply_xyz(path):
    with open(path, 'rb') as handle:
        header = []
        while True:
            line = handle.readline()
            if not line:
                raise ValueError('unexpected end of PLY header: %s' % path)
            text = line.decode('ascii', 'replace').strip()
            header.append(text)
            if text == 'end_header':
                break

        fmt = 'ascii'
        n_vertex = 0
        props = []
        element = None
        for text in header:
            parts = text.split()
            if not parts:
                continue
            if parts[0] == 'format':
                fmt = parts[1]
            elif parts[0] == 'element':
                element = parts[1]
                if element == 'vertex':
                    n_vertex = int(parts[2])
            elif parts[0] == 'property' and element == 'vertex':
                if parts[1] == 'list':
                    raise ValueError('list property in the vertex element is not supported')
                props.append((parts[2], parts[1]))

        names = [p[0] for p in props]
        for axis in ('x', 'y', 'z'):
            if axis not in names:
                raise ValueError('PLY vertex element has no %s property' % axis)
        order = [names.index(axis) for axis in ('x', 'y', 'z')]

        if fmt == 'ascii':
            data = np.loadtxt(handle, max_rows=n_vertex, ndmin=2)
            return np.asarray(data[:, order], dtype=np.float64)

        if fmt not in ('binary_little_endian', 'binary_big_endian'):
            raise ValueError('unsupported PLY format: %s' % fmt)
        endian = '<' if fmt == 'binary_little_endian' else '>'
        dtype = np.dtype([(name, endian + _PLY_TYPES[kind]) for name, kind in props])
        buffer = handle.read(dtype.itemsize * n_vertex)
        table = np.frombuffer(buffer, dtype=dtype, count=n_vertex)
        return np.column_stack([table['x'], table['y'], table['z']]).astype(np.float64)


def _require_laspy():
    if laspy is None:
        raise ImportError('laspy is required to read or write LAS files, '
                          'install it with: pip install laspy')
    return laspy


def read_las_xyz(path):
    cloud = _require_laspy().read(path)
    return np.column_stack([
        np.asarray(cloud.x, dtype=np.float64),
        np.asarray(cloud.y, dtype=np.float64),
        np.asarray(cloud.z, dtype=np.float64),
    ])


def write_ply_xyz(path, points):
    points = np.asarray(points, dtype=np.float32)
    header = (
        'ply\n'
        'format binary_little_endian 1.0\n'
        'element vertex %d\n'
        'property float x\n'
        'property float y\n'
        'property float z\n'
        'end_header\n' % points.shape[0]
    )
    with open(path, 'wb') as handle:
        handle.write(header.encode('ascii'))
        handle.write(points.astype('<f4').tobytes())


def write_las(path, xyz, values=None):
    xyz = np.asarray(xyz, dtype=np.float64)
    if values is None:
        values = xyz[:, 2]
    cloud = _require_laspy().create(point_format=3, file_version='1.2')
    cloud.x = xyz[:, 0]
    cloud.y = xyz[:, 1]
    cloud.z = np.asarray(values, dtype=np.float64)
    cloud.write(path)


def voxel_index(points, voxel):
    origin = points.min(axis=0)
    return np.floor((points - origin) / voxel).astype(np.int64)


def occupied(points, voxel):
    if points.shape[0] == 0:
        return np.empty((0, 3), dtype=np.int64)
    return np.unique(voxel_index(points, voxel), axis=0)


def filled(points, voxel):
    cells = occupied(points, voxel)
    if cells.shape[0] == 0:
        return cells
    columns, inverse = np.unique(cells[:, :2], axis=0, return_inverse=True)
    top = np.zeros(columns.shape[0], dtype=np.int64)
    np.maximum.at(top, inverse, cells[:, 2])

    counts = top + 1
    total = int(counts.sum())
    starts = np.repeat(np.cumsum(counts) - counts, counts)
    fx = np.repeat(columns[:, 0], counts)
    fy = np.repeat(columns[:, 1], counts)
    fz = np.arange(total, dtype=np.int64) - starts
    return np.column_stack((fx, fy, fz))


def voxel_edge(density=VOXEL_TARGET_DENSITY):
    return float(np.sqrt(1.0 / density))
