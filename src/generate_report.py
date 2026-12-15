"""Render a Markdown research report from the deduped mentions."""
from __future__ import annotations

import datetime as dt
from collections import Counter, defaultdict

from src.config import POLICY_ANGLES, REPORT_OUT, THEME_TAGS
from src.models import Mention
from src.score_relevance import POLICY_EN, SENTI_EN
from src.us_format import now_eastern, us_date, us_month, us_timestamp

DISCLAIMER = (
    "> **Disclaimer:** This report only collects Donald Trump's public statements "
    "that name specific companies, tracked as *attention and policy signals* for "
    "investment research. **Trump's statements are not a recommendation to buy or "
    "sell anything.** There is often a wide gap between what he says and actual "
    "orders, contracts, earnings and valuations, and his positions can reverse. "
    "Verify any investment decision independently against filings, orders, cash "
    "flow, valuation and industry fundamentals. The data is extracted by heuristic "
    "rules and can be wrong; check `exact_quote` and `source_url` before relying on it."
)

# theme -> (possible investment angle, risk) — generic, theme-level, conservative.
_THEME_HINTS: dict[str, tuple[str, str]] = {
    "semiconductor": ("More attention on the chip manufacturing, equipment, materials "
                      "and foundry supply chain",
                      "Long capex payback, slow capacity ramp-up, and geopolitical "
                      "export-control risk"),
    "AI": ("The demand story for AI compute, models, applications and supporting "
           "infrastructure",
           "Valuations already price in high growth; timing of rollout and "
           "monetization is uncertain"),
    "data_center": ("Data centers, power, cooling, networking and the server supply chain",
                    "Power and land bottlenecks, and the risk of overbuilding"),
    "defense": ("Companies that benefit from defense orders and budgets",
                "Depends on government budgets and procurement cycles; high political "
                "uncertainty"),
    "aerospace": ("Aircraft makers, subcontractors and the maintenance supply chain",
                  "Program delays, cost overruns and losses on fixed-price contracts"),
    "energy": ("Energy production, the power grid, nuclear, and oil and gas",
               "Commodity price swings and policy reversals"),
    "manufacturing": ("US manufacturing, reshoring, and related equipment and construction",
                      "Reliance on subsidies, labor costs, and output falling short of plan"),
    "telecom": ("Telecom equipment and network infrastructure",
                "Carrier capex cycles and competitive pressure"),
    "auto": ("Automakers, parts suppliers and the shift to EVs",
             "Cyclical demand, price wars, and subsidies being phased out"),
    "consumer": ("Brand awareness and shifts in consumer demand",
                 "Statements rarely move fundamentals; mostly short-term sentiment or PR"),
    "cloud": ("Cloud computing and enterprise IT spending",
              "Intense competition and heavy capex"),
    "infrastructure": ("Infrastructure materials, engineering and equipment",
                       "Depends on legislative funding and how fast it is spent"),
    "other": ("The mention itself signals policy attention",
              "Investment implications need further confirmation"),
}


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def _clip(text: str, n: int = 90) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def _parse_date(s: str) -> dt.date | None:
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m", "%Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except (ValueError, TypeError):
            continue
    return None


