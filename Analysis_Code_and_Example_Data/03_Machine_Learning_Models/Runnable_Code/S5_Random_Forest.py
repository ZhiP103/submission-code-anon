from sklearn.ensemble import RandomForestRegressor

NAME = 'RF'
PANEL = 'Random forest'

PARAMS = dict(n_estimators=100, max_depth=15, min_samples_split=5,
              min_samples_leaf=2, max_features='sqrt')


def build(seed=10):
    return RandomForestRegressor(random_state=seed, n_jobs=-1, **PARAMS)
