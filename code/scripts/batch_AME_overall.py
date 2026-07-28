import pandas as pd
import seaborn as sns

import sys
sys.path.append('../libs')
from visuals.ame_forest_plot import plot_ame_forest


sns.set_context('paper', 1.5)

def run(input_fn, output_fn):
    df = pd.read_csv(input_fn)
    plot_ame_forest(df, 
                    figsize=(11, 8),
                    group_legend=True,
                    save_path=output_fn)


if __name__ == "__main__":
    input_fn = '../../results/tables/fig2.csv'
    output_fn = '../../results/ame/ame_plot_overall.pdf'

    run(input_fn, output_fn)
