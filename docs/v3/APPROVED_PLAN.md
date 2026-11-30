ATLAS: Proposed Redesign Overview

The redesign will develop ATLAS into an explainable crude-oil forecasting and research dashboard, retaining the useful parts of the existing implementation while giving each component a distinct role:

Market Data: The primary forecasting engine, comparing logistic regression and gradient boosting using five-year and ten-year training windows of daily futures data. It will predict meaningful upward, downward or neutral movement over three trading sessions, using volume-based contract rollover.

Commodity Fundamentals: An EIA-based assessment using verified numerical extraction, stored historical and seasonal baselines, and documented interpretation rules. It will explain the supply-demand position and its possible price implications.

News and Context: A research and monitoring component combining reviewed historical context, an ongoing-event watchlist and relevant weekly news with source-linked summaries.

The market model will provide the only statistical forecast and class probabilities. Fundamentals and news will independently indicate support, contradiction or insufficient evidence, with their respective assessment periods clearly displayed. The previous joint forecast will be removed; agreement will not automatically increase the model’s probability.

Time Views and Their Meaning

Supporting Integrations and Additions

The next iteration will also introduce the infrastructure and reference material needed to maintain the system consistently:

GitHub integration: Maintain one existing codebase, with changes tracked through branches and reviewed updates.

Supabase integration: Store persistent observations, event records, summaries, forecasts and configuration, with file storage for source documents and suitable local caching.

FinzData API: Supply historical contract-level data for training and ongoing daily market updates, subject to coverage and rollover validation.

Fundamentals reference material: Prepare sourced indicator definitions, interpretation rules and Python-calculated baselines, with calculation methods and update dates documented.

News context report: Prepare reviewed annual and monthly historical summaries manually at first, alongside a maintained current-event watchlist.

Approved news sources: Finalise and test a small source list, including candidates such as OilPrice and S&P Global’s energy feeds.

Dashboard and evaluation: Add dedicated component views, pop-up explanations, readable source links, separate developer diagnostics and saved forecasts with subsequent outcomes.

The intended result is a dashboard that provides a testable short-term forecast while remaining useful independently as a transparent source of market, fundamentals and news analysis.





Fundamentals Component

The fundamentals component will extend the existing EIA pipeline to assess petroleum supply and demand using verified numerical data, historical comparisons and documented interpretation rules. Python will retrieve and validate EIA tables, calculate changes, and compare them with stored seasonal ranges and recent trends. A researched reference document will define each indicator, its usual implications and important exceptions; AI will help explain the verified findings. Baselines will be checked against source data and documented with their sources, units, historical periods, calculation methods and update dates for the final project report. Annual and monthly summaries will provide context for the latest weekly assessment. The component will output a bullish, bearish, mixed or insignificant outlook—or insufficient evidence when necessary—and indicate whether it supports, contradicts or provides no clear confirmation of the market forecast. Annual and monthly context will not receive separate votes.

Component workflow



Baseline calculations will be stored and refreshed periodically. New reports will update observations and summaries without repeating the entire historical analysis. Each assessment will preserve the information available at its creation time, including publication dates and baseline versions.

Fundamentals dashboard



The main view will show the assessment and key reasons; clickable details will open pop-up explanations and source links. Developer mode will additionally show validation results and calculation details. Evidence strength will describe the quality of support, not a calibrated probability of price movement.

Expected outcome — Fundamentals component

The component will provide one place to understand EIA indicators, review historical fundamental conditions and inspect the latest weekly outlook through three views:

Indicator and baseline reference: Definitions, units and data extracted for each indicator; its usual implications for crude prices; important exceptions; and its typical historical or seasonal range. Baseline sources, calculation periods and update dates will be visible.

Monthly history and indicative outlook: Stored summaries of completed months, including indicator averages, inventory changes and the overall fundamental position. At each new month, the previous month’s summary will be added and retained without routine regeneration; any later corrections will be recorded. Recent monthly trends will support an indicative fundamental outlook for the current month, with the lookback period stated. This will be a trend-based interpretation, not a validated price forecast, and will not contribute separately to the combined outlook.

