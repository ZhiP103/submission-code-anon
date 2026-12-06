import argparse
import os

import numpy as np
import pandas as pd

import S3_Gaussian as S3
import S4_Weibull as S4
import S5_Linear as S5
import S6_Polynomial as S6
import S7_Fourier as S7
import S9_Selection as S9

MODULES = {module.NAME: module for module in (S3, S4, S5, S6, S7)}
BOUNDARY_TOL = 0.5
GRID_STEP = 0.01


def numeric_attributes(x_obs, module, params):
    grid = np.arange(x_obs.min(), x_obs.max() + GRID_STEP * 0.5, GRID_STEP)
    values = module.func(grid, *params)
    rate = np.gradient(values, grid)
    i_rate = int(np.argmax(rate))
    i_peak = int(np.argmax(values))
    return (float(grid[i_rate]), float(values[i_rate]), float(rate[i_rate]),
            float(grid[i_peak]), float(values[i_peak]))


def attributes(name, x_obs, params):
    module = MODULES[name]
    method = 'numeric'

    if name == 'Gaussian' and len(params) == 3:
        values = S3.analytic(params)
        A = values['A_max_rate_time']
        B = values['B_value_at_max_rate']
        C = values['C_max_rate']
        D = values['D_peak_time']
        E = values['E_peak_value']
        method = 'closed form'
        if not (x_obs.min() <= A <= x_obs.max() and x_obs.min() <= D <= x_obs.max()):
            A, B, C, D, E = numeric_attributes(x_obs, module, params)
            method = 'numeric, outside window'
    else:
        A, B, C, D, E = numeric_attributes(x_obs, module, params)

    on_edge = any(v - x_obs.min() <= BOUNDARY_TOL or x_obs.max() - v <= BOUNDARY_TOL
                  for v in (A, D))
    flag = int(on_edge or C <= 0)
    return A, B, C, D, E, method, flag


def main():
    parser = argparse.ArgumentParser(description='Dynamic attributes (S10)')
    parser.add_argument('--input', required=True)
    parser.add_argument('--workbook', default=None)
    parser.add_argument('--out', default=None)
    args = parser.parse_args()

    path = os.path.abspath(args.input)
    stem = os.path.splitext(os.path.basename(path))[0]
    workbook = args.workbook or os.path.join(os.path.dirname(path),
                                             stem + '_parameters.xlsx')
    out_path = args.out or os.path.join(os.path.dirname(path), stem + '_attributes.xlsx')

    x_obs = pd.read_excel(path).columns[1:].to_numpy(dtype=float)
    name, summary = S9.read_selection(workbook)
    table = pd.read_excel(workbook, sheet_name=name, index_col=0)

    rows = []
    for identifier, row in table.iterrows():
        params = [float(v) for v in row.to_numpy()]
        if not params or any(np.isnan(params)):
            continue
        A, B, C, D, E, method, flag = attributes(name, x_obs, params)
        rows.append({'ID': identifier,
                     'A_time_of_max_rate': round(A, 2),
                     'B_value_at_max_rate': round(B, 2),
                     'C_max_rate': round(C, 4),
                     'D_peak_time': round(D, 2),
                     'E_peak_value': round(E, 2),
                     'method': method,
                     'at_boundary': flag,
                     'window_start': float(x_obs.min()),
                     'window_end': float(x_obs.max())})

    with pd.ExcelWriter(out_path, engine='openpyxl') as writer:
        info = pd.DataFrame({'item': ['selected function', 'mean adjusted R2',
                                      'curves', 'flagged curves'],
                             'value': [name,
                                       round(float(summary.loc[name, 'r2']), 4),
                                       len(rows),
                                       int(sum(r['at_boundary'] for r in rows))]})
        info.to_excel(writer, sheet_name='selection', index=False)
        pd.DataFrame(rows).to_excel(writer, sheet_name='attributes', index=False)

    print('selected function: %s (mean adjusted R2 = %.4f)'
          % (name, float(summary.loc[name, 'r2'])))
    print('curves: %d, flagged: %d'
          % (len(rows), int(sum(r['at_boundary'] for r in rows))))
    print('written: %s' % out_path)


if __name__ == '__main__':
    main()