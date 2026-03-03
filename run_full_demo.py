"""
Full Demo Script: Rates Curve + Pricing + Auto-Quoter
Run with:  python run_full_demo.py
"""

import sys
import time
from pathlib import Path


sys.path.insert(0, ".")

print(f"Python PID: {__import__('os').getpid()}")
print(">>> Attach Visual Studio now, then press Enter to continue...")
input()


project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")  # interactive backend so plots display as windows
import matplotlib.pyplot as plt

from shared.plot_style import set_jpm_style, JPM_COLORS
from config import setup_logging, get_fred_api_key
set_jpm_style()
setup_logging()

output_dir = project_root / "output"
output_dir.mkdir(exist_ok=True)


# ── Step 1: Build the Discount Curve ─────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 1: Build the Discount Curve")
print("=" * 60)

from module_a_curves.data_loader import RatesDataLoader
from module_a_curves.curve_bootstrapper import (
    CurveBootstrapper, CurveInstrument, DiscountCurve,
    InstrumentType, DayCountConvention,
)
from module_a_curves.interpolation import LogLinearInterpolator, MonotoneConvexInterpolator
from module_a_curves.piecewise_forward import PiecewiseConstantForwardCurve

loader = RatesDataLoader(fred_api_key=get_fred_api_key())
instruments = loader.get_instruments_for_date()

t0 = time.perf_counter()
bs = CurveBootstrapper(interpolation_method="log_linear")
curve = bs.bootstrap(instruments, "2024-12-31")
t_curve = time.perf_counter() - t0

validation = bs.validate(curve, instruments)
max_err = validation["error_bps"].abs().max()

print(f"Curve built: {len(curve.times)} nodes, max tenor = {curve.times[-1]:.1f}Y")
print(f"Max repricing error: {max_err:.4f} bps")
print(f"Build time: {t_curve*1000:.1f} ms")
print("\nKey rates:")
for t in [2, 5, 10, 30]:
    print(
        f"  {t}Y par: {curve.par_rate(t)*100:.3f}%  |  "
        f"zero: {curve.zero_rate(t)*100:.3f}%  |  "
        f"D({t}): {curve.df(t):.6f}"
    )


# ── Step 2: Price a Portfolio ─────────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 2: Price a Portfolio")
print("=" * 60)

from module_b_pricing.swap_pricer import SwapPricer, SwapSpec

pricer = SwapPricer(curve)

portfolio = [
    SwapSpec(20_000_000, 0.042, 2, direction="receive_fixed"),
    SwapSpec(15_000_000, 0.044, 5, direction="pay_fixed"),
    SwapSpec(10_000_000, 0.046, 10, direction="receive_fixed"),
    SwapSpec(5_000_000, 0.048, 30, direction="receive_fixed"),
]

print(f'{"Swap":<30} {"NPV ($)":>14} {"Par (%)":>10}')
print("=" * 58)
total_npv = 0
for swap in portfolio:
    npv = pricer.price(swap)
    par = pricer.par_rate(swap.maturity_years)
    dir_label = "RCV" if swap.direction == "receive_fixed" else "PAY"
    total_npv += npv
    print(
        f"{dir_label} {swap.fixed_rate*100:.2f}% {swap.maturity_years:.0f}Y "
        f"N={swap.notional/1e6:.0f}MM"
        f"{npv:>18,.0f} {par*100:>9.3f}%"
    )
print("=" * 58)
print(f'{"TOTAL PORTFOLIO NPV":<30} {total_npv:>14,.0f}')


# ── Step 3: Compute Risk ─────────────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 3: Compute Risk (DV01, KR01, Convexity)")
print("=" * 60)

from module_b_pricing.risk_analytics import RiskAnalytics
from module_b_pricing.scenario_engine import ScenarioEngine

ra = RiskAnalytics(bs, instruments, "2024-12-31")

print(f'{"Swap":<25} {"DV01 ($)":>12} {"Convexity":>12}')
print("-" * 52)
for swap in portfolio:
    dv01 = ra.dv01(swap)
    cvx = ra.convexity(swap)
    dir_label = "RCV" if swap.direction == "receive_fixed" else "PAY"
    print(
        f"{dir_label} {swap.maturity_years:.0f}Y N={swap.notional/1e6:.0f}MM"
        f"{dv01:>16,.0f} {cvx:>12,.0f}"
    )

port_risk = ra.portfolio_risk(portfolio)
print(f'\nPortfolio Net DV01: ${port_risk["KR01"].sum():,.0f}')

