import pandas as pd

METRICS = ['r2', 'rmse', 'nrmse']


def summary_table(metrics, names, parameters_count, failures):
    summary = metrics.groupby('Model')[METRICS].mean().reindex(names).round(4)
    summary['failed_curves'] = pd.Series(failures)
    summary['n_parameters'] = pd.Series(parameters_count)
    summary = summary.sort_values('r2', ascending=False)
    summary.insert(0, 'rank', range(1, len(summary) + 1))
    return summary


def best_name(summary):
    return summary.index[0]


def read_selection(workbook):
    summary = pd.read_excel(workbook, sheet_name='summary', index_col=0)
    summary = summary.sort_values('r2', ascending=False)
    return summary.index[0], summary