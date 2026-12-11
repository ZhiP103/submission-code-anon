import numpy as np

NAME = 'Linear'
PARAM_NAMES = ('a', 'b')
BOUNDS = ([-np.inf, -np.inf], [np.inf, np.inf])


def func(x, a, b):
    return a * x + b


def initial(x, y):
    a, b = np.polyfit(x, y, 1)
    return [float(a), float(b)]