# KR01 chart
fig, ax = plt.subplots(figsize=(12, 5))
colors = [JPM_COLORS["blue"] if v >= 0 else JPM_COLORS["red"] for v in port_risk["KR01"]]
ax.bar(range(len(port_risk)), port_risk["KR01"], color=colors, alpha=0.8)
ax.set_xticks(range(len(port_risk)))
ax.set_xticklabels(
    [f"{t:.1f}Y" if t >= 1 else f"{t*12:.0f}M" for t in port_risk.index],
    rotation=45, ha="right",
)
ax.set_xlabel("Instrument Tenor")
ax.set_ylabel("KR01 ($)")
ax.set_title(f'Portfolio Key-Rate DV01 (Net DV01 = ${port_risk["KR01"].sum():,.0f})')
ax.grid(True, alpha=0.3, axis="y")
ax.axhline(y=0, color="black", linewidth=0.8)
plt.tight_layout()
fig.savefig(output_dir / "kr01_risk_ladder.png", dpi=150, bbox_inches="tight")
plt.show(block=False)
plt.pause(0.5)


# ── Step 4: Carry & Rolldown ─────────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 4: Carry & Rolldown — The Morning Sheet")
print("=" * 60)

from module_b_pricing.carry_rolldown import CarryRolldownCalculator

cr_calc = CarryRolldownCalculator(curve, pricer)

# Morning sheet matrix
morning_sheet = cr_calc.carry_rolldown_matrix()
print("\nCarry + Rolldown Morning Sheet (annualized bps, receive-fixed at par):\n")
print(morning_sheet.to_string(float_format="{:.1f}".format))

# Best carry trades
best = cr_calc.best_carry_trades(horizon_days=30)
print("\nBest Carry Trades (30-day horizon, ranked by annualized bps):\n")
print(best.to_string(index=False, float_format="{:.2f}".format))

# Heatmap and bar chart
fig, axes = plt.subplots(1, 2, figsize=(16, 5))

data = morning_sheet.values.astype(float)
im = axes[0].imshow(data, cmap="RdYlGn", aspect="auto",
                     vmin=np.nanmin(data), vmax=np.nanmax(data))
axes[0].set_xticks(range(len(morning_sheet.columns)))
axes[0].set_xticklabels(morning_sheet.columns)
axes[0].set_yticks(range(len(morning_sheet.index)))
axes[0].set_yticklabels(morning_sheet.index)
axes[0].set_title("Carry + Rolldown (annualized bps)")
axes[0].set_xlabel("Holding Horizon")
axes[0].set_ylabel("Swap Tenor")
for i in range(data.shape[0]):
    for j in range(data.shape[1]):
        val = data[i, j]
        color = "white" if abs(val - np.nanmean(data)) > 0.5 * (np.nanmax(data) - np.nanmin(data)) else "black"
        axes[0].text(j, i, f"{val:.1f}", ha="center", va="center", fontsize=9, color=color)
fig.colorbar(im, ax=axes[0], shrink=0.8, label="bps (ann.)")

bar_colors = [JPM_COLORS["green"] if v >= 0 else JPM_COLORS["red"] for v in best["annualized_bps"]]
axes[1].barh(best["tenor"].astype(str) + "Y", best["annualized_bps"], color=bar_colors, alpha=0.8)
axes[1].set_xlabel("Annualized Carry + Rolldown (bps)")
axes[1].set_title("Best Carry Trades (30-day horizon)")
axes[1].axvline(x=0, color="black", linewidth=0.8)
axes[1].grid(True, alpha=0.3, axis="x")

plt.tight_layout()
fig.savefig(output_dir / "carry_rolldown.png", dpi=150, bbox_inches="tight")
plt.show(block=False)
plt.pause(0.5)


# ── Step 5: Scenario Analysis ───────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 5: Scenario Analysis — Butterflies, Steepeners, Flatteners")
print("=" * 60)

from module_b_pricing.scenario_engine import STANDARD_SCENARIOS

se = ScenarioEngine(bs, instruments, "2024-12-31")

# Run all standard scenarios
scenario_pnl = se.run_all_standard(portfolio)
print("\nPortfolio P&L by Scenario (bps of notional per swap):\n")
print(scenario_pnl.to_string(float_format="{:.1f}".format))

print("\nPortfolio Total P&L by Scenario:")
print("-" * 50)
for scenario_name in scenario_pnl.index:
    total = scenario_pnl.loc[scenario_name].sum()
    print(f"  {scenario_name:<40} {total:>+8.1f} bps")

