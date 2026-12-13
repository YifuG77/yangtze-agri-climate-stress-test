"""Conditional damage hindcasts and one-year portfolio losses. Amounts are CNY million."""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy.optimize import brentq, lsq_linear
from scipy.special import expit, logit, ndtr, ndtri
from scipy.stats import genpareto

ROOT = Path(__file__).resolve().parents[1]
CP, NZ = "Current Policies", "Net Zero 2050"
GROUPS = [("rx5day", "rx30day"), ("cdd", "cdd_jja"), ("tx90p", "hotdry")]
FEATURES = [key for pair in GROUPS for key in pair]


def read(name):
    return pd.read_csv(ROOT / (name + ".csv"), float_precision="round_trip")


def tail_loss(loss):
    """Mean of the largest 1% of losses, all draws having equal probability."""
    k = len(loss) // 100
    return np.partition(loss, -k)[-k:].mean()


def resample(hist, draws=40000, seed=20261211):
    """Resample complete years and smooth the two upper tails inside their rank bins."""
    rng = np.random.default_rng(seed)
    years = rng.integers(0, len(hist["rx5day"]), draws)
    sample = {k: x[years].copy() for k, x in hist.items()}
    for key in ("rx5day", "cdd"):
        median = np.median(hist[key], axis=0)
        x = hist[key] / median
        threshold = np.quantile(x, .85)
        mask = x > threshold
        shape, _, scale = genpareto.fit(x[mask] - threshold, floc=0)
        ranks = np.full(x.shape, -1, dtype=int)
        ranks[mask] = np.argsort(np.argsort(x[mask], kind="stable"), kind="stable")
        sampled = ranks[years]
        extreme = sampled >= 0
        q = (sampled[extreme] + rng.random(extreme.sum())) / mask.sum()
        tail = genpareto.ppf(q, shape, loc=threshold, scale=scale)
        sample[key][extreme] = tail * np.broadcast_to(median, sampled.shape)[extreme]
    sample["cdd"] = sample["cdd"].clip(0, 214)
    return sample, rng.standard_normal((draws, 1))


