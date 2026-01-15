import math
from collections import Counter

def compute_shannon_index(items, norm=True):
    counts = Counter(items)
    n = sum(counts.values())
    ps = [c / n for c in counts.values()]
    S = len(ps)

    # Shannon
    H = -sum(p * math.log(p) for p in ps if p > 0)
    H_norm = H / math.log(S) if S > 1 else 0.0

    return H_norm if norm else H

# # Simpson / HHI
# simpson_conc = sum(p * p for p in ps)        # concentration (higher = less diverse)
# gini_simpson = 1 - simpson_conc              # diversity (higher = more diverse)

# # Hill numbers (effective categories)
# N1 = math.exp(H)                              # Shannon effective number
# N2 = 1 / simpson_conc if simpson_conc > 0 else 0.0  # Simpson effective number

# return {
#     "num_categories": S,
#     "shannon_H": H,
#     "shannon_normalized": H_norm,
#     "simpson_concentration_HHI": simpson_conc,
#     "gini_simpson": gini_simpson,
#     "hill_N1": N1,
#     "hill_N2": N2,
#     "counts": dict(counts)
# }