Latest weekly report and assessment: The original EIA link, publication date, observation period and clearly labelled outlook dates—covering the week following publication, normally until the next scheduled release. This view will show each indicator’s values and implications, comparisons with the previous report and broader monthly conditions, an overall fundamental assessment, and a clearly labelled AI explanation of the verified findings. It will indicate whether fundamentals support, contradict or provide no clear confirmation of the market forecast.

Together, these views should make the component useful both as a transparent research reference and as an explainable input to the combined assessment.

News and Context Component

The news and context component will extend the existing news pipeline into a structured research and monitoring workspace. Reviewed historical context will be prepared manually and stored as monthly archives with annual highlights. A separate monthly watchlist will track ongoing developments, while the weekly pipeline will retrieve relevant articles from a small, approved source list, remove duplicate coverage and generate source-supported summaries. Each article will distinguish reported facts, the author’s outlook and ATLAS’s interpretation of possible price implications. Monthly and weekly assessments will indicate whether developments support, contradict or provide no clear confirmation of the market forecast and EIA assessment. News will not contribute to a numerical forecast, and the previous joint forecast will be removed.

Component workflow



Completed monthly summaries will remain stored without routine regeneration; corrections will be recorded. The active watchlist will update when meaningful developments occur. Each saved assessment will retain its sources, information cutoff and preparation method. 

News and context dashboard 



Article details and explanations will open in pop-up windows. User mode will show readable summaries and source links; developer mode will additionally show retrieval status, duplicate grouping and validation details. Summaries based only on excerpts will be labelled accordingly. 

Expected outcome

The component will provide one place to review the year’s major developments, browse completed monthly summaries, monitor current situations and read relevant weekly news. Users should be able to understand what changed, why it might matter for crude oil and which developments support or challenge the market and fundamentals outlooks. Monthly and weekly indicators will communicate contextual direction and uncertainty without presenting an unsupported probability or combined forecast.

Items to finalise before implementation

Historical context document: Prepare and review this year’s month-by-month event history, annual highlights and the initial active monthly watchlist, with supporting sources.

Approved source list: Confirm and test retrieval from OilPrice.com—the site previously discussed, rather than “oildata.com”—and S&P Global’s energy RSS feeds, alongside selected official sources. Confirm whether each provides full articles, excerpts or headlines.

Manually preparing the initial context with Astra is compatible with this workflow. We will document it as AI-assisted, reviewed reference material, separate from the application’s automated news processing. Model choice alone does not guarantee accuracy: historical context still needs source verification, and numerical fundamentals baselines must be calculated from verified data. Retrospective summaries will not be used as though they were available to past forecasts.



Market Data Component

The market component will become ATLAS’s primary short-term forecasting engine, predicting whether crude oil will rise meaningfully, fall meaningfully or remain broadly unchanged over the next three trading sessions, measured from the latest completed session’s close. We will integrate FinzData daily contract data, apply volume-based rollover and compare logistic regression with one gradient-boosting model using five-year and ten-year training windows. Directional classes will use volatility-adjusted movement thresholds, while uncertainty will be shown separately from a neutral prediction. Feature selection and model choice will use chronological validation, followed by an untouched final test. Daily bars will be used initially; hourly data will remain outside this iteration. EIA fundamentals and news will provide separate supporting or contradicting assessments rather than being included in the market model’s probability.

Confirmed decisions and candidate features



Supertrend, Hull Moving Average, Bollinger Band features and month-of-year will be tested as optional alternatives or additions. Features will be retained only where validation supports their usefulness. Roll-related price and volume changes must not be mistaken for ordinary market signals.

Component workflow



Forecasts will identify the contract, starting price, information cutoff and target session. Where possible, each forecast will track the same eligible contract through its target date. Training examples with missing essential observations or invalid roll handling will be excluded rather than filled with invented prices.

Market dashboard



User mode will prioritise charts, the forecast, its horizon and understandable explanations. Pop-up windows will provide further detail. Developer mode will additionally display feature values, model settings, training periods, roll records, validation results and data-quality diagnostics. Probabilities will be accompanied by their evaluation status rather than presented as guaranteed accuracy.

Expected outcome

The component should provide a reproducible three-session forecast supported by a clearly defined target, verified daily data and historical evaluation. Users will be able to inspect current price behaviour, understand the evidence influencing the forecast and distinguish a predicted small movement from model uncertainty. Stored forecasts and subsequent outcomes will allow ongoing assessment of whether the model improves on simple baselines. Seasonal charts will provide historical context without implying that past patterns must repeat.

