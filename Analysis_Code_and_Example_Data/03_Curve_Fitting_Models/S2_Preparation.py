import pandas as pd


def read_table(path):
    table = pd.read_excel(path)
    id_column = table.columns[0]
    x = table.columns[1:].to_numpy(dtype=float)
    return table, id_column, x


def curve_ids(table, id_column):
    return table[id_column].unique().tolist()


def curve_values(table, id_column, identifier):
    rows = table.loc[table[id_column] == identifier, table.columns[1:]]
    return rows.to_numpy(dtype=float).ravel()