# ATLAS V3 News and Context Reference

Version 1.0 • Prepared 30 November 2026 IST • Pending final user review

This is the manually maintained context pack for the News component. It supplies January–November history, the initial watchlist and annual price context. The weekly Groq model may read relevant sections but must never edit this pack or its stored annual/monthly records. Python and database permissions enforce that rule.

## Coverage and use

- Historical news researched through **29 November 2026**. January–October are completed calendar months; narratives remain review drafts until approved. November is **provisional**.
- EIA prices refreshed for this pack; latest available observation remains **24 November 2026**. Do not label November complete or invent the missing dates.
- Historical narratives use hindsight. They must not be used as contemporaneous inputs for earlier forecast backtests.
- These are WTI **spot** observations, not volume-rolled CL futures or intraday bars. They provide context, not training input for the market component.
- No future month is included and no context is automatically rolled forward as approved.

## Annual price context

![2026 monthly WTI average and daily spot range](assets/monthly_wti_2026.png)

The line is the arithmetic mean of available daily observations. Shading is the minimum and maximum of those daily spot observations in each month; it is **not** an intraday trading range, a confidence band or a prediction. No missing prices were interpolated. November's dashed segment marks incomplete coverage.

| Month | Mean $/bbl | Lowest daily spot | Highest daily spot | Observations | Mean change vs prior month | First → last $/bbl |
|---|---:|---:|---:|---:|---:|---|
| 2026-01 | 60.04 | 56.01 | 64.77 | 20 | +3.6% | 57.21 → 64.50 |
| 2026-02 | 64.51 | 61.60 | 66.96 | 19 | +7.4% | 61.60 → 66.96 |
| 2026-03 | 91.38 | 71.13 | 104.69 | 22 | +41.7% | 71.13 → 102.86 |
| 2026-04 | 100.32 | 85.91 | 114.58 | 21 | +9.8% | 101.90 → 108.64 |
| 2026-05 | 102.13 | 91.16 | 112.25 | 20 | +1.8% | 105.38 → 91.16 |
| 2026-06 | 84.81 | 70.30 | 99.76 | 21 | -17.0% | 95.96 → 70.56 |
| 2026-07 | 80.46 | 69.60 | 93.08 | 22 | -5.1% | 69.74 → 86.16 |
| 2026-08 | 83.90 | 76.78 | 89.75 | 21 | +4.3% | 81.96 → 87.03 |
| 2026-09 | 97.31 | 85.23 | 107.02 | 21 | +16.0% | 91.48 → 97.18 |
| 2026-10 | 102.07 | 94.99 | 110.01 | 22 | +4.9% | 99.77 → 107.56 |
| 2026-11* | 90.43 | 81.42 | 100.06 | 17 | -11.4% | 100.06 → 82.24 |

*November covers 2–24 November, 17 observations. The mean comparison is partial November versus full October. January compares with December 2025 (mean $57.972273/bbl). These mean changes are not month-end investment returns. The CSV includes exact observation dates and a separate first-to-last percentage change.*

**Calculation:** mean = sum of available prices / observation count; low = minimum; high = maximum; mean change = 100 × (current monthly mean / previous monthly mean − 1). Do not attribute these movements to an individual event without supporting evidence.

## Month-by-month event record

At most three selected developments per month. “Upward/downward” refers to the described mechanism or attributed response, not a calibrated forecast. Shared mechanisms can affect Brent and WTI differently.

### January — supply disruptions and risk premium

1. U.S. cold-weather disruption and Kazakhstan outages tightened supply while cold weather supported consumption. EIA connected these disruptions with rising crude prices. Direction: upward pressure; WTI rose from $57.21 to $64.50 within the month. [8]

2. Rising tensions with Iran added supply-risk concerns. This supported prices despite the prevailing expectation of ample global supply. Direction: upward risk premium, not evidence that physical losses had already occurred. [8]

### February — escalation before the supply shock

1. Middle East conflict risk continued to lift prices before military action began on 28 February. WTI’s February observations end on 27 February, so the subsequent surge must not be attributed to February’s recorded closing price. Direction: upward risk premium, with the realised shipping shock principally in March. [9,10]

2. OPEC+ reaffirmed flat first-quarter production plans on 1 February. This limited prospective additions but did not eliminate oversupply expectations. Direction: potentially supportive relative to an increase; a separate event-specific WTI reaction is not established. [8]

### March — Hormuz disruption and emergency mitigation

1. Military action and avoidance of the Strait of Hormuz disrupted exports and forced production shut-ins. Both benchmarks rose sharply; EIA reported a stronger response in Brent than WTI. Direction: upward supply pressure. [9,10]

2. Strategic-stock release plans and U.S. inventory availability moderated WTI’s relative response. Direction: downward offset to the supply shock, not an overall falling-price month. The two mechanisms should remain distinct. [9]

### April — scarce near-term barrels

