import numpy as np

NAME = 'Gaussian'
PARAM_NAMES = ('a', 'b', 'c')
BOUNDS = ([0.0, 0.0, 1e-3], [np.inf, np.inf, np.inf])


def func(x, a, b, c):
    return a * np.exp(-((x - b) ** 2) / (2.0 * c ** 2))


def initial(x, y):
    return [float(np.max(y)), float(x[int(np.argmax(y))]),
            float((np.max(x) - np.min(x)) / 4.0)]


def analytic(params):
    a, b, c = [float(v) for v in params]
    return {
        'A_max_rate_time': b - c,
        'B_value_at_max_rate': a * np.exp(-0.5),
        'C_max_rate': a / (c * np.sqrt(np.e)),
        'D_peak_time': b,
        'E_peak_value': a,
    }