Dependency before implementation

The FinzData API must be integrated for historical model training and ongoing daily data access. Before training, we must confirm that the selected plan supplies the required five-to-ten-year history, individual contract prices and volumes, expiry information and consistent price definitions. These are necessary to implement and verify the agreed volume-based rollover approach.



Combined Forecast and Dashboard

The dashboard will present one three-session market forecast alongside independent EIA and news context checks. Each component will display its own information cutoff and assessment period. Fundamentals and news will indicate support, contradiction, mixed evidence or insufficient information without changing the market model’s probabilities. The previous joint forecast will be replaced by a “Forecast and Context” view summarising agreement, disagreements and key risks. The main overview will remain concise, with dedicated component pages for deeper exploration and pop-up windows for explanations, evidence and sources. Developer-only diagnostics will remain separate from the user-facing views.

Main overview and interaction



The following diagrams expand each component’s main overview card. “Clickable” boxes represent separate buttons, tabs or selectable options.



1. Market component



2. Fundamentals component 



3. News and context component 



Expected outcome

Users should be able to understand the forecast and its main supporting or opposing evidence from the overview, then inspect any component through clearly named options. Detailed explanations will remain accessible without crowding the main page. Source links, timestamps and limitations will make the reasoning traceable, while developer mode will separately expose configuration, validation and processing diagnostics.

V3 Implementation Plan

V3 will implement the agreed redesign across market data, commodity fundamentals, news and context, persistent storage and the dashboard. The purchased FinzData access allows the market-model upgrade to be included in this version. Development will proceed in phases within V3 so that each component can be checked independently before integration. The existing application will remain available until the replacement passes validation.

Phased Implementation



Market-Model Scope

The market component will use daily bars and a three-trading-session endpoint target. It will evaluate features covering recent price movement, trend, momentum, acceleration, volatility, range position and trading activity. Contract spreads and time to expiry will be included where reliable data permits. Supertrend, Hull Moving Average, Bollinger Band features and seasonality will remain optional candidates rather than automatic additions.

Five-year and ten-year training windows will be compared. Feature selection, target thresholds and model settings will be decided using development data, then fixed before final testing. Hourly data remains outside this iteration.

Development Order and Refresh Strategy

Fundamentals will be implemented first because its structured inputs and deterministic calculations provide a clear foundation for validation. News processing and the market pipeline will follow, with final dashboard integration after their output formats are stable.

Market data: Refresh after completed daily sessions; generate forecasts from validated inputs. Evaluate monthly model retraining as the initial schedule.

Fundamentals: Update after new EIA releases; refresh historical baselines periodically.

News: Process new articles and meaningful event updates without repeatedly analysing unchanged records.

Monthly archives: Add reviewed summaries after month-end and retain them, recording any later corrections.

Scheduling: Begin with explicit refresh controls; configure automated jobs separately so refresh behaviour is reliable and observable.

Completion Criteria and Expected Outcome

V3 will be considered functionally complete when all three components operate with traceable sources, persistent records and clear handling of unavailable information. It should provide:

A tested three-session market forecast with class probabilities and a separate uncertainty status.

A verified weekly EIA assessment supported by baseline references and monthly history.

A historical news archive, current watchlist and source-linked weekly summaries.

Independent context checks explaining support, contradiction or insufficient evidence.

A deployable dashboard with readable explanations, source links and developer diagnostics.

Saved forecasts and subsequent outcomes for continued evaluation.

Technical completion will not imply proven forecasting superiority. The final documentation will report whether the new market model improves on the baselines, where it remains weak and which limitations require further work.





Time view | Market Data | Commodity Fundamentals | News and Context
Annual / historical | Historical monthly price movements, volatility and seasonal patterns | Indicator definitions, historical baselines and year-to-date monthly comparisons | Major annual events and archived month-by-month summaries
Monthly | Historical comparisons between months; no separate monthly forecast | Completed-month summaries and an indicative current-month outlook, excluded from final alignment | Active developments, changes in their status and potential implications
Weekly | Recent market activity; no separate weekly model | Latest EIA report, comparisons and assessment valid until the next scheduled release | Relevant articles, meaningful event updates and a weekly context assessment
Latest forecast / update | Three-session forecast generated from the latest completed daily bar | Updated following each new EIA release | Refreshed from approved sources, with publication dates and information cutoffs