1. Continued shipping disruption and shut-ins tightened immediately deliverable supply. EIA reported Brent spot reaching $138/b on 7 April and a wide spot–futures gap; this was not a WTI price. Direction: upward physical scarcity pressure with substantial volatility; WTI’s monthly mean increased. [11]

### May — disruption followed by a reversal in expectations

1. Continued disruption sustained scarce supply and high prices early in the month. Direction: upward pressure, although the month was not a one-way rally. [12]

2. Negotiation and reopening expectations gained influence from mid-May into June, lowering Brent prices despite inventory draws. Direction: downward repricing of future supply risk. WTI’s first-to-last observation fell even though its monthly mean exceeded April’s. [12]

### June — agreement and shipping recovery

1. A mid-June U.S.–Iran agreement and increased tanker movements improved expected supply availability; prices declined. Direction: downward risk-premium and supply pressure. WTI’s mean fell to $84.81. EIA sources date the agreement to 17 and 18 June respectively; retain this date discrepancy and use “mid-June” rather than invent exact intraday alignment. [12,13]

### July — renewed disruption after the June relief

1. Renewed attacks on Hormuz shipping reduced flows and revived risk concerns. Direction: upward within-month repricing; WTI recovered from $69.74 to $86.16, even though its monthly mean remained below June’s. [14]

2. Threats to Saudi exports through Bab el-Mandeb endangered a bypass route. Direction: additional upward logistics risk; EIA distinguished the threat from confirmed additional production shut-ins. [14]

### August — constraints on Iranian and Saudi exports

1. Renewed restrictions on Iranian exports, sanctions and tanker attacks constrained supply. EIA associated these conditions with higher prices and greater shut-ins. Direction: upward pressure; WTI’s monthly mean rose. [15]

2. Attacks affecting Saudi Red Sea exports reduced the usefulness of the Hormuz bypass and pushed shipments toward longer routes. Direction: upward transport/supply pressure; related to, but not independent of, the wider conflict. [15]

### September — wider infrastructure risk and less cushioning

1. Escalation involving tankers, Saudi pumping stations and Russian export infrastructure increased supply concerns. EIA reported Brent futures moving above $100/b again on 9 September. Direction: upward pressure; WTI’s mean also increased. [16]

2. Recovering Chinese imports and slower U.S. strategic-stock releases reduced earlier demand/supply cushions. Direction: supportive to prices, alongside the conflict; not an isolated causal attribution. [16]

### October — tight buffers despite improving flows

1. Tanker attacks and depleted inventories kept physical markets tight. EIA also identified recovering consumption and high refinery activity as support. Direction: upward pressure; WTI’s mean rose to $102.07. [17,18]

2. Restarted Saudi pipeline capacity and alternative shipping arrangements improved supply toward late October. Direction: downward counterpressure that became clearer in early November; avoid describing all October developments as bullish. [17]

### November — provisional, news through 29 November

1. Improving Middle East flows and expected additional strategic releases eased supply concerns. Direction: downward pressure during much of the month; the available WTI mean through 24 November is $90.43. [18]

2. Renewed tanker and Saudi infrastructure attacks restored supply-risk concerns late in the month. Reuters reported Brent gaining about 3% during the week ending 27 November while WTI lost 0.9%. Direction: upward risk pressure, but a mixed benchmark response—not proof that WTI rose. [19]

3. OPEC policy remained unresolved for the subsequent period: the 1 November statement retained December production levels; the 29 November statement deferred further production-level deliberations. Direction: uncertain policy context; no post-announcement WTI response is claimed at this cutoff. [20,21]

## Initial monthly watchlist

As of 29 November; proposed overall context: **mixed**. This is not a permanently valid direction. Keep review dates visible and review after major developments as well as month-end.

- **Hormuz and alternative routes:** More verified flows ease supply pressure; attacks or blocked routes add risk. Watch: Actual tanker/production evidence, not only diplomatic headlines. [17,18]
- **Middle East/Russian infrastructure security:** Disruption may tighten crude or products; effects differ by location and product. Watch: Confirmed outage duration, lost volumes and restoration. [16,19]
- **OPEC production policy:** Restraint can support prices; increased effective supply can weigh on them. Current future targets need confirmation. Watch: New official decisions; do not preserve pre-meeting speculation as settled policy. [20,21]
- **Strategic releases, demand and rebuilding stocks:** Additional supply can ease pressure; replenishment demand could later offset it. Watch: Delivered rather than announced volumes, current demand evidence and inventory trajectory. [18]

## Instructions for weekly AI use

1. Python supplies only eligible current-week evidence and relevant read-only context. Assess new developments; do not recirculate historical events as current news.
2. Per article: short factual summary, what changed, source link/date, mechanism, relevant horizon, and a **Bullish / Bearish / Mixed / Unclear** tag for possible WTI pressure. Green/red/amber/grey respectively, always with text labels. State whether direction is the publisher's explicit outlook or ATLAS's interpretation.
3. Consolidate repeated reporting under the same event. Repetition is not stronger evidence. Link EIA material already used in Fundamentals to avoid implying independent confirmation.
4. Produce a weekly contextual summary from distinct events. Compare it with the saved market forecast in Python: **Supporting / Opposing / Mixed / Unclear**. Use **Insufficient coverage** when evidence is missing. If horizons do not overlap, mark **Not directly comparable**. Do not average article tags.
5. Annual and monthly narratives are read-only. Flag proposed corrections for human review without writing them. Monthly interpretation is maintained by the administrator, not by weekly Groq.
6. Never produce a separate numerical price forecast, confidence percentage or alteration to the market model's probability. Never invent facts from headlines/previews; show an unavailable interpretation when support is insufficient.

