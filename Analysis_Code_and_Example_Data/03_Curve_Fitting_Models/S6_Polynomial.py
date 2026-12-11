import numpy as np

NAME = 'Polynomial'
PARAM_NAMES = ('a', 'b', 'c')
BOUNDS = ([-np.inf, -np.inf, -np.inf], [np.inf, np.inf, np.inf])


def func(x, a, b, c):
    return a * x ** 2 + b * x + c


def initial(x, y):
    a, b, c = np.polyfit(x, y, 2)
    return [float(a), float(b), float(c)]