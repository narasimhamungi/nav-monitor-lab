"""Build the one-page overview (docs/overview.pdf, docs/overview.png) from outputs/sample/.

Every number on the page is read from the files `navmon run` writes. The loan terms are
assumptions; the holdings and sponsor records are public data.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from _page import BAD, BLUE, GOOD, INK2, M, ORANGE, W, Page

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "sample"
REPO_URL = "github.com/narasimhamungi/pe-nav-loan-monitor"


def main() -> None:
    rec = json.loads((OUT / "recommendation.json").read_text())
    man = json.loads((OUT / "run_manifest.json").read_text())
    sizing = pd.read_csv(OUT / "sizing_candidates.csv")
    runoff = pd.read_csv(OUT / "runoff.csv")
    bt = pd.read_csv(OUT / "backtest_summary.csv").set_index("item")["value"]
    pace = pd.read_csv(OUT / "exit_pace_calibration.csv").set_index("window")
    prop = rec["proposed"]
    ltv0 = prop["opening_ltv"]
    nav = prop["loan"] / ltv0
    base_pace = float(pace.loc["base case", "pace_per_year"])
    conds = [f for f in rec["flags"] if f["severity"] == "condition"]
    beta, mae_stale, mae_full = float(bt["beta_in_sample"]), float(bt["mae_no_adjustment"]), float(bt["mae_full_pass_through"])
    fail_next = sizing[~sizing["passed_all_tests"].astype(bool)].sort_values("opening_ltv")

    p = Page("NAV loan on a listed private equity portfolio",
             "Underwrites and monitors an illustrative NAV loan on NB Private Equity Partners' published portfolio: "
             "monthly holdings from the UK regulatory archive, sponsors' track records from CalPERS' public disclosure, "
             "a loan sized and stressed with fund-finance-stress-models, stale marks rolled forward with listed "
             "markets, and an exit pace calibrated from cash the vehicle reports receiving.")
    y = p.flow(["Monthly holdings\n(UK regulatory\narchive)", "Sponsor track\nrecords (CalPERS)",
                "Eligible NAV and\nconcentration\nlimits", "Size and stress\nthe loan at\n10-25% LTV",
                "Roll marks forward;\nbacktest on\nown history", "Memo with a\nrule-based\nrecommendation"], p.y0)
    y = p.tiles([(f"{ltv0:.0%} LTV", f"${prop['loan']:,.1f}m loan proposed:\n{rec['verdict'].lower()}"),
                 (f"{base_pace:.1%}", "exit pace a year, calibrated\nfrom reported cash received"),
                 (f"{beta:.2f}", "fitted pass-through of listed\nmoves to private marks"),
                 (f"{len(conds)}", "conditions attached,\neach with its observed number")], y + 5)

    # chart 1: LTV path at base pace
    a1 = p.chart(M + 8, y + 13, 78, 42, "LTV through repayment at the base exit pace (%)")
    for ltv, colr in ((ltv0, BLUE), (fail_next["opening_ltv"].iloc[0] if len(fail_next) else None, ORANGE)):
        if ltv is None:
            continue
        d = runoff[(runoff["opening_ltv"].round(3) == round(ltv, 3)) & (runoff["case"] == "base")]
        a1.plot(d["quarter"], d["ltv_end"] * 100, color=colr, lw=2, label=f"opening LTV {ltv:.0%}")
        a1.text(d["quarter"].iloc[-1], d["ltv_end"].iloc[-1] * 100 + 0.6,
                "repaid" if d["loan_end"].iloc[-1] < 1e-6 else f"{d['loan_end'].iloc[-1]:.1f}m unpaid", fontsize=6.1,
                color=INK2, ha="right")
    a1.set_xlabel("quarter", fontsize=6.3)
    a1.legend(fontsize=6.1, frameon=False)
    a1.set_ylim(0, None)

    # chart 2: mark-to-market errors
    a2 = p.chart(130, y + 13, W - M - 130, 42, "Average error per quarter vs reported marks (%)", grid="x")
    errs = [("Full pass-through", mae_full, BAD), ("Stale marks", mae_stale, BLUE),
            (f"Fitted, beta {beta:.2f}", float(bt["mae_fitted_in_sample"]), GOOD),
            ("Fitted, walk-forward", float(bt["mae_walk_forward"]), GOOD)][::-1]
    for i, (lab, v, colr) in enumerate(errs):
        a2.barh(i, v * 100, color=colr, height=0.55)
        a2.text(v * 100 + 0.1, i, f"{v:.1%}", va="center", fontsize=6.2)
    a2.set_yticks(range(len(errs)), [e[0] for e in errs], fontsize=6.3)
    a2.set_xlim(0, mae_full * 100 * 1.3)
    a2.tick_params(axis="y", length=0)
    a2.spines["left"].set_visible(False)
    a2.set_xlabel(f"{int(bt['n_observations'])} company observations, {int(bt['n_periods'])} valuation cycles",
                  fontsize=6.0)

    # tests and conditions
    y2 = y + 13 + 42 + 14
    p.heading(f"Tests at {ltv0:.0%} opening LTV", M, y2, size=8.5)
    rows = [["Pass" if t["passed"] else "Fail", t["test"], t["detail"]] for t in prop["tests"]]
    ty = p.table(M, y2 + 5, [("", 0, "l"), ("Test", 12, "l"), ("Result", 72, "l")], rows, row_h=4.8, size=6.3)
    p.heading("Conditions", M, ty + 4, size=8.5)
    rows = [[f["title"], f["observed"].split(";")[0], f["threshold"].split(";")[0][:44]] for f in conds]
    ty = p.table(M, ty + 9, [("Condition", 0, "l"), ("Observed", 74, "l"), ("Policy", 140, "l")], rows, row_h=4.8, size=6.1)
    y3 = ty + 5

    paras = [
        f"Proceed at {ltv0:.0%}: ${prop['loan']:,.1f}m against eligible NAV of ${nav:,.1f}m. "
        + (f"{fail_next['opening_ltv'].iloc[0]:.0%} fails {fail_next['failed_tests'].iloc[0].lower()}." if len(fail_next) else ""),
        f"The exit pace is calibrated, not assumed: {pace.loc['12 months', 'pace_per_year']:.1%} a year over 12 months, "
        f"{pace.loc['24 months', 'pace_per_year']:.1%} over 24 and {pace.loc['all', 'pace_per_year']:.1%} since "
        f"{pace.loc['all', 'start'][:7]}. The base case takes the lowest, by a rule fixed before the figures were computed.",
        f"Passing listed-market moves through to private marks in full is the worst option: {mae_full:.1%} average error a "
        f"quarter against {mae_stale:.1%} for carrying stale marks. {bt['verdict'][0].upper() + bt['verdict'][1:]}.",
    ]
    p.heading("What the run concludes", M, y3, size=9.5)
    end = p.bullets(paras, y3 + 6.5, width=130, size=7.2)
    p.footer(f"Data: holdings as of {man['snapshot_as_of']}, sponsor records as of {man['track_record_as_of']}, prices to "
             f"{man['prices_to']}, inputs hashed in run_manifest.json. Loan terms are assumptions, not market terms. Not a "
             f"rating, valuation or advice. Built by scripts/build_overview.py from outputs/sample/. {REPO_URL}", end)
    p.save(ROOT / "docs")


if __name__ == "__main__":
    main()