# Scenario heatmap
fig, ax = plt.subplots(figsize=(14, 7))
scen_data = scenario_pnl.values.astype(float)
im = ax.imshow(scen_data, cmap="RdYlGn", aspect="auto")
ax.set_xticks(range(len(scenario_pnl.columns)))
ax.set_xticklabels(scenario_pnl.columns, rotation=45, ha="right")
ax.set_yticks(range(len(scenario_pnl.index)))
ax.set_yticklabels(scenario_pnl.index)
ax.set_title("Portfolio Scenario P&L (bps of notional)")
ax.set_xlabel("Swap")
ax.set_ylabel("Scenario")
for i in range(scen_data.shape[0]):
    for j in range(scen_data.shape[1]):
        val = scen_data[i, j]
        color = "white" if abs(val) > 0.4 * max(abs(scen_data.min()), abs(scen_data.max())) else "black"
        ax.text(j, i, f"{val:.1f}", ha="center", va="center", fontsize=9, color=color)
fig.colorbar(im, ax=ax, shrink=0.8, label="P&L (bps)")
plt.tight_layout()
fig.savefig(output_dir / "scenario_heatmap.png", dpi=150, bbox_inches="tight")
plt.show(block=False)
plt.pause(0.5)

# Custom 2s5s10s butterfly
custom_pnl = se.run_custom_scenario(
    bumps_by_tenor={2: 10, 5: -20, 10: 10, 30: 5},
    portfolio=portfolio,
)
print("\nCustom 2s5s10s Butterfly Scenario (wings +10, belly -20 bps):")
print(custom_pnl[["swap", "pnl_bps"]].to_string(index=False, float_format="{:.2f}".format))
print(f"Portfolio total: {custom_pnl['pnl_bps'].sum():+.2f} bps")


# ── Step 6: Generate RFQs & Train Win Model ──────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 6: Generate RFQs & Train Win Probability Model")
print("=" * 60)

from module_c_quoter.rfq_generator import RFQGenerator, summary_stats
from module_c_quoter.win_probability import WinProbabilityModel

gen = RFQGenerator()
rfqs = gen.generate(5000, curve, pricer, "2024-01-02", "2024-06-28", seed=42)

stats = summary_stats(rfqs)
print(f'Generated {stats["overall"]["total_rfqs"]} RFQs')
print(f'Hit rate: {stats["overall"]["hit_rate"]*100:.1f}%')
print(f'Avg spread: {stats["overall"]["avg_spread_bps"]:.2f} bps')
print(f'Avg notional: {stats["overall"]["avg_notional_mm"]:.1f} MM')

rfqs_model = rfqs.rename(columns={"quoted_spread_bps": "spread_bps"})
wpm = WinProbabilityModel()
metrics = wpm.train(rfqs_model)

print(
    f'\nWin Model: AUC={metrics["test_auc"]:.3f}, '
    f'Accuracy={metrics["accuracy"]:.3f}, '
    f'Brier={metrics["brier_score"]:.4f}'
)


# ── Step 7: Run the Auto-Quoter ──────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 7: Run the Auto-Quoter (Backtest)")
print("=" * 60)

from module_c_quoter.quote_optimizer import QuoteOptimizer

optimizer = QuoteOptimizer(wpm, lambda_risk=1e-9)

subset = rfqs_model.head(100)
bt_stats = optimizer.backtest(subset)

print("Backtest Results (100 RFQs):")
print(f'  Total E[PnL]:         {bt_stats["total_expected_pnl"]:.2f} bps')
print(f'  Avg optimal spread:   {bt_stats["avg_spread"]:.2f} bps')
print(f'  Avg P(hit) at optimal: {bt_stats["avg_hit_prob"]*100:.1f}%')
print(f'  Guardrails triggered: {bt_stats["n_guardrails_triggered"]}/{len(subset)}')

comparison = optimizer.quote_vs_flat(subset, flat_spread_bps=3.0)
print(f"\nOptimizer vs Flat 3bps:")
print(f'  Mean improvement: {comparison["improvement_bps"].mean():.4f} bps/trade')
print(f'  % trades improved: {(comparison["improvement_bps"] > 0).mean()*100:.1f}%')


# ── Step 8: P&L Analysis ─────────────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 8: P&L Analysis (Markout Decomposition)")
print("=" * 60)

from module_c_quoter.markout_pnl import MarkoutAnalyzer

filled = rfqs[rfqs["was_hit"] == True].copy()
analyzer = MarkoutAnalyzer(daily_rate_vol_bps=3.0)

pnl = analyzer.pnl_decomposition(filled)
report = analyzer.summary_report(pnl)

