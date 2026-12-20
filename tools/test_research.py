"""Fixed retrieval questions for the December 20, 2026 release.

Run `python3 -m unittest -v tools.test_research` after building data/v1.
Tests read only public JSON. No browser, network access or private inputs required.
When issuing a new snapshot, keep historical answers pinned and review the current
reference answers against filings and the new editorial release before changing them.
"""

import json
import unittest
from datetime import datetime
from statistics import median
from pathlib import Path
from urllib.parse import urlparse


PUBLIC = Path(__file__).resolve().parents[1] / "data/v1"


def read(name):
    return json.loads((PUBLIC / (name + ".json")).read_text(encoding="utf-8"))


class ResearchRetrieval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read("manifest")
        cls.release = read("snapshots/2026-12-20")
        cls.current = read("snapshots/2026-12-20-r3")
        cls.weekly = read("events/weekly/2026-12-18/r1")
        cls.prior = read("snapshots/2026-12-17")
        cls.rankings = read("rankings")
        cls.rows = cls.rankings["rankings"]
        cls.changes = read("changes")["changes"]
        cls.history = read("history")
        cls.stocks = {s["ticker"]: read("stocks/" + s["ticker"]) for s in cls.manifest["stocks"]}

    def test_01_dates(self):
        """What dates distinguish the review cutoff and the last US close?"""
        self.assertEqual(self.manifest["as_of"], "2026-12-20")
        self.assertEqual(self.manifest["quote_date"], "2026-12-18")
        self.assertEqual(self.manifest["research_cutoff"], self.current["research_cutoff"])
        self.assertEqual(self.manifest["score_cutoff"], self.release["research_cutoff"])
        self.assertGreater(self.manifest["research_cutoff"], self.manifest["score_cutoff"])
        self.assertEqual(self.current["strict_scoring"], self.release["strict_scoring"])
        self.assertEqual(self.current["quotes"], self.release["quotes"])
        for s in self.stocks.values():
            self.assertEqual(s["annual_estimate"]["observed_at"], self.manifest["score_cutoff"])
        self.assertEqual(self.history["price_cutoff"], self.manifest["quote_date"])

    def test_02_leaders(self):
        """Who leads the rankings and how is the 84-point tie resolved?"""
        self.assertEqual([(r["ticker"], r["score"]) for r in self.rows[:4]],
                         [("TSM", 87), ("AMAT", 86), ("LRCX", 84), ("KLAC", 84)])
        self.assertLess(self.stocks["LRCX"]["quote"]["forward_pe"], self.stocks["KLAC"]["quote"]["forward_pe"])

    def test_03_entries(self):
        """How many stocks pass the threshold and how many clear every entry check?"""
        self.assertEqual(self.rankings["threshold"], 82)
        self.assertEqual(sum(r["score"] >= 82 for r in self.rows), 5)
        self.assertEqual([r["ticker"] for r in self.rows if r["fresh_entry"]], [])
        self.assertEqual(self.release["rankings"]["actionable_buys"], [])

    def test_04_factors(self):
        """Can every conviction score be reconstructed from its six factors?"""
        weights = self.rankings["weights"]
        self.assertEqual((len(weights), sum(weights.values()), len(self.rows)), (6, 100, 12))
        for row in self.rows:
            with self.subTest(ticker=row["ticker"]):
                values = row["factors"]
                self.assertTrue(all(0 <= values[k] <= cap for k, cap in weights.items()))
                self.assertEqual(sum(values[k] for k in weights), row["score"])
                self.assertEqual(self.stocks[row["ticker"]]["score"], row["score"])

    def test_05_avgo(self):
        """Why did Broadcom stay at 81 despite a factor revision on December 17?"""
        event = next(c for c in self.changes if c["ticker"] == "AVGO" and c["type"] == "editorial_review"
                     and c["observed_at"].startswith("2026-12-17"))
        self.assertEqual((event["previous_score"], event["score"]), (81, 81))
        self.assertEqual(event["factor_changes"], {"financial_quality_and_positioning_risk": -1,
                                                   "evidence_integrity_and_uncertainty": 1})
        self.assertIn("FY26 10-K", event["source_ids"])
        self.assertIn("/1730168/000173016826000094/", event["sources"]["FY26 10-K"])

    def test_06_amat(self):
        """Was the AMAT regular close inside the 16× limit, and what was the earlier premarket price?"""
        now = self.stocks["AMAT"]["review"]["valuation"]
        prior = self.prior["strict_scoring"]["reviews"]["AMAT"]["valuation"]
        self.assertEqual((now["reference_date"], now["session"], now["reference_close"]),
                         ("2026-12-18", "regular_close", 328.26))
        self.assertEqual((prior["reference_close"], prior["morning_date"], prior["morning_price_usd"]),
                         (304.90, "2026-12-17", 316.86))
        limit = self.release["valuation_checks"]["AMAT"]["sensitivity"]["price_at_16x"]
        self.assertEqual((limit, now["forward_pe"]), (310.04, 16.94))
        self.assertAlmostEqual(16 * now["reference_close"] / now["forward_pe"], limit, places=2)
        self.assertGreater(now["reference_close"], limit)

    def test_07_mu_actual(self):
        """What did Micron report for fiscal Q1 sales and GAAP EPS?"""
        mu = self.stocks["MU"]
        quarter = mu["financials"]["quarters"][0]
        self.assertEqual((quarter["period"], quarter["revenue_m"], quarter["eps"]), ("Q1 2027", 63613, 41.19))
        self.assertEqual(mu["review"]["latest_quarter"]["end"], "2026-12-03")
        self.assertEqual(mu["review"]["latest_quarter"]["revenue_m"], quarter["revenue_m"])

    def test_08_mu_guidance(self):
        """What is Micron’s issuer guidance for Q2, separate from the annual analyst estimate?"""
        mu = self.stocks["MU"]
        guide = mu["review"]["guidance_check"]
        self.assertEqual(guide["next_quarter_midpoint_m"], 68000)
        self.assertIn("$43.15", self.release["filing_screen"]["MU"]["next_guide"])
        estimate = mu["annual_estimate"]
        self.assertEqual((estimate["kind"], estimate["sales_m"]), ("analyst_estimate", 277640))
        average = (estimate["sales_m"] - guide["reported_fiscal_ytd_m"] - 68000) / 2
        self.assertEqual((guide["required_quarterly_average_m"], average), (73013.5, 73013.5))

    def test_09_mu_evidence(self):
        """Which Micron filings support the earnings announcement and the subsequent quarterly filing?"""
        mu = self.stocks["MU"]
        event = next(e for e in mu["events"] if e["period"] == "FY2027-Q1")
        release, filing = event["release"], event["filing"]
        self.assertEqual((release["form"], release["exhibit"], release["filed_on"]), ("8-K", "99.1", "2026-12-17"))
        self.assertEqual((filing["form"], filing["filed_on"]), ("10-Q", "2026-12-18"))
        self.assertNotEqual(release["accession"], filing["accession"])
        self.assertEqual(mu["review"]["sources"]["10-Q"], filing["document_url"])
        self.assertIn(release["document_url"], self.release["filing_screen"]["MU"]["sources"])

    def test_10_cash(self):
        """How much of Micron’s profit became cash after gross investment?"""
        cash = self.stocks["MU"]["review"]["cash_flow"]
        after = cash["operating_cash_m"] - cash["capital_spending_m"]
        self.assertEqual((after, cash["cash_after_capex_m"]), (35038, 35038))
        self.assertEqual(round(100 * after / cash["net_income_m"], 2), 74.22)
        self.assertEqual(cash["after_capex_to_profit_percent"], 74.22)
        self.assertIn("36.515", cash["comparability_note"])

    def test_11_currency(self):
        """What currencies apply to TSMC’s ADR, statements, analyst estimates and guidance?"""
        tsm = self.stocks["TSM"]
        self.assertEqual((tsm["quote_currency"], tsm["financials"]["currency"]), ("USD", "TWD"))
        self.assertEqual((tsm["annual_estimate"]["currency"], tsm["annual_estimate"]["sales_m"]), ("TWD", 5590000))
        self.assertEqual((tsm["review"]["cash_flow"]["currency"], tsm["review"]["guidance_check"]["currency"]), ("NT$", "$"))
        self.assertIn("/1046179/", tsm["review"]["sources"]["6-K"])

    def test_12_foreign_issuer(self):
        """Where are ASML’s euro sales and foreign-issuer reports documented?"""
        asml = self.stocks["ASML"]
        self.assertEqual((asml["quote_currency"], asml["financials"]["currency"]), ("USD", "EUR"))
        self.assertEqual(asml["review"]["latest_quarter"]["revenue_m"], 11662)
        self.assertEqual(asml["annual_estimate"]["currency"], "EUR")
        self.assertTrue({"6-K", "20-F"} <= asml["review"]["sources"].keys())

    def test_13_estimates(self):
        """How much did the observed annual sales estimates change for MU and AMAT?"""
        for ticker, delta in [("MU", 1930), ("AMAT", -30)]:
            forecast = self.stocks[ticker]["annual_estimate"]
            self.assertEqual(forecast["change_m"], delta)
            self.assertEqual(forecast["sales_m"] - forecast["previous_sales_m"], delta)
            self.assertEqual(forecast["previous_observation"], self.prior["research_cutoff"])
            self.assertEqual(forecast["source"], self.stocks[ticker]["review"]["sources"]["Analyst estimates"])

    def test_14_control_risk(self):
        """Why does NVIDIA remain below the entry threshold?"""
        nvda = self.stocks["NVDA"]["review"]
        self.assertEqual(nvda["score"], 70)
        self.assertIn("material weaknesses", nvda["score_rationale"].lower())
        self.assertIn("/1045810/", nvda["sources"]["10-Q"])
        self.assertFalse(nvda["fresh_entry"])

    def test_15_valuation(self):
        """At an unchanged price, what happens to LRCX forward P/E if expected EPS drops 20%?"""
        data = self.stocks["LRCX"]["review"]["valuation"]
        self.assertEqual((data["forward_pe"], data["pe_at_20pct_estimate_cut"]), (19.20, 24.0))
        self.assertAlmostEqual(data["forward_pe"] / 0.8, data["pe_at_20pct_estimate_cut"])

    def test_16_ten_year(self):
        """What revenue would Credo need for 10× under the stated margins, multiple and dilution?"""
        model = self.stocks["CRDO"]["ten_year"]
        self.assertEqual(model["reference_price"], 102.41)
        eps = model["reference_price"] * 10 / model["terminal_pe"]
        sales = eps * model["assumed_terminal_diluted_shares_m"] / 1000 / model["assumed_terminal_net_margin"]
        self.assertAlmostEqual(model["required_revenue_b"], sales)
        self.assertGreater(sales, model["required_revenue_b_no_dilution"])

    def test_17_unscored(self):
        """Are comparison-only and long-term-only companies distinguishable from scored names?"""
        for ticker, coverage in [("TXN", "comparison"), ("ONTO", "ten_year")]:
            company = self.stocks[ticker]
            self.assertEqual(company["coverage"], coverage)
            self.assertIn("conviction_score", company["missing"])
            self.assertIsNone(company["score"])
            self.assertIsNone(company["review"])

    def test_18_watchlists(self):
        """How is a skipped buy list distinguished from a simultaneous research priority?"""
        records = [o for o in self.history["observations"] if o["snapshot_date"] == "2026-12-20"]
        self.assertEqual([o["ticker"] for o in records if o["skipped"]], ["NONE"])
        self.assertFalse(any("windows" in o for o in records if o["skipped"]))
        self.assertEqual({o["ticker"] for o in records if o["list"] == "Short term"}, {"AMAT", "TSM", "LRCX"})

    def test_19_returns(self):
        """Does the June 1 KLA comparison account for both splits, shared sessions and pending windows?"""
        row = next(o for o in self.history["observations"] if o["ticker"] == "KLAC" and o["snapshot_date"] == "2026-06-01")
        prices = self.history["prices"]
        self.assertEqual([prices["splits"][s]["ratio"] for s in ("KLAC", "SOXX")], ["10:1", "3:1"])
        six = row["windows"]["6m"]
        start, end = row["start_date"], six["end_date"]
        self.assertEqual((start, end), ("2026-06-02", "2026-12-02"))
        self.assertEqual(prices["closes"]["KLAC"][start], 204.52)
        for symbol, key in [("KLAC", "return_pct"), ("SOXX", "soxx_pct"), ("SPY", "spy_pct")]:
            bars = prices["closes"][symbol]
            self.assertAlmostEqual(six[key], 100 * (bars[end] / bars[start] - 1), places=4)
        self.assertEqual(row["windows"]["12m"]["status"], "pending")

    def test_20_sources(self):
        """Can an agent follow the stock links and identify a filing for every scored issuer?"""
        for record in self.manifest["stocks"]:
            ticker = record["ticker"]
            with self.subTest(ticker=ticker):
                company = self.stocks[ticker]
                self.assertEqual(urlparse(record["json"]).path, f"/data/v1/stocks/{ticker}.json")
                self.assertEqual(urlparse(record["url"]).path, "/stocks/" + ticker.lower())
                self.assertEqual(company["ticker"], ticker)
                if record["score"] is not None:
                    urls = company["review"]["sources"].values()
                    self.assertTrue(any(urlparse(url).hostname == "www.sec.gov" and
                                        f'/data/{int(record["cik"])}/' in url for url in urls))
                    self.assertTrue(all(url.startswith("https://") for url in urls))


    def test_weekly_comparisons(self):
        """Can each return and volume multiple be reconstructed independently?"""
        rows = self.weekly["market"]
        self.assertEqual(set(rows), set(self.stocks) | {"SPY", "SOXX"})
        for t, row in rows.items():
            for key, start in [("session_pct","previous_close_usd"), ("week_pct","week_start_usd"),
                               ("sessions_20_pct","start_20_sessions_usd")]:
                self.assertAlmostEqual(row[key], 100*(row["close_usd"]/row[start]-1), places=4)
            if t in self.stocks:
                stock = self.stocks[t]
                p = stock["price_history"]
                self.assertEqual(p["dates"][-6], "2026-12-11")
                self.assertEqual(p["dates"][-21], "2026-11-19")
                self.assertEqual(p["close"][-6], row["week_start_usd"])
                self.assertEqual(p["close"][-21], row["start_20_sessions_usd"])
                self.assertEqual(row["source_url"], p["source_url"])
                self.assertAlmostEqual(row["relative_volume"], p["volume"][-1]*20/sum(p["volume"][-21:-1]), places=4)
                self.assertEqual(stock["weekly_review"]["week_pct"],row["week_pct"])
        returns = [rows[t]["week_pct"] for t in self.stocks]
        self.assertEqual(sum(v > 0 for v in returns), 29)
        self.assertEqual(sum(v > rows["SOXX"]["week_pct"] for v in returns), 10)
        self.assertAlmostEqual(median(returns), self.weekly["breadth"]["week"]["median_pct"], places=4)
        self.assertEqual(round(rows["SOXX"]["week_pct"],2), 11.21)
        self.assertEqual(round(rows["SPY"]["week_pct"],2), 3.13)

    def test_weekly_evidence(self):
        self.assertEqual(self.weekly["research_cutoff"],self.manifest["research_cutoff"])
        self.assertEqual(self.weekly["price_date"],self.manifest["quote_date"])
        self.assertEqual(self.current["revision"]["previous"],self.current["score_snapshot"])
        self.assertEqual(self.changes[0]["record"],self.manifest["endpoints"]["weekly_review"])
        for t, s in self.stocks.items():
            f = self.weekly["latest_filings"][t]
            self.assertEqual(s["latest_filing"], f)
            self.assertIn(f'/data/{int(s["cik"])}/', f["url"])
            self.assertIn(f["accession"].replace("-", ""), f["url"])
            self.assertLessEqual(datetime.fromisoformat(f["accepted_at"]), datetime.fromisoformat(f["checked_at"]))
            self.assertLessEqual(datetime.fromisoformat(f["checked_at"]), datetime.fromisoformat(self.manifest["research_cutoff"]))
        for story in self.weekly["news"]:
            for ticker in story["tickers"]:
                self.assertIn(story,self.stocks[ticker]["news"])
        mix = self.current["market_updates"]["MU"]["product_mix"]
        self.assertEqual(sum(mix[k] for k in ["dram_m_usd","nand_m_usd","other_m_usd"]), 63613)


if __name__ == "__main__":
    unittest.main(verbosity=2)
