from sklearn.tree import ExtraTreeRegressor

NAME = 'RT'
PANEL = 'Random tree'

PARAMS = dict(random_state=5, max_depth=8, min_samples_split=3, min_samples_leaf=3)


def build(seed=10):
    return ExtraTreeRegressor(**PARAMS)
