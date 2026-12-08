"""Fair-value model for Kalshi-style "price above $K on date T" contracts.

Retail fuel prices are predictable over short horizons, because pump prices
follow wholesale prices with a lag. A hedge priced as a coin toss would look
artificially cheap: it would "earn" money that any real market would have
priced in. So the model forecasts the h-week log change in the retail price from:

  dW1   wholesale spot change over the last week
  dW4   wholesale spot change over the last 4 weeks
  dR1   retail change over the last week (momentum)
  gap   retail margin over wholesale vs its trailing 52-week average
        (a fat margin tends to shrink, a thin one to widen)

It is fitted by OLS on 2005-2021 only, so 2022-2026 is a true out-of-sample test.
Forecast uncertainty is the training residual distribution for that horizon
(empirical, so fat tails are kept), scaled by current volatility (EWMA, lambda 0.94).
"""
import numpy as np
import pandas as pd

TRAIN_START = "2005-01-01"  # older weeks (1994-2004) are used for replay only, never for fitting
TRAIN_END = "2021-12-31"
TAU = 8.0  # weeks; decay time of a volatility burst
# P(max over the period > K) = KAPPA x P(price at period end > K). A pure random walk gives 2;
# fuel prices mean-revert, and real quotes on Kalshi's yearly diesel contract (Sep-Dec 2026) are matched best by ~1.2.
KAPPA_MAX = 1.2
HORIZONS = list(range(1, 9)) + [13, 26, 39, 52]
PAIRS = {  # retail series -> wholesale driver
    "diesel_us": "ulsd_nyh", "diesel_ca": "ulsd_nyh", "diesel_gulf": "ulsd_nyh", "diesel_east": "ulsd_nyh",
    "gas_us": "gasoline_nyh", "gas_ca": "gasoline_nyh", "gas_tx": "gasoline_nyh",
    "gas_ny": "gasoline_nyh", "gas_fl": "gasoline_nyh",
}


def features(df, retail):
    R, W = df[retail], df[PAIRS[retail]]
    lr, lw = np.log(R), np.log(W)
    X = pd.DataFrame(index=df.index)
    X["dW1"] = lw.diff(1)
    X["dW4"] = lw.diff(4)
    X["dR1"] = lr.diff(1)
    m = R - W
    X["gap"] = (m - m.rolling(52, min_periods=26).mean()) / R
    ewvar = (lr.diff() ** 2).ewm(alpha=0.06, adjust=False).mean()
    longvar = (lr.diff() ** 2).expanding(52).mean()
    X["volscale"] = np.sqrt(ewvar / longvar).clip(0.5, 3.0)
    return X


class FairValue:
    def __init__(self, df, retail):
        self.retail = retail
        self.df = df
        self.X = features(df, retail)
        lr = np.log(df[retail])
        self.coef, self.sig, self.z = {}, {}, {}
        cols = ["dW1", "dW4", "dR1", "gap"]
        for h in HORIZONS:
            y = lr.shift(-h) - lr
            d = pd.concat([self.X[cols], self.X["volscale"], y.rename("y")], axis=1).dropna()
            d = d[(d.index >= TRAIN_START) & (d.index <= TRAIN_END)]
            A = np.column_stack([np.ones(len(d)), d[cols].values])
            b, *_ = np.linalg.lstsq(A, d.y.values, rcond=None)
            res = d.y.values - A @ b
            # standardize by the vol regime so the shape is regime-free
            zs = res / d.volscale.values
            self.coef[h] = b
            self.sig[h] = zs.std()
            self.z[h] = np.sort(zs / zs.std())
            self.r2 = getattr(self, "r2", {})
            self.r2[h] = 1 - res.var() / d.y.var()

    def _hz(self, h):
        """Mean and sd of the log change h weeks ahead, interpolated for non-integer h."""
        hs = np.array(HORIZONS, float)
        h = float(np.clip(h, 1e-3, hs[-1]))
        if h < 1:  # sub-week: shrink toward zero linearly in variance
            return None
        lo = hs[hs <= h].max(); hi = hs[hs >= h].min()
        w = 0.0 if hi == lo else (h - lo) / (hi - lo)
        return int(lo), int(hi), w

    def dist(self, t, h):
        """Return (spot, mu, sd, z-sample) for the log change h weeks after Monday t."""
        x = self.X.loc[t]
        spot = self.df.loc[t, self.retail]
        if h < 1:
            mu1, sd1, z1 = self._one(x, 1)
            return spot, mu1 * h, sd1 * np.sqrt(h), z1
        lo, hi, w = self._hz(h)
        mlo, slo, zlo = self._one(x, lo)
        mhi, shi, _ = self._one(x, hi)
        return spot, (1 - w) * mlo + w * mhi, (1 - w) * slo + w * shi, zlo

    def _one(self, x, h):
        b = self.coef[h]
        xv = np.array([1.0, x.dW1, x.dW4, x.dR1, x.gap])
        xv = np.nan_to_num(xv)
        vs = x.volscale if np.isfinite(x.volscale) else 1.0
        # volatility bursts fade: excess variance decays with time constant TAU weeks,
        # so the average scale over h weeks shrinks toward 1 for long horizons
        tau = TAU
        frac = tau * (1 - np.exp(-h / tau)) / h
        vs_h = np.sqrt(max(1e-6, 1 + (vs ** 2 - 1) * frac))
        return float(b @ xv), float(self.sig[h] * vs_h), self.z[h]

    def p_above(self, t, h, K):
        """Fair probability that retail price h weeks after t ends above K (K scalar or array)."""
        spot, mu, sd, z = self.dist(t, h)
        K = np.atleast_1d(np.asarray(K, float))
        thr = (np.log(np.maximum(K, 1e-6) / spot) - mu) / sd
        # empirical tail probability P(Z > thr)
        idx = np.searchsorted(z, thr, side="right")
        return 1.0 - idx / len(z)

    def p_max_above(self, t, h, K):
        """Fair probability the price touches K at any point within h weeks.
        KAPPA_MAX x the terminal tail probability (see KAPPA_MAX)."""
        spot, mu, sd, z = self.dist(t, h)
        K = np.atleast_1d(np.asarray(K, float))
        thr = (np.log(np.maximum(K, 1e-6) / spot) - max(mu, 0.0)) / sd
        idx = np.searchsorted(z, thr, side="right")
        p = KAPPA_MAX * (1.0 - idx / len(z))
        p = np.where(K <= spot, 1.0, p)
        return np.clip(p, 0, 1)

    def expected_call(self, t, h, K):
        """E[(S_T - K)+] in $/gal, used to report the fair cost of a ladder."""
        spot, mu, sd, z = self.dist(t, h)
        S = spot * np.exp(mu + sd * z)
        return float(np.maximum(S - K, 0).mean())


if __name__ == "__main__":
    import data
    df = data.weekly()
    for r in ["diesel_us", "gas_us", "gas_tx"]:
        fv = FairValue(df, r)
        print(r, {h: round(fv.r2[h], 2) for h in [1, 2, 4, 13, 52]},
              "sd(1w)=%.3f sd(4w)=%.3f" % (fv.sig[1], fv.sig[4]))
