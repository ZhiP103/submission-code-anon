import numpy as np

NAME = 'Fourier'
PARAM_NAMES = ('a0', 'a1', 'b1', 'a2', 'b2', 'w')
BOUNDS = ([-np.inf, -np.inf, -np.inf, -np.inf, -np.inf, 1e-4],
          [np.inf, np.inf, np.inf, np.inf, np.inf, np.pi / 2.0])


def func(x, a0, a1, b1, a2, b2, w):
    return (a0 + a1 * np.cos(w * x) + b1 * np.sin(w * x)
            + a2 * np.cos(2.0 * w * x) + b2 * np.sin(2.0 * w * x))


def initial(x, y):
    return [float(np.mean(y)), 1.0, 1.0, 1.0, 1.0, 0.1]