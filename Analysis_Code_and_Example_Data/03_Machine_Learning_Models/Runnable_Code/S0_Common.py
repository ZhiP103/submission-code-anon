import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, 'output')
os.makedirs(OUT_DIR, exist_ok=True)

DATA_FILE = os.environ.get('ML_DATA', os.path.join(BASE, 'data', 'modelling_table.xlsx'))
DATA_SHEET = os.environ.get('ML_SHEET', 0)
ID_COL = os.environ.get('ML_ID_COL', 'sample')
TARGET_COL = os.environ.get('ML_TARGET_COL', 'biomass')
META_COLS = ['sample', 'treatment', 'residual', 'retained']

SEED = 10
DPI = 300
FIGSIZE = (5.5, 5.5)

plt.rcParams['font.family'] = 'Times New Roman'
plt.rcParams['axes.linewidth'] = 2
plt.rcParams['xtick.labelsize'] = 13
plt.rcParams['ytick.labelsize'] = 13
plt.rcParams['xtick.major.width'] = 2
plt.rcParams['ytick.major.width'] = 2


def out_path(name):
    return os.path.join(OUT_DIR, name)