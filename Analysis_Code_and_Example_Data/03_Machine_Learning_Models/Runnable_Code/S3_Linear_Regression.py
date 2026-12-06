from sklearn.linear_model import LinearRegression

NAME = 'LR'
PANEL = 'Linear regression'


def build(seed=10):
    return LinearRegression()