def build_report(mentions: list[Mention], today: dt.date | None = None) -> str:
    today = today or now_eastern().date()  # the run's date in US Eastern time
    total = len(mentions)
    lines: list[str] = []
    add = lines.append

    add("# Trump Company Mention Tracker — Research Report")
    add("")
    add(f"*Generated {us_timestamp()} | Total records: **{total:,}***")
    add("")
    add(DISCLAIMER)
    add("")

    if total == 0:
        add("\n_No records yet. Add sources to `data/sources.yaml` and run the pipeline again._")
        return "\n".join(lines)

    # ---- Mentions over time -------------------------------------------- #
    by_year: Counter = Counter()
    by_month: Counter = Counter()
    for m in mentions:
        d = _parse_date(m.date)
        if d:
            by_year[d.year] += 1
            by_month[f"{d.year}-{d.month:02d}"] += 1
    add("## 1. Mentions over time")
    add("")
    add("**By year:**")
    add("")
    add(_md_table(["Year", "Mentions"],
                  [[y, f"{by_year[y]:,}"] for y in sorted(by_year)]))
    add("")
    add("**By month:**")
    add("")
    add(_md_table(["Month", "Mentions"],
                  [[us_month(mth), f"{by_month[mth]:,}"] for mth in sorted(by_month)]))
    add("")

    # ---- Top 20 companies ---------------------------------------------- #
    comp_counter: Counter = Counter(m.normalized_company_name for m in mentions)
    ticker_of = {m.normalized_company_name: m.ticker_if_public for m in mentions}
    add("## 2. Most-mentioned companies (Top 20)")
    add("")
    add(_md_table(
        ["#", "Company", "Ticker", "Mentions"],
        [[i + 1, name, ticker_of.get(name, "") or "—", f"{cnt:,}"]
         for i, (name, cnt) in enumerate(comp_counter.most_common(20))],
    ))
    add("")

    # ---- Sentiment ----------------------------------------------------- #
    senti = Counter(m.sentiment_toward_company for m in mentions)
    add("## 3. Sentiment (sentiment_toward_company)")
    add("")
    add(_md_table(["Sentiment", "Count", "Share"],
                  [[SENTI_EN.get(s, s), f"{senti[s]:,}", f"{senti[s] / total:.0%}"]
                   for s in ("positive", "negative", "neutral", "mixed")
                   if senti[s]]))
    add("")

    # ---- Themes -------------------------------------------------------- #
    theme_counter: Counter = Counter()
    for m in mentions:
        for t in m.theme_tags:
            theme_counter[t] += 1
    add("## 4. Themes (theme_tags)")
    add("")
    add(_md_table(["Theme", "Count"],
                  [[t, f"{theme_counter[t]:,}"] for t in THEME_TAGS if theme_counter[t]]))
    add("")

    # ---- Policy angles ------------------------------------------------- #
    policy_counter = Counter(m.policy_angle for m in mentions)
    add("## 5. Policy angles (policy_angle)")
    add("")
    add(_md_table(["Policy angle", "Count"],
                  [[POLICY_EN.get(p, p), f"{policy_counter[p]:,}"] for p in sorted(POLICY_ANGLES)
                   if policy_counter[p]]))
    add("")

    # ---- Last 30 days -------------------------------------------------- #
    cutoff = today - dt.timedelta(days=30)
    first_seen: dict[str, dt.date] = {}
    for m in mentions:
        d = _parse_date(m.date)
        if not d:
            continue
        if m.normalized_company_name not in first_seen or d < first_seen[m.normalized_company_name]:
            first_seen[m.normalized_company_name] = d
    recent = sorted(
        [(name, d) for name, d in first_seen.items() if d >= cutoff],
        key=lambda x: x[1], reverse=True,
    )
    add(f"## 6. Companies first mentioned in the last 30 days (as of {us_date(today)})")
    add("")
    if recent:
        add(_md_table(["Company", "First mentioned"], [[n, us_date(d)] for n, d in recent]))
    else:
        add("_No newly mentioned companies in the last 30 days._")
    add("")

    # ---- High investment relevance ------------------------------------- #
    high = sorted(
        [m for m in mentions if m.investment_relevance_score >= 4],
        key=lambda m: (m.investment_relevance_score, m.date or ""), reverse=True,
    )
    add("## 7. High investment relevance (investment_relevance_score 4+)")
    add("")
    if high:
        add(_md_table(
            ["Date", "Company", "Ticker", "Score", "Sentiment", "Policy angle",
             "Quote (excerpt)", "Source"],
            [[us_date(m.date), m.normalized_company_name, m.ticker_if_public or "—",
              m.investment_relevance_score,
              SENTI_EN.get(m.sentiment_toward_company, m.sentiment_toward_company),
              POLICY_EN.get(m.policy_angle, m.policy_angle), _clip(m.exact_quote),
              f"[link]({m.source_url})" if m.source_url else "—"]
             for m in high],
        ))
    else:
        add("_No records scored 4 or higher yet._")
    add("")

    # ---- Per-company summary ------------------------------------------- #
    add("## 8. Company summaries")
    add("")
    per_company: dict[str, list[Mention]] = defaultdict(list)
    for m in mentions:
        per_company[m.normalized_company_name].append(m)

    for name in sorted(per_company,
                       key=lambda n: (-len(per_company[n]), n)):
        recs = sorted(per_company[name], key=lambda m: m.date or "")
        sample = recs[0]
        tk = sample.ticker_if_public or "not listed / unknown"
        status = sample.company_status
        themes = sorted({t for m in recs for t in m.theme_tags})
        policies = sorted({m.policy_angle for m in recs if m.policy_angle != "unknown"})
        sentiments = sorted({m.sentiment_toward_company for m in recs})
        max_rel = max(m.investment_relevance_score for m in recs)

        lead_bits, risk_bits = [], []
        for t in themes:
            hint = _THEME_HINTS.get(t)
            if hint:
                lead_bits.append(hint[0])
                risk_bits.append(hint[1])
        # de-dup while preserving order
        lead = "; ".join(dict.fromkeys(lead_bits)) or "The mention itself signals policy attention"
        risk = "; ".join(dict.fromkeys(risk_bits)) or "Investment implications need further confirmation"

        n = len(recs)
        add(f"### {name} ({tk}, {status})")
        add("")
        add(f"- **Mentions / dates:** {n:,} {'mention' if n == 1 else 'mentions'}, "
            f"{us_date(recs[0].date)} to {us_date(recs[-1].date)}")
        add(f"- **Context and sentiment:** "
            f"{', '.join(SENTI_EN.get(x, x) for x in sentiments)}; "
            f"themes: {', '.join(themes) or 'other'}")
        add(f"- **Policy angle:** {', '.join(_en_policies(policies)) or 'Not clear yet'}")
        add(f"- **Possible investment angle:** {lead} (highest relevance score {max_rel}/5)")
        add(f"- **Risks:** {risk}")
        add("- **Representative quotes:**")
        for m in recs[:3]:
            url = f" — [source]({m.source_url})" if m.source_url else ""
            add(f"  - {us_date(m.date)}: \u201c{_clip(m.exact_quote, 160)}\u201d{url}")
        add("")

    add("---")
    add("")
    add(DISCLAIMER)
    add("")
    return "\n".join(lines)


def _en_policies(policies: list[str]) -> list[str]:
    return [POLICY_EN.get(p, p) for p in policies]


def write_report(mentions: list[Mention], path=REPORT_OUT) -> str:
    text = build_report(mentions)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text
