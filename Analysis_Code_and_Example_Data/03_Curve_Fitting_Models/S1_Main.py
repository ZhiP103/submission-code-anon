import argparse
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

import S2_Preparation as S2
import S3_Gaussian as S3
import S4_Weibull as S4
import S5_Linear as S5
import S6_Polynomial as S6
import S7_Fourier as S7
import S8_Metrics as S8
import S9_Selection as S9

MODULES = [S3, S4, S5, S6, S7]
DPI = 600

plt.rcParams['font.family'] = 'Times New Roman'
plt.rcParams['mathtext.fontset'] = 'custom'
plt.rcParams['mathtext.rm'] = 'Times New Roman'
plt.rcParams['mathtext.it'] = 'Times New Roman:italic'
plt.rcParams['axes.unicode_minus'] = False


def fit_all(table, id_column, x):
    parameters = {module.NAME: {} for module in MODULES}
    rows = []
    failures = {module.NAME: 0 for module in MODULES}

    for identifier in S2.curve_ids(table, id_column):
        y = S2.curve_values(table, id_column, identifier)
        for module in MODULES:
            params = S8.fit(module, x, y)
            if params is None:
                failures[module.NAME] += 1
                continue
            parameters[module.NAME][identifier] = [float(v) for v in params]
            record = S8.evaluate(module, x, y, params)
            record.update(ID=identifier, Model=module.NAME)
            rows.append(record)

    return parameters, pd.DataFrame(rows), failures


def write_workbook(path, parameters, metrics, failures):
    names = [module.NAME for module in MODULES]
    counts = {module.NAME: len(module.PARAM_NAMES) for module in MODULES}

    with pd.ExcelWriter(path, engine='openpyxl') as writer:
        for module in MODULES:
            block = pd.DataFrame(parameters[module.NAME]).T
            block.columns = list(module.PARAM_NAMES)
            block.index.name = 'id'
            block.to_excel(writer, sheet_name=module.NAME)

        metrics.to_excel(writer, sheet_name='metrics_all', index=False)
        for key in S9.METRICS:
            metrics.pivot(index='ID', columns='Model', values=key) \
                   .to_excel(writer, sheet_name='%s_metrics' % key)

        summary = S9.summary_table(metrics, names, counts, failures)
        summary.to_excel(writer, sheet_name='summary')

    return summary


def plot_function(module, x, table, id_column, parameters, metrics, out_dir, stem):
    fig, ax = plt.subplots(figsize=(5.5, 5.5), facecolor='white')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    for identifier in S2.curve_ids(table, id_column):
        ax.scatter(x, S2.curve_values(table, id_column, identifier),
                   s=8, c='black', alpha=0.25, linewidths=0)

    for params in parameters[module.NAME].values():
        ax.plot(x, module.func(x, *params), linewidth=1.2, alpha=0.8)

    mean_r2 = metrics.loc[metrics['Model'] == module.NAME, 'r2'].mean()
    ax.text(0.05, 0.95, 'R$^2$ = %.3f' % mean_r2, transform=ax.transAxes,
            fontsize=16, va='top')
    ax.set_xlabel('Days after sowing', fontsize=14)
    ax.set_ylabel('Indicator value', fontsize=14)
    ax.tick_params(axis='both', labelsize=11)
    fig.tight_layout()

    path = os.path.join(out_dir, '%s_%s.tiff' % (stem, module.NAME))
    fig.savefig(path, dpi=DPI, format='tiff',
                pil_kwargs={'compression': 'tiff_lzw'})
    plt.close(fig)
    return path


def main():
    parser = argparse.ArgumentParser(description='Curve fitting (S1)')
    parser.add_argument('--input', required=True)
    parser.add_argument('--out-dir', default=None)
    args = parser.parse_args()

    path = os.path.abspath(args.input)
    out_dir = args.out_dir or os.path.dirname(path)
    stem = os.path.splitext(os.path.basename(path))[0]

    table, id_column, x = S2.read_table(path)
    print('curves: %d | sampling dates: %d'
          % (len(S2.curve_ids(table, id_column)), x.size))

    parameters, metrics, failures = fit_all(table, id_column, x)
    workbook = os.path.join(out_dir, stem + '_parameters.xlsx')
    summary = write_workbook(workbook, parameters, metrics, failures)

    for module in MODULES:
        plot_function(module, x, table, id_column, parameters, metrics, out_dir, stem)

    print(summary.to_string())
    print('selected function: %s' % S9.best_name(summary))
    print('written: %s' % workbook)


if __name__ == '__main__':
    main()