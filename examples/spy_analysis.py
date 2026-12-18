#!/usr/bin/env python3
"""Example tail-risk analysis with Pyreto using the bundled return series."""

from pathlib import Path

import numpy as np
import polars as pl

import pyreto as pr

DATA = Path(__file__).resolve().parent / "example_returns.csv"


def main() -> None:
    returns = pl.read_csv(DATA)["daily_return"].to_numpy()

    print(f"Loaded {len(returns)} daily returns from {DATA.name}")
    print(f"Mean: {np.mean(returns):.6f}  Std: {np.std(returns):.6f}")

    for name, module in [
        ("Student's T", pr.student_t),
        ("NIG", pr.nig),
        ("Alpha-Stable", pr.alpha_stable),
    ]:
        par = module.fit(returns)
        print(f"\n{name}")
        print(f"  parameters: {par}")
        for level in (0.05, 0.01):
            var = module.var(level, par)
            es = module.es(level, par)
            print(f"  {level * 100:.0f}% VaR: {var:.6f}  ES: {es:.6f}")

    print("\nAvailable models:", ", ".join(pr.list_models()))


if __name__ == "__main__":
    main()