class Portfolio:
    def __init__(self):
        self.book = read("data/portfolio")
        self.provinces = self.book.province.unique()
        self.paths = read("data/paths").set_index(["scenario", "year"]).sort_index()
        self.base = self.paths.loc[CP, 2025]
        self.span = self.paths.loc[CP, 2050].warming_c - self.base.warming_c
        params = json.loads((ROOT / "data/calibration.json").read_text(encoding="utf8"))
        self.calibration = pd.DataFrame.from_dict(params, orient="index").loc[self.provinces]

        panel = read("data/panel").sort_values(["year", "province"])
        self.train = panel.query("2000 <= year <= 2019")
        self.test = panel.query("year >= 2020").copy()
        reference = panel.query("year < 2000").groupby("province")[FEATURES]
        self.center, self.scale = reference.mean(), reference.std()
        self.coef = self.fit()
        self.test["model"] = expit(self.design(self.test) @ self.coef)
        self.test["trend_only"] = expit(self.design(self.test, False) @ self.fit(False))
        recent = self.train.query("year >= 2015").groupby("province").affected_rate.mean()
        self.test["recent5"] = self.test.province.map(recent)

        hist = {k: panel.query("year < 2020").pivot(index="year", columns="province", values=k)
                [self.provinces].to_numpy() for k in FEATURES}
        self.weather, self.factor = resample(hist)
        self.trigger = {k: np.quantile(hist[k], .9, axis=0) for k in ("rx5day", "tx90p")}
        total = self.book.groupby("province").premium_m.sum().loc[self.provinces].to_numpy()
        self.weight = total / total.sum()

    def indices(self, values, provinces):
        def z(k):
            mu = self.center.loc[provinces, k].to_numpy()
            sd = self.scale.loc[provinces, k].to_numpy()
            return (np.asarray(values[k]) - mu) / sd
        return [(z(left) + z(right)) / 2 for left, right in GROUPS]

    def design(self, frame, weather=True):
        columns = [(frame.province == name).to_numpy(float) for name in self.provinces]
        columns.append((frame.year.clip(upper=2023).to_numpy() - 2019) / 10)
        if weather:
            columns.extend(self.indices(frame, frame.province))
        return np.column_stack(columns)

    def fit(self, weather=True):
        """Published specification. Only the weather slopes are constrained and penalized."""
        x = self.design(self.train, weather)
        y = logit(self.train.affected_rate.clip(.002, .998))
        penalty = np.zeros(x.shape[1])
        if weather:
            penalty[-3:] = 3
        lower = np.where(penalty > 0, 0, -np.inf)
        return lsq_linear(np.vstack([x, np.diag(np.sqrt(penalty))]),
                          np.r_[y, np.zeros_like(penalty)], bounds=(lower, np.inf),
                          method="bvls").x

    def physical(self, row, rain=0., dry_heat=0.):
        """Scale local changes by global warming. Hold the time trend at its 2019 value."""
        a = self.calibration
        ratio = (row.warming_c - self.base.warming_c) / self.span
        rain_factor = (1 + ratio * (a.rx5_change.to_numpy() - 1)) * (1 + rain)
        dry_factor = (1 + ratio * (a.cdd_change.to_numpy() - 1)) * (1 + dry_heat)
        delta = ratio * a.tx_change.to_numpy()
        x = {k: self.weather[k] * rain_factor for k in GROUPS[0]}
        for k, cap in zip(GROUPS[1], (214, 92)):
            x[k] = (self.weather[k] * dry_factor).clip(0, cap)
        for k, cap in zip(GROUPS[2], (100, 214)):
            value = self.weather[k] + a[k + "_per_degree"].to_numpy() * delta
            x[k] = (value * (1 + dry_heat)).clip(0, cap)
        features = self.indices(x, self.provinces)
        level = self.coef[:len(self.provinces)]
        rate = expit(level + sum(b * feature for b, feature in zip(self.coef[-3:], features)))
        trigger = np.maximum(x["rx5day"] / self.trigger["rx5day"], x["tx90p"] / self.trigger["tx90p"])
        pay = 30 * (2 * (trigger - 1).clip(0, .5) * self.weight).sum(axis=1)
        return rate, pay

    def losses(self, row, rate, transition=1., diversify=False):
        """Gaussian one-factor credit losses and insurance claims for the same weather."""
        injury = (rate - .10).clip(min=0)
        carbon = (row.carbon_usd2010_tco2 - self.base.carbon_usd2010_tco2) / 100
        credit, claims = np.zeros_like(rate), np.zeros_like(rate)
        for _, sector in self.book.groupby("sector", sort=False):
            sector = sector.set_index("province").loc[self.provinces]
            t = sector.iloc[0]
            exposure = sector.ead_m.to_numpy()
            premium = sector.premium_m.to_numpy()
            if diversify:
                exposure = (exposure + exposure.mean()) / 2
                premium = (premium + premium.mean()) / 2
            shock = transition * (carbon * t.carbon_logodds_100 - .02 * row.gdp_gap_pct)
            prob = expit(logit(t.pd0) + t.physical_logodds * injury + shock)
            conditional = ndtr((ndtri(prob) - np.sqrt(.1) * self.factor) / np.sqrt(.9))
            credit += conditional * exposure * t.lgd
            claims += (t.lr0 + t.lr_slope * injury).clip(0, 2.5) * premium
        return (credit + claims).sum(axis=1), credit.sum(axis=1), claims.sum(axis=1)

    def boundary(self, year=2050):
        paths = [self.paths.loc[name, year] for name in (NZ, CP)]
        rates = [self.physical(row)[0] for row in paths]

        def difference(multiplier):
            nz, cp = [self.losses(row, rate, multiplier)[0].mean()
                      for row, rate in zip(paths, rates)]
            return nz - cp
        return brentq(difference, 0, 1, xtol=1e-6)
