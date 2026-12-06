import numpy as np

NAME = 'Weibull'
PARAM_NAMES = ('K', 'lambda', 'k')
BOUNDS = ([1e-6, 1e-6, 1e-3], [np.inf, np.inf, np.inf])


def func(x, K, lam, k):
    return K * (1.0 - np.exp(-((x / lam) ** k)))


def initial(x, y):
    return [float(np.max(y) * 1.05), float(np.median(x)), 2.0]