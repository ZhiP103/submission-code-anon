import matplotlib.pyplot as plt
import numpy as np

import S0_Common as CFG


def metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float).ravel()
    y_pred = np.asarray(y_pred, dtype=float).ravel()
    residual = y_pred - y_true
    sse = float(np.sum(residual ** 2))
    sst = float(np.sum((y_true - y_true.mean()) ** 2))

    r2 = 1.0 - sse / sst if sst > 0 else np.nan
    rmse = float(np.sqrt(sse / y_true.size))
    scale = float(np.mean(np.abs(y_true)))
    nrmse = rmse / scale if scale > 0 else np.nan
    return {'r2': r2, 'rmse': rmse, 'nrmse': nrmse}


def scatter_plot(y_train, pred_train, y_valid, pred_valid,
                 train_metrics, valid_metrics, title, path, limits=None):
    fig, ax = plt.subplots(figsize=CFG.FIGSIZE, facecolor='white')
    ax.scatter(y_train, pred_train, s=55, alpha=0.65, color='#1F77B4',
               edgecolors='none', label='Training set')
    ax.scatter(y_valid, pred_valid, s=70, alpha=0.85, color='#D62728',
               edgecolors='none', label='Validation set')

    low = float(min(np.min(y_train), np.min(y_valid)))
    high = float(max(np.max(y_train), np.max(y_valid)))
    ax.plot([low, high], [low, high], linestyle='--', linewidth=2.2, color='black',
            label='y = x')
    if limits is not None:
        ax.set_xlim(*limits)
        ax.set_ylim(*limits)

    ax.set_xlabel('Observed value', fontsize=20, fontweight='bold')
    ax.set_ylabel('Predicted value', fontsize=20, fontweight='bold')
    ax.set_title(title, fontsize=20, fontweight='bold', pad=10)
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontweight('bold')

    text = ('Train $R^2$ = %.3f\nTrain NRMSE = %.3f\n'
            'Test  $R^2$ = %.3f\nTest  NRMSE = %.3f'
            % (train_metrics['r2'], train_metrics['nrmse'],
               valid_metrics['r2'], valid_metrics['nrmse']))
    ax.text(0.05, 0.95, text, transform=ax.transAxes, fontsize=14, va='top',
            bbox=dict(boxstyle='round,pad=0.4', facecolor='white',
                      edgecolor='0.4', alpha=0.95))
    ax.legend(loc='upper right', fontsize=10, frameon=True, shadow=True)
    fig.tight_layout()
    fig.savefig(path, dpi=CFG.DPI, facecolor='white',
                pil_kwargs={'compression': 'tiff_lzw'})
    plt.close(fig)
    return path