Area | Decision
Forecast horizon | Three trading sessions; endpoint movement, not the intervening price path
Data | FinzData daily open, high, low, close and volume, with contract identifiers
Rollover | Completed-session volume determines the following session’s contract; roll forward without switching back
Training history | Compare rolling five-year and ten-year windows
Models | Regularised logistic regression and one gradient-boosting implementation
Target | Bullish, bearish or neutral, using an ATR-based movement threshold selected during development
Uncertainty | Separate from neutral; permit “no confident forecast”
Refresh | Daily forecasts; initially evaluate a monthly retraining schedule

Feature group | Features to evaluate
Price movement | One-, five- and twenty-session changes scaled by ATR
Trend | Distance from the twenty-session moving average and its five-session slope
Momentum | Fourteen-session RSI
Acceleration | Change in five-session momentum
Volatility | Twenty-session ATR and short-versus-long volatility ratio
Range position | Position relative to the previous twenty-session high–low range
Trading activity | Volume relative to its twenty-session average and recent volume change
Contract structure | Front-to-next-contract spread and time to expiry, subject to data availability

Phase | Work to complete | Dependencies and validation
1. Finalise specifications and verify access | Confirm EIA indicators, baseline methods and interpretation rules. Finalise news sources and the market-model specification. Verify FinzData access, historical coverage, contract identifiers, volume, expiry information and price definitions. | Purchased access must provide the contract-level information required for volume-based rollover. Test representative historical and recent records before committing to the pipeline.
2. Prepare reference material | Calculate and verify fundamentals baselines. Prepare the sourced indicator reference document, year-to-date news context, completed-month summaries and initial monthly watchlist. | Numerical baselines must come from verified data. Review historical claims, source links and dates; distinguish observed price movements from possible explanations.
3. Establish development and storage infrastructure | Configure authenticated GitHub write access, create a V3 development branch and preserve the current release. Set up Supabase tables and file storage for observations, sources, summaries, forecasts, configuration and model metadata. | Configure credentials securely. Validate access controls, imports, duplicate prevention, persistence and recovery. Retain suitable local caching.
4. Implement fundamentals | Extend EIA collection and validation; apply stored baselines and interpretation rules; maintain monthly archives; produce weekly assessments and optional AI explanations. | Verify calculations against official tables. Test unusual, conflicting, missing and stale observations, including publication-date handling.
5. Implement news and context | Load reviewed historical context. Add persistent event records, approved-source retrieval, duplicate grouping, monthly watchlists and weekly article summaries. Produce separate monthly and weekly context assessments. | Verify source support and accessible article content. Label excerpt-only summaries and distinguish reported facts, author opinions and ATLAS interpretations.
6. Build the market-data pipeline | Integrate FinzData historical and daily ingestion. Implement volume-based rollover, contract tracking, session validation and the agreed candidate features. Construct three-session bullish, bearish and neutral targets. | Use completed-session volume for subsequent contract selection. Validate roll adjustments, missing sessions, expiry handling and consistent contracts across forecast outcomes.
7. Train and evaluate market models | Compare regularised logistic regression and one gradient-boosting implementation using five-year and ten-year training windows. Select features, movement thresholds and uncertainty rules through chronological validation. | Prevent look-ahead leakage and overlapping-label contamination. Compare with simple baselines; assess class-level performance, probability reliability and stability across periods. Complete an untouched final evaluation.
8. Integrate the dashboard and context checks | Build the main overview and dedicated component views, with pop-up explanations and user/developer separation. Replace the joint forecast with “Forecast and Context.” | Show the three-session market forecast alongside independently dated EIA and news assessments. Context checks must not alter market probabilities or create a combined percentage.
9. Validate, document and deploy | Test the complete workflow, migrate required records, document methods and limitations, and deploy the tested V3 application. Preserve the previous release for rollback. | Test provider failures, AI failures, stale inputs, database persistence, saved forecasts, outcome tracking and deployment configuration. Record unresolved limitations explicitly.