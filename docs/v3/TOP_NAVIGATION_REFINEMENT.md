# V3 workspace layout refinement

This update changes presentation and navigation. The frozen market model, data processing, assessments, authentication checks and deployment entry point are unchanged.

## Reader changes

- Landing page occupies the full page without sidebar or workspace navigation. The centred introduction and Start analysing button precede the price chart.
- Workspace navigation runs across the top: Home, Overview, Fundamentals, News & context and Market data, with appearance and developer controls on the right.
- Dark cards and selectors have clear light borders. Chart intervals, date windows, price series and styles use button-shaped controls.
- The compact quote panel shows dated closes and green/up or red/down changes against the previous available observation. Missing or preliminary data remains labelled; these are not live quotes.
- The introduction uses first-person component descriptions. Technical workflow diagrams include data checks, processing branches, validation and outputs. Diagrams initially fit a bounded panel, with a larger-view option.

## Fundamentals and news

The weekly assessment and key observations retain their positions. A separate card below Report & interpretation opens the wider petroleum table in a popup.

The two former historical views are combined into **Reference & history**. Indicator tiles select the definition, seasonal chart, latest value and seasonal range card, followed by the monthly table. Stock levels and flow averages retain their different definitions. The top-right controls therefore contain two fundamentals views and three news views.

Developer diagnostics and actions still require developer authentication. No training statistics, raw credentials or operational controls were added to reader views.

## Verification and deployment

- Full automated suite: **126 passed, 1 pre-existing skip**.
- Application tests exercise navigation, both fundamentals views, news views, introduction/workflow dialogs, chart selectors and reader/developer separation.
- Wheel builds successfully and includes the new CSS assets.
- `scripts/start_research.sh` starts on `0.0.0.0` using an injected `PORT`; its Streamlit health endpoint returns HTTP 200 with `ok`.
- Browser-level appearance, scrolling and responsive interaction still need review in the user's browser. Automated rendering checks do not replace that review.

Render is not required for these changes. No deployment or merge into main is included. Existing hosting instructions and the private chart-data pack remain applicable. Paid data and credentials remain outside the public repository.

## Preview locally

Update the existing checkout to the latest `v3-development` code while retaining local data and credentials. From the directory containing `app.py`, use the working environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
$env:ATLAS_RESEARCH_SNAPSHOT = "1"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Restart a running Streamlit process before reviewing the changed layout. The separate private chart pack still belongs under `data/v3/display/`; it does not need to be regenerated for this UI update.