## Selected sources

- **OilPrice:** https://oilprice.com/rss/main ; https://oilprice.com/Latest-Energy-News/World-News/ . Sample extraction works; automation remains conditional on permission and deployment testing.
- **EIA:** https://www.eia.gov/rss/todayinenergy.xml ; https://www.eia.gov/todayinenergy/ . Selected official analysis; filter for petroleum relevance and check reuse exceptions.
- S&P and OPEC citations may support reviewed historical research. Neither is an enabled automated source in this two-source implementation.

## Manual month-end update procedure

1. Wait for the calendar month to close and obtain the available final observations. Flag source gaps and revisions; never force completeness from the calendar alone.
2. Research and select up to three material events; retain original links, event dates, reporting cutoff and facts versus interpretation. Carry ongoing events only when still material and explain what changed.
3. Upload the monthly price rows and metadata. Recalculate mean/min/max/count and date coverage deterministically; regenerate the table and shaded chart from the same CSV. Preserve the spot benchmark; if CL futures are added later, use a separately labelled series.
4. Review the watchlist: carry active risks, close resolved items and record a new review date. Do not copy the prior mixed/bullish/bearish label without reassessment.
5. Review and approve the version, store the reviewer/time/source snapshot, and archive the previous version. Only an administrator can publish. Keep November provisional until its remaining observations and news are reconciled.
6. Later revisions create another version. Neither the weekly AI nor a date change can silently overwrite an approved record.

## Files in this pack

- `NEWS_CONTEXT_2026.md`: this human/AI-readable reference.
- `context_2026.json`: the same event narratives, watchlist, source references and read-only metadata for controlled import.
- `monthly_wti_2026.csv`: precise monthly statistics and coverage.
- `daily_wti_2026_source.csv`: the EIA observations used for reproducibility.
- `assets/monthly_wti_2026.png`: chart for the annual context view.

## Research sources

[1] OilPrice discovery and listing. https://oilprice.com/rss/main ; https://oilprice.com/Latest-Energy-News/World-News/

[2] OilPrice terms, especially §§8 and 10. https://oilprice.com/terms-and-conditions

[3] S&P RSS directory. https://www.spglobal.com/energy/en/news-research/rss-feed

[4] S&P tested feeds. https://www.spglobal.com/content/spglobal/energy/us/en/rss/oil.xml ; https://www.spglobal.com/content/spglobal/energy/us/en/rss/oil-crude.xml

[5] EIA Today in Energy feed. https://www.eia.gov/rss/todayinenergy.xml

[6] EIA copyrights/reuse. https://www.eia.gov/about/copyrights_reuse.php

[7] EIA WTI daily spot XLS, RWTC. https://www.eia.gov/dnav/pet/hist_xls/RWTCd.xls

[8] EIA February STEO: January conditions and early-February policy. https://www.eia.gov/outlooks/steo/archives/feb26.pdf

[9] EIA first-quarter petroleum review, 7 April. https://www.eia.gov/todayinenergy/detail.php?id=67424

[10] EIA March STEO: conflict and flows. https://www.eia.gov/outlooks/steo/archives/mar26.pdf

[11] EIA May STEO: April physical-market conditions. https://www.eia.gov/outlooks/steo/archives/may26.pdf

[12] EIA second-quarter petroleum review. https://www.eia.gov/todayinenergy/detail.php?id=67865

[13] EIA July STEO: June agreement and prices. https://www.eia.gov/outlooks/steo/archives/jul26.pdf

[14] EIA August STEO: July events. https://www.eia.gov/outlooks/steo/archives/aug26.pdf

[15] EIA September STEO: August events. https://www.eia.gov/outlooks/steo/archives/sep26.pdf

[16] EIA third-quarter petroleum review, 5 October. https://www.eia.gov/todayinenergy/detail.php?id=68245

[17] EIA November global oil review (live page; archive for production). https://www.eia.gov/outlooks/steo/marketreview/crude.php

[18] EIA chokepoint review, 19 November. https://www.eia.gov/todayinenergy/detail.php?id=68485

[19] Reuters, 27 November: supply fears and benchmark divergence. https://www.reuters.com/business/energy/brent-trades-near-months-high-mideast-conflict-threatens-supply-2026-11-27/

[20] OPEC statement, 1 November. https://www.opec.org/pr-detail/620-1-november-2026.html

[21] OPEC ministerial statement, 29 November. https://www.opec.org/pr-detail/628-29-november-2026.html

