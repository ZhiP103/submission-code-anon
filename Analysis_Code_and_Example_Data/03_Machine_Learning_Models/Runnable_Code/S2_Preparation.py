import os

import numpy as np
import pandas as pd

import S0_Common as CFG


class Preprocessor:

    def __init__(self):
        self.fill_values = {}
        self.categories = {}
        self.columns = None

    def fit(self, frame):
        frame = pd.DataFrame(frame)
        self.columns = list(frame.columns)
        for column in self.columns:
            series = frame[column]
            numeric = pd.to_numeric(series, errors='coerce')
            if numeric.notna().sum() >= max(1, int(0.5 * series.notna().sum())):
                self.fill_values[column] = float(np.nanmedian(numeric)) \
                    if numeric.notna().any() else 0.0
            else:
                labels = sorted({str(v) for v in series.dropna()})
                self.categories[column] = {label: i for i, label in enumerate(labels)}
                self.fill_values[column] = -1.0
        return self

    def transform(self, frame):
        frame = pd.DataFrame(frame).reindex(columns=self.columns)
        out = pd.DataFrame(index=frame.index)
        for column in self.columns:
            if column in self.categories:
                mapping = self.categories[column]
                out[column] = frame[column].map(
                    lambda v: mapping.get(str(v), -1) if pd.notna(v) else -1)
                out[column] = out[column].astype(float)
            else:
                values = pd.to_numeric(frame[column], errors='coerce')
                out[column] = values.fillna(self.fill_values[column]).astype(float)
        return out

    def fit_transform(self, frame):
        return self.fit(frame).transform(frame)


def load_data(path=None, sheet=None, id_col=None, target_col=None,
              meta_cols=None):
    path = path or CFG.DATA_FILE
    sheet = CFG.DATA_SHEET if sheet is None else sheet
    id_col = id_col or CFG.ID_COL
    target_col = target_col or CFG.TARGET_COL
    drop = meta_cols if meta_cols is not None else CFG.META_COLS

    if not os.path.exists(path):
        raise FileNotFoundError(
            'modelling table not found: %s\n'
            'set ML_DATA or place the workbook in the data folder' % path)

    table = pd.read_excel(path, sheet_name=sheet)
    if target_col not in table.columns:
        raise KeyError('response column not found: %s' % target_col)

    names = table[id_col].astype(str) if id_col in table.columns \
        else pd.Series(np.arange(len(table)).astype(str))
    table = table.drop(columns=[c for c in drop if c in table.columns])

    y = pd.to_numeric(table[target_col], errors='coerce').reset_index(drop=True)
    x = table.drop(columns=[target_col])
    x.index = pd.Index(names.values, name='sample')

    keep = y.notna().to_numpy()
    x = x.loc[keep].reset_index(drop=True)
    y = y[keep].reset_index(drop=True)
    x.index = pd.Index(np.asarray(names.values)[keep], name='sample')

    print('table: %s [%s]' % (os.path.basename(path), sheet))
    print('samples: %d | predictors: %d' % (len(y), x.shape[1]))
    return x, y


def treatment_of(index):
    names = pd.Series(index).astype(str)
    return np.where(names.str.contains('NN'), 'NN',
                    np.where(names.str.contains('LN'), 'LN', 'NA'))