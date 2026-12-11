import numpy as np
from scipy.optimize import curve_fit


def fit(module, x, y, max_eval=20000):
    try:
        start = [float(v) for v in module.initial(x, y)]
        params, _ = curve_fit(module.func, x, y, p0=start,
                              bounds=module.BOUNDS, maxfev=max_eval)
        return params
    except Exception:
        return None


def evaluate(module, x, y, params):
    p = len(module.PARAM_NAMES)
    n = len(y)
    fitted = module.func(x, *params)
    sse = float(np.sum((fitted - y) ** 2))
    sst = float(np.sum((y - np.mean(y)) ** 2))
    denominator = n - p - 1

    if sst > 0 and denominator > 0:
        r2 = 1.0 - (sse / sst) * (n - 1) / denominator
    else:
        r2 = np.nan
    rmse = float(np.sqrt(sse / n))
    scale = float(np.mean(np.abs(y)))
    nrmse = rmse / scale if scale > 0 else np.nan
    return {'r2': r2, 'rmse': rmse, 'nrmse': nrmse}