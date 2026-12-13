"""Recompute the held-out errors and 2050 loss measures without updating any files."""
import numpy as np

from model import CP, Portfolio, read, tail_loss


def close(x, y):
    np.testing.assert_allclose(x, y, rtol=1e-8, atol=1e-7)


def verify():
    model = Portfolio()
    close(model.book[["ead_m", "sum_insured_m", "premium_m"]].sum(), [8000, 2000, 100])
    cols = ["affected_rate", "model", "trend_only", "recent5"]
    published = read("results/holdout").set_index(["year", "province"]).sort_index()
    actual = model.test.set_index(["year", "province"]).sort_index()
    if len(actual) != 32 or not actual.index.equals(published.index) or not published.train_through.eq(2019).all():
        raise ValueError("Unexpected holdout sample")
    close(actual[cols], published[cols])
    mae = actual[cols[1:]].sub(actual.affected_rate, axis=0).abs().mean() * 100
    close(mae.round(2), [3.91, 3.62, 5.40])
    print("Holdout MAE (pp):", mae.round(2).to_dict())

    scenarios = read("results/scenarios").set_index(["scenario", "year"])
    close(scenarios.mean_m, scenarios.el_m + scenarios.claims_m)
    close(scenarios.ec99_m, scenarios.es99_m - scenarios.mean_m)
    for name in model.paths.index.unique(level="scenario"):
        row = model.paths.loc[name, 2050]
        total, credit, claims = model.losses(row, model.physical(row)[0])
        close([credit.mean(), claims.mean(), np.quantile(total, .99), tail_loss(total)],
              scenarios.loc[(name, 2050), ["el_m", "claims_m", "var99_m", "es99_m"]])
    base = scenarios.loc[CP, 2050]
    boundary = model.boundary()
    close(boundary, read("results/boundary").set_index("year").at[2050, "equal_multiplier"])
    print(f"2050 current-policy CVaR: {base.es99_m:.3f}m CNY. Equal-loss multiplier: {boundary:.1%}")

    row = model.paths.loc[CP, 2050]
    shocks = read("results/overlays").set_index("test")
    for tag, rain, dry in [("anchored", 0, 0), ("rain30", .3, 0), ("dry30", 0, .3), ("both30", .3, .3)]:
        rate, _ = model.physical(row, rain, dry)
        total = model.losses(row, rate)[0]
        es = tail_loss(total)
        ec = es - total.mean()
        close([total.mean(), es, ec, ec - base.ec99_m, es - base.es99_m],
              shocks.loc[tag, ["mean_m", "es99_m", "ec99_m", "ec_diff_m", "es_diff_m"]].to_numpy(float))
    print(f"Joint capital increase: {ec - base.ec99_m:.4f}m CNY")

    rate, payout = model.physical(row)
    total = model.losses(row, rate)[0]
    quote = 1.2 * payout.mean()
    old_quote = 1.2 * model.physical(model.base)[1].mean()
    actions = read("results/mitigation").set_index("action")
    for name, net, fee in [("original", total, 0),
                           ("geographic", model.losses(row, rate, diversify=True)[0], 0),
                           ("weather_index", total - payout + quote, quote),
                           ("frozen_quote", total - payout + old_quote, old_quote)]:
        es = tail_loss(net)
        close([fee, net.mean(), es, es - net.mean(), base.es99_m - es],
              actions.loc[name, ["annual_cost_m", "mean_m", "es99_m", "ec99_m", "es_saving_m"]].to_numpy(float))
    limit = tail_loss(total) - tail_loss(total - payout)
    close(limit, actions.at["weather_index", "annual_cost_m"] + actions.at["weather_index", "es_saving_m"])
    print(f"Annual premium: {quote:.4f}m CNY. Break-even: {limit:.4f}m CNY. Checks passed.")


if __name__ == "__main__":
    verify()