print(f'P&L Summary ({report["n_trades"]} filled trades):')
print(f'  Mean P&L:        {report["total_pnl_bps_mean"]:.2f} bps')
print(f'  Median P&L:      {report["total_pnl_bps_median"]:.2f} bps')
print(f'  Std Dev:         {report["total_pnl_bps_std"]:.2f} bps')
print(f'  % Profitable:    {report["pct_profitable"]:.1f}%')
print(f'  Sharpe Ratio:    {report["sharpe_ratio"]:.2f}')
print(f'  Mean Edge:       {report["edge_mean"]:.2f} bps')
print(f'  Mean Hedge Cost: {report["hedge_cost_mean"]:.2f} bps')


# ── Step 9: Summary Dashboard ────────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 9: Summary Dashboard")
print("=" * 60)

fig, axes = plt.subplots(2, 2, figsize=(16, 12))

# 1. Term structure
tenors = [1, 2, 3, 5, 7, 10, 15, 20, 25, 30]
par_rates = [curve.par_rate(t) * 100 for t in tenors]
axes[0, 0].plot(tenors, par_rates, "o-", color=JPM_COLORS["blue"], linewidth=2, markersize=6)
axes[0, 0].set_xlabel("Maturity (years)")
axes[0, 0].set_ylabel("Par Swap Rate (%)")
axes[0, 0].set_title("USD Par Swap Curve")
axes[0, 0].grid(True, alpha=0.3)

# 2. Portfolio KR01
colors_kr = [JPM_COLORS["blue"] if v >= 0 else JPM_COLORS["red"] for v in port_risk["KR01"]]
axes[0, 1].bar(range(len(port_risk)), port_risk["KR01"], color=colors_kr, alpha=0.8)
axes[0, 1].set_xticks(range(len(port_risk)))
axes[0, 1].set_xticklabels(
    [f"{t:.0f}Y" if t >= 1 else f"{t*12:.0f}M" for t in port_risk.index],
    rotation=45, ha="right", fontsize=7,
)
axes[0, 1].set_title(f'Portfolio KR01 (Net DV01=${port_risk["KR01"].sum():,.0f})')
axes[0, 1].set_ylabel("KR01 ($)")
axes[0, 1].axhline(y=0, color="black", linewidth=0.8)
axes[0, 1].grid(True, alpha=0.3, axis="y")

# 3. Hit rate by segment
hr_seg = rfqs.groupby("client_segment")["was_hit"].mean() * 100
axes[1, 0].barh(hr_seg.index, hr_seg.values, color=JPM_COLORS["green"], alpha=0.8)
axes[1, 0].set_xlabel("Hit Rate (%)")
axes[1, 0].set_title("RFQ Hit Rate by Client Segment")
axes[1, 0].grid(True, alpha=0.3, axis="x")

# 4. P&L decomposition
components = ["edge_bps", "carry_bps", "curve_move_bps", "hedge_cost_bps", "residual_bps"]
means = [pnl[c].mean() for c in components]
labels = ["Edge", "Carry", "Curve\nMove", "Hedge\nCost", "Residual"]
colors_pnl = [JPM_COLORS["green"] if v >= 0 else JPM_COLORS["red"] for v in means]
axes[1, 1].bar(labels, means, color=colors_pnl, alpha=0.8)
axes[1, 1].axhline(y=0, color="black", linewidth=0.8)
axes[1, 1].set_title(f'P&L Decomposition (Total: {pnl["total_pnl_bps"].mean():.2f} bps)')
axes[1, 1].set_ylabel("Mean P&L (bps)")
axes[1, 1].grid(True, alpha=0.3, axis="y")

plt.tight_layout()
plt.suptitle(
    "Project 1: Rates Curve + Pricing + Auto-Quoter",
    y=1.02, fontsize=16, fontweight="bold",
)
fig.savefig(output_dir / "summary_dashboard.png", dpi=150, bbox_inches="tight")
plt.show(block=False)
plt.pause(0.5)


# ── Step 10: C++ Kernel Benchmark ─────────────────────────────────────────────

print("\n" + "=" * 60)
print("  STEP 10: C++ Kernel Benchmark")
print("=" * 60)

import pricing_kernel

print(f"C++ pricing_kernel loaded: {pricing_kernel.__file__}")
n_iterations = 100

t0 = time.perf_counter()
for _ in range(n_iterations):
    _ = bs.bootstrap(instruments, "2024-12-31")
t_cpp = (time.perf_counter() - t0) / n_iterations * 1000

print(f"\nBootstrap Benchmark ({n_iterations} iterations):")
print(f"  C++ kernel: {t_cpp:.2f} ms/iteration")


# ── Done ──────────────────────────────────────────────────────────────────────

print("\n" + "=" * 60)
print("  DEMO COMPLETE")
print("=" * 60)
print("All modules executed successfully (C++ kernel active).")
print("Close the plot windows to exit.")
plt.show()  # block until user closes all plot windows
