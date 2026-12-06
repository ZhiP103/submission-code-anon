import argparse

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split

import S0_Common as common
import S2_Preparation as preparation
import S3_Linear_Regression as linear_regression
import S4_Random_Tree as random_tree
import S5_Random_Forest as random_forest
import S6_XGBoost as xgboost_model
import S7_Metrics as metrics_module

MODELS = [linear_regression, random_tree, random_forest, xgboost_model]
CV_FOLDS = 5
HOLDOUT_SIZE = 0.2


def cross_validate(x, y, strata, seed):
    splitter = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=seed)
    rows = {module.NAME: [] for module in MODELS}
    predictions = {module.NAME: np.full(len(y), np.nan) for module in MODELS}

    for fold, (train_index, valid_index) in enumerate(splitter.split(x, strata), 1):
        prep = preparation.Preprocessor().fit(x.iloc[train_index])
        x_train = prep.transform(x.iloc[train_index]).to_numpy()
        x_valid = prep.transform(x.iloc[valid_index]).to_numpy()
        y_train = y.to_numpy()[train_index]
        y_valid = y.to_numpy()[valid_index]

        for module in MODELS:
            model = module.build(seed=seed)
            model.fit(x_train, y_train)
            pred = model.predict(x_valid)
            predictions[module.NAME][valid_index] = pred
            score = metrics_module.metrics(y_valid, pred)
            score['fold'] = fold
            rows[module.NAME].append(score)
        print('  fold %d/%d done' % (fold, CV_FOLDS))

    return rows, predictions


def write_feature_importance(model, columns, path):
    if hasattr(model, 'feature_importances_'):
        importance = np.asarray(model.feature_importances_)
    elif hasattr(model, 'model_') and hasattr(model.model_, 'feature_importances_'):
        importance = np.asarray(model.model_.feature_importances_)
    else:
        return None
    table = pd.DataFrame({'feature': columns, 'importance': importance})
    table = table.sort_values('importance', ascending=False)
    table.to_csv(path, index=False, encoding='utf-8-sig')
    return table


def main():
    parser = argparse.ArgumentParser(description='Machine learning models (S1)')
    parser.add_argument('--data', default=common.DATA_FILE)
    parser.add_argument('--sheet', default=common.DATA_SHEET)
    parser.add_argument('--seed', type=int, default=common.SEED)
    parser.add_argument('--tag', default='run')
    args = parser.parse_args()

    x, y = preparation.load_data(args.data, args.sheet)
    strata = preparation.treatment_of(x.index)
    columns = list(x.columns)

    print('=' * 70)
    print('hold-out split %.0f:%.0f, stratified by treatment'
          % ((1 - HOLDOUT_SIZE) * 100, HOLDOUT_SIZE * 100))
    x_dev, x_test, y_dev, y_test, s_dev, _ = train_test_split(
        x, y, strata, test_size=HOLDOUT_SIZE, random_state=args.seed,
        stratify=strata)
    print('development: %d | test: %d' % (len(y_dev), len(y_test)))

    print('=' * 70)
    print('five-fold cross validation on the development set')
    rows, predictions = cross_validate(x_dev, y_dev, s_dev, args.seed)

    cv_table = []
    for module in MODELS:
        block = pd.DataFrame(rows[module.NAME])
        cv_table.append({'model': module.NAME, 'panel': module.PANEL,
                         'r2_mean': block['r2'].mean(), 'r2_sd': block['r2'].std(),
                         'rmse_mean': block['rmse'].mean(),
                         'nrmse_mean': block['nrmse'].mean()})
    cv_table = pd.DataFrame(cv_table).sort_values('r2_mean', ascending=False)
    cv_table.insert(0, 'rank', range(1, len(cv_table) + 1))
    print(cv_table.to_string(index=False))

    selected = cv_table.iloc[0]['model']
    module = next(m for m in MODELS if m.NAME == selected)
    print('=' * 70)
    print('selected model: %s (%s)' % (module.PANEL, selected))

    prep = preparation.Preprocessor().fit(x_dev)
    x_train = prep.transform(x_dev).to_numpy()
    xt_test = prep.transform(x_test).to_numpy()
    model = module.build(seed=args.seed)
    model.fit(x_train, y_dev.to_numpy())

    pred_train = model.predict(x_train)
    pred_test = model.predict(xt_test)
    train_metrics = metrics_module.metrics(y_dev.to_numpy(), pred_train)
    test_metrics = metrics_module.metrics(y_test.to_numpy(), pred_test)
    print('test set  R2 = %.4f | RMSE = %.3f | NRMSE = %.3f'
          % (test_metrics['r2'], test_metrics['rmse'], test_metrics['nrmse']))

    figure = metrics_module.scatter_plot(
        y_dev.to_numpy(), pred_train, y_test.to_numpy(), pred_test,
        train_metrics, test_metrics,
        module.PANEL,
        common.out_path('%s_%s_scatter.tiff' % (args.tag, selected)))

    importance = write_feature_importance(
        model, columns, common.out_path('%s_%s_importance.csv' % (args.tag, selected)))

    workbook = common.out_path('%s_ml_results.xlsx' % args.tag)
    with pd.ExcelWriter(workbook, engine='openpyxl') as writer:
        cv_table.to_excel(writer, sheet_name='cv_summary', index=False)
        for module in MODELS:
            pd.DataFrame(rows[module.NAME]).to_excel(
                writer, sheet_name='cv_%s' % module.NAME, index=False)
        pd.DataFrame([dict(model=module.PANEL, set='train', **train_metrics),
                      dict(model=module.PANEL, set='test', **test_metrics)]) \
            .to_excel(writer, sheet_name='holdout', index=False)
        pd.DataFrame({'sample': x_test.index, 'observed': y_test.to_numpy(),
                      'predicted': pred_test,
                      'residual': pred_test - y_test.to_numpy()}) \
            .to_excel(writer, sheet_name='test_predictions', index=False)
        if isinstance(model, xgboost_model.XGBModel):
            tuned = dict(model.best_params_)
            tuned['n_estimators'] = model.n_estimators_
            pd.DataFrame({'parameter': list(tuned), 'value': list(tuned.values())}) \
                .to_excel(writer, sheet_name='xgb_tuning', index=False)
        if importance is not None:
            importance.to_excel(writer, sheet_name='importance', index=False)

    print('written: %s' % workbook)
    print('written: %s' % figure)


if __name__ == '__main__':
    main()