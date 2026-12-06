import numpy as np
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from xgboost import XGBRegressor

NAME = 'XGB'
PANEL = 'XGBoost'

SEARCH_ITER = 20
INNER_CV_FOLDS = 3
INNER_VALID_SIZE = 0.15
EARLY_STOPPING = 20
MIN_TREES = 50
MAX_TREES = 800

PARAM_DIST = {
    'learning_rate': [0.01, 0.02, 0.05, 0.08, 0.1, 0.15, 0.2],
    'max_depth': [2, 3, 4, 5, 6, 8],
    'subsample': [0.6, 0.7, 0.8, 0.9, 1.0],
    'colsample_bytree': [0.5, 0.7, 0.8, 0.9, 1.0],
    'colsample_bylevel': [0.6, 0.8, 1.0],
    'min_child_weight': [1, 2, 4, 6, 10],
    'gamma': [0.0, 0.05, 0.1, 0.3, 0.5],
    'reg_lambda': [0.5, 1.0, 2.0, 5.0, 10.0],
    'reg_alpha': [0.0, 0.05, 0.1, 0.5, 1.0],
}


def _key(params):
    return tuple(sorted((k, round(float(v), 6)) for k, v in params.items()))


class XGBModel:

    def __init__(self, seed=10):
        self.seed = seed
        self.best_params_ = None
        self.n_estimators_ = None
        self.model_ = None

    def fit(self, x, y):
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float).ravel()

        x_search, x_stop, y_search, y_stop = train_test_split(
            x, y, test_size=INNER_VALID_SIZE, random_state=self.seed)

        base = XGBRegressor(objective='reg:squarederror', random_state=self.seed,
                            n_jobs=-1, n_estimators=MAX_TREES,
                            early_stopping_rounds=EARLY_STOPPING,
                            eval_metric='rmse')
        search = RandomizedSearchCV(base, PARAM_DIST, n_iter=SEARCH_ITER,
                                    cv=INNER_CV_FOLDS, scoring='r2',
                                    random_state=self.seed, n_jobs=-1,
                                    refit=False)
        search.fit(x_search, y_search, eval_set=[(x_stop, y_stop)], verbose=False)

        records = []
        results = search.cv_results_
        for index, params in enumerate(results['params']):
            folds = [float(results['split%d_test_score' % fold][index])
                     for fold in range(INNER_CV_FOLDS)]
            records.append((_key(params), folds, params))

        counter, scores = {}, {}
        for key, folds, params in records:
            counter[key] = counter.get(key, 0) + 1
            scores.setdefault(key, []).extend(folds)

        best_key = max(counter, key=lambda k: (counter[k], np.mean(scores[k])))
        self.best_params_ = next(p for k, _, p in records if k == best_key)

        probe = XGBRegressor(objective='reg:squarederror', random_state=self.seed,
                             n_jobs=-1, n_estimators=MAX_TREES,
                             early_stopping_rounds=EARLY_STOPPING,
                             eval_metric='rmse', **self.best_params_)
        probe.fit(x_search, y_search, eval_set=[(x_stop, y_stop)], verbose=False)
        rounds = int(getattr(probe, 'best_iteration', MAX_TREES)) + 1
        self.n_estimators_ = int(min(MAX_TREES, max(MIN_TREES, rounds)))

        self.model_ = XGBRegressor(objective='reg:squarederror',
                                   random_state=self.seed, n_jobs=-1,
                                   n_estimators=self.n_estimators_,
                                   **self.best_params_)
        self.model_.fit(x, y, verbose=False)
        return self

    def predict(self, x):
        return self.model_.predict(np.asarray(x, dtype=float))


def build(seed=10):
    return XGBModel(seed=seed)
