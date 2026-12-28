"""The risk model: how likely is it that this business defaults on this loan with this plan?"""
from __future__ import annotations

import numpy as np
import pandas as pd

from lehar.loan import fit_weights, has_season

# measure -> +1 if more of it can only raise the risk, -1 if it can only lower it
DIRECTION = {"loan_size": 1, "misfit": 1, "weak_season": 1, "buffer": -1, "low_days": 1, "returns_12m": 1,
             "old_debt": 1, "growth": -1, "buyer_share": 1, "gst_gap": 1, "circular": 1}
COLUMNS = list(DIRECTION)
LOOPS = 4        # one loan from a friend is innocent; money going round this many times is not


def inputs(f: pd.DataFrame, grid: dict, left: np.ndarray, loan: np.ndarray, plan: np.ndarray) -> pd.DataFrame:
    """Everything the model may look at. No area, religion, caste, gender, name or trade is here."""
    sales = f.avg_sales.to_numpy()
    outgo = (f.avg_costs + f.family_need).to_numpy()
    usual = left.mean(1) + f.old_emi.to_numpy()
    three = np.stack([grid["sales"][:, [k, (k + 1) % 12, (k + 2) % 12]].mean(1) for k in range(12)], 1)
    return pd.DataFrame({
        "loan_size": np.log(np.clip(loan / sales, .05, 4)),
        "misfit": np.where(has_season(grid), np.abs(plan / plan.mean(1, keepdims=True) - fit_weights(left)).mean(1) / 2, 0),   # no season, nothing to fit
        "weak_season": np.clip(1 - three.min(1) / grid["sales"].mean(1), 0, 1),
        "buffer": np.clip(f.usual_balance.to_numpy() / outgo, 0, 3),
        "low_days": f.low_days.to_numpy(),
        "returns_12m": np.clip(f.returns_12m.to_numpy(), 0, 8),
        "old_debt": np.clip(f.old_emi.to_numpy() / np.maximum(usual, .01 * sales), 0, 2),
        "growth": np.clip(f.growth.to_numpy(), -.5, .6),
        "buyer_share": f.buyer_share.to_numpy(),
        "gst_gap": np.clip(1 - f.gst_to_bank.to_numpy(), 0, .6),
        "circular": np.where(f.circular_times.to_numpy() >= LOOPS, f.circular_share.to_numpy(), 0),
    })[COLUMNS]


class Scorecard:
    """Logistic regression where each weight may only point the sensible way, so a lower risk can always be explained.
    A free fit gave spare cash the wrong sign, because it overlaps with other measures."""
    def fit(self, X, y, ridge=1e-3):
        from scipy.optimize import minimize     # slow to load, and the app never trains
        self.mean, spread = X.mean().to_numpy(), X.std().to_numpy()
        self.scale = np.where(spread == 0, 1, spread)
        Z, y = (X.to_numpy() - self.mean) / self.scale, np.asarray(y, float)

        def loss(w):
            t = Z @ w[1:] + w[0]
            p = 1 / (1 + np.exp(-t))
            value = np.mean(np.logaddexp(0, t) - y * t) + ridge * (w[1:] ** 2).sum()
            return value, np.r_[np.mean(p - y), Z.T @ (p - y) / len(y) + 2 * ridge * w[1:]]
        limits = [(None, None)] + [(0, None) if DIRECTION[c] > 0 else (None, 0) for c in COLUMNS]
        self.w = minimize(loss, np.zeros(Z.shape[1] + 1), jac=True, bounds=limits, method="L-BFGS-B").x
        return self

    def points(self, X):
        """How much each measure pushes the risk up (+) or down (-), compared with the average applicant."""
        return (X.to_numpy() - self.mean) / self.scale * self.w[1:]

    def predict_proba(self, X):
        p = 1 / (1 + np.exp(-(self.points(X).sum(1) + self.w[0])))
        return np.column_stack([1 - p, p])


def candidates(seed=0):
    from sklearn.ensemble import HistGradientBoostingClassifier
    return {"Scorecard": Scorecard(),
            "Boosted trees": HistGradientBoostingClassifier(max_iter=250, learning_rate=.05, max_leaf_nodes=12, min_samples_leaf=60, l2_regularization=2.0,
                                                            monotonic_cst=[DIRECTION[c] for c in COLUMNS], random_state=seed)}


def quality(y, p) -> dict:
    from sklearn.calibration import calibration_curve
    from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
    seen, said = calibration_curve(y, p, n_bins=8, strategy="quantile")
    return dict(auc=round(roc_auc_score(y, p), 4), log_loss=round(log_loss(y, p), 4), brier=round(brier_score_loss(y, p), 4),
                said=said.round(4).tolist(), seen=seen.round(4).tolist())
