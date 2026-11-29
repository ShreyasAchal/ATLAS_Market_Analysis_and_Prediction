"""ATLAS 2.2: a presentation view with a separately protected research workspace."""

from pathlib import Path
import os, time, html
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from atlas.storage import read_json, utc_now, config
from atlas.settings import settings, verify_password, credential_status
from atlas.v2store import records
from atlas.calendar import expected_latest, sessions

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="ATLAS • Crude oil outlook", page_icon="◈", layout="wide")
c = settings(ROOT)

# V3 route; legacy code remains available for regression review only.
if os.getenv("ATLAS_LEGACY_V22") != "1":
    from atlas.v3.dashboard import main as render_v3
    render_v3(ROOT)
    st.stop()


def read(path, default=None):
    p = ROOT / path
    return read_json(p) if p.exists() else default


def developer():
    return st.session_state.get(
        "role"
    ) == "developer" and time.time() < st.session_state.get("expires", 0)


def require_developer():
    if not developer():
        raise PermissionError("Developer sign-in required")


def friendly(t):
    return pd.Timestamp(t).strftime("%d %b %Y · %H:%M UTC") if t else "Not recorded"


LABEL = {
    "upward": "Upward bias",
    "downward": "Not-higher bias",
    "no_clear_direction": "No clear direction",
    "unavailable": "Awaiting evidence",
}
COLORS = {
    "upward": "#65dfc0",
    "downward": "#ffa2aa",
    "no_clear_direction": "#edcf8e",
    "unavailable": "#a9b6c8",
}
TITLES = {
    "market": "Market data",
    "fundamentals": "Commodity fundamentals",
    "macro_news": "Macro & news",
}
HELP = {
    "outlook": "This is an experimental five-session direction assessment. The market model supplies a statistical estimate; the other roles use source-grounded AI judgments when available. Any rule fallback is labelled. Upward means a higher close than the reference price. No clear direction is an abstention, not a prediction of no price movement.",
    "combined": "AI synthesis considers the usable component estimates and their accepted source passages. Subjective percentages are pulled toward fifty percent by fixed evidence-quality rules and rounded to five points. These are not measured success rates. A quality-weighted average is used when synthesis fails. The original equal-vote baseline is saved separately for comparison. Related stories and shared AI models are not independent confirmations.",
    "chart": "Candles show the opening, highest, lowest and closing daily prices. The lower bars show trading volume. Green means the close was at least the open. Gaps are left visible. Reference lines describe only the selected period. FinzData individual contracts and Yahoo’s provider series are separate, not stitched together.",
    "sources": "These are the documents and numerical observations supplied to this saved outlook. Publication date tells you when the publisher released the document; first retrieval tells you when this application obtained it. All evidence must be available by the saved information cutoff. Missing or inaccessible news is reported, not invented.",
    "evaluation": "Accuracy is the fraction of correct binary classifications. Balanced accuracy gives both classes equal importance. Brier score measures probability error: lower is better. Historical results here belong to the market model only. The AI and combined system must be evaluated on saved future outcomes. No-clear-direction votes are abstentions and should have coverage reported separately.",
    "diagnostics": "This view explains source or AI failures. Rejected responses and repair details are retained privately so unsupported source selections can be inspected. Passing JSON checks does not prove factual accuracy. A rule fallback is not an AI success. Cached calls do not spend another request; errors can count against the daily budget.",
    "history": "Every saved outlook keeps its original sources, reference price, component votes, version and generation time. A changed input creates a new development record. First eligible forward records are selected before outcomes; multiple versions on the same date are not independent observations. Missing outcome prices are never fabricated.",
    "configuration": "These are public model/settings details and key-presence checks, never the key values. Change keys with the local setup command, then restart. Refresh never retrains. The password and session controls are intended for a local demonstration, not public hosting.",
    "quality": "Missing historical price rows remain missing. A separately trained short-feature model can be used if long-window features are unavailable. A delayed reference is explicitly dated; prices over two scheduled sessions old block a new outlook. Historical contract mapping remains unresolved.",
}


@st.dialog("A quick explanation", width="large")
def help_dialog(topic):
    st.subheader(topic.replace("_", " ").title())
    st.write(HELP[topic])


def question(topic, key):
    if st.button("?", key=key, help="Explain this in simple words"):
        help_dialog(topic)


def close_login():
    st.session_state.login_open = False


@st.dialog("Developer sign-in", on_dismiss=close_login)
def sign_in():
    st.caption("Local research controls • session lasts 30 minutes")
    with st.form("login_form"):
        password = st.text_input("Developer password", type="password")
        submitted = st.form_submit_button("Sign in", type="primary")
    if submitted:
        now = time.time()
        if now < st.session_state.get("retry_at", 0):
            st.error("Please wait before trying again.")
        elif verify_password(password, os.getenv("ATLAS_PASSWORD_HASH", "")):
            st.session_state.role = "developer"
            st.session_state.expires = now + 1800
            st.session_state.login_open = False
            st.rerun()
        else:
            st.session_state.retry_at = now + 10
            st.error(
                "Password not recognised. Configure it with python -m atlas.cli setup."
            )


@st.dialog("Evidence behind this outlook", width="large")
def component_dialog(key, run):
    component = run["components"][key]
    st.subheader(TITLES[key])
    st.caption(component["method"])
    st.write(component["explanation"])
    if component.get("probability_higher") is not None and key != "market":
        st.metric(
            "Estimated chance of a higher close",
            f"{component['probability_higher']:.0%}",
        )
        st.caption(
            component.get("probability_kind", "Subjective estimate; not calibrated")
        )
    if component.get("quality"):
        st.caption(
            "Evidence quality: "
            + component["quality"]["label"]
            + " • "
            + "; ".join(component["quality"]["reasons"])
        )
    if key == "market":
        if component.get("probability_higher") is not None:
            st.metric(
                "Model estimate: higher close", f"{component['probability_higher']:.1%}"
            )
        st.caption(
            "An uncalibrated statistical estimate; not the combined outlook score."
        )
        values = component.get("inputs", {})
        contributions = component.get("contributions", [])
        if contributions:
            positive = [x for x in contributions if x["log_odds_contribution"] > 0]
            negative = [x for x in contributions if x["log_odds_contribution"] < 0]
            st.write(
                "Largest upward influence: "
                + (positive[0]["feature"].replace("_", " ") if positive else "none")
            )
            st.write(
                "Largest opposing influence: "
                + (negative[0]["feature"].replace("_", " ") if negative else "none")
            )
            st.caption(
                "These are contributions inside the fitted model, not proof of market causation."
            )
        if values and developer():
            st.dataframe(
                [
                    {"Input": k.replace("_", " "), "Value": round(v, 4)}
                    for k, v in values.items()
                ],
                hide_index=True,
                width="stretch",
            )
            if contributions:
                st.dataframe(contributions, hide_index=True)
                st.caption(
                    "Signed standardized-feature contributions to log-odds; add the saved intercept to reconstruct the model estimate."
                )
    else:
        sources = {d["id"]: d for d in run.get("sources", {}).get(key, [])}
        for fact in component.get("facts", []):
            st.markdown("**" + fact["claim"] + "**")
            st.write(fact["quote"])
            d = sources.get(fact["source_id"])
            if d:
                st.link_button(d["title"], d["url"])
                st.caption("Published " + friendly(d.get("published_at")))
        if not component.get("facts"):
            st.info(
                "No supported facts were returned. This is not a successful directional forecast."
            )
    st.markdown("**What could point the other way?**")
    for item in component.get("counterarguments", []):
        st.write("• " + item)
    st.markdown("**When to reconsider**")
    st.write(component.get("invalidation", "Refresh when new evidence is available."))
    if component["method"].startswith("AI "):
        st.caption(
            "Source passages are copied by Python. The AI interpretation and subjective percentage still need human review; source matching alone does not establish correctness."
        )
    if component.get("ai_issue"):
        st.caption(
            "A transparent fallback was used because AI analysis was unavailable or could not be accepted."
        )
        if developer():
            st.info(component["ai_issue"])


@st.dialog("Read the original sources", width="large")
def sources_dialog(run):
    st.write(HELP["sources"])
    for role in ("fundamentals", "macro_news"):
        st.subheader(TITLES[role])
        for d in run.get("sources", {}).get(role, []):
            st.link_button(d["title"], d["url"], width="stretch")
            st.caption(
                f"{pd.Timestamp(d['published_at']).strftime('%d %b %Y') if d.get('published_at') else 'Publication time unverified'} · {d['kind'].replace('_',' ')}"
            )


@st.dialog("How the combined outlook was formed", width="large")
def combined_dialog(run):
    combined = run["combined"]
    st.write(HELP["combined"])
    st.subheader(combined.get("method", "Combined outlook"))
    if combined.get("probability_higher") is not None:
        st.metric(
            "Estimated chance of a higher close",
            f"{combined['probability_higher']:.0%}",
        )
        st.caption(combined.get("probability_kind", "Unvalidated estimate"))
    st.write(combined.get("explanation", ""))
    st.caption(
        "The alternative outcome is not higher, including an unchanged close. This is not a price target."
    )
    comparison = []
    for label, value in [
        ("Active outlook", combined),
        ("Equal-vote baseline", run.get("baseline_combined", {})),
        ("Quality-weighted baseline", run.get("weighted_combined", {})),
    ]:
        comparison.append(
            {
                "Method": label,
                "Direction": LABEL.get(value.get("direction"), "Unavailable"),
                "Estimated P(higher)": (
                    f"{value['probability_higher']:.0%}"
                    if value.get("probability_higher") is not None
                    else "Not assigned"
                ),
            }
        )
    st.dataframe(comparison, hide_index=True, width="stretch")
    for fact in combined.get("facts", []):
        st.markdown("**" + fact["claim"] + "**")
        st.write(fact["quote"])
        st.link_button(fact.get("title", "Original source"), fact["url"])
    if combined.get("counterarguments"):
        st.markdown("**What could point the other way?**")
        for item in combined["counterarguments"]:
            st.write("• " + item)
    st.write(combined.get("invalidation", "Reconsider when new information arrives."))
    if developer() and combined.get("ai_issue"):
        st.info(combined["ai_issue"])


@st.dialog("Private diagnostic record", width="large")
def technical_dialog(payload):
    require_developer()
    st.json(payload)


st.markdown(
    """<style>
.stApp{background:#0b1018;color:#e9eff8}.block-container{max-width:1480px;padding-top:4.5rem;padding-bottom:3rem}
[data-testid="stSidebar"]{background:#101925;border-right:1px solid #253447}
h1{font-weight:650!important;letter-spacing:-.045em}h3{letter-spacing:-.02em}
[data-testid="stMetric"]{background:#121e2c;border:1px solid #24374b;padding:18px;border-radius:14px}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:18px}
.hero{padding:30px;border:1px solid #2c4d55;background:linear-gradient(120deg,#112d33,#111e2f 70%);border-radius:20px;margin:10px 0 26px}
.eyebrow{font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:#9aaec4}.hero-title{font-size:38px;font-weight:650;letter-spacing:-.04em;margin:8px 0}.subtle{color:#aab9ca;font-size:14px}.chip{display:inline-block;border:1px solid #385365;border-radius:40px;padding:4px 11px;font-size:12px;margin:5px 7px 0 0}
.component-label{font-size:11px;letter-spacing:.12em;color:#a3b3c6;text-transform:uppercase}.direction{font-size:27px;font-weight:600;margin:12px 0}
button[kind="primary"]{border-radius:10px}a{color:#83d5e6}
</style>""",
    unsafe_allow_html=True,
)
with st.sidebar:
    st.markdown("## ◈ ATLAS")
    st.caption("COMMODITY RESEARCH · 2.2")
    st.markdown("WTI crude oil\n\n**Five-session outlook**")
    st.divider()
    options = ["Overview", "Three-component outlook"] + (
        ["Developer workspace"] if developer() else []
    )
    page = st.radio("Navigate", options, label_visibility="collapsed")
    st.divider()
    if developer():
        st.caption("DEVELOPER SESSION")
        if st.button("Update data & generate outlook", type="primary", width="stretch"):
            require_developer()
            from atlas.hybrid22 import update

            with st.spinner("Collecting evidence and generating the three outlooks…"):
                try:
                    result = update(ROOT)
                    st.session_state.update_message = "Updated: " + result["combined"][
                        "status"
                    ].replace("_", " ")
                except Exception as exc:
                    st.session_state.update_message = (
                        "Update stopped: " + str(exc)[:250]
                    )
            st.rerun()
        if st.button("Sign out", width="stretch"):
            st.session_state.role = "viewer"
            st.rerun()
    else:
        st.caption("USER VIEW • READ ONLY")
        if st.button("Developer sign-in", width="stretch"):
            st.session_state.login_open = True
    st.caption(
        "Research prototype. Directional judgments are not proven forecasting accuracy."
    )

run = read("reports/latest22.json")
demo = False
if not run and (ROOT / "demo/latest22.json").exists():
    demo = st.toggle("Show included demonstration", value=True)
    if demo:
        run = read("demo/latest22.json")
        st.info(
            "DEMONSTRATION SNAPSHOT — historical downloaded evidence and rule-based assessments, not live AI. Configure and update to create your own run."
        )
if st.session_state.get("update_message") and developer():
    st.info(st.session_state.update_message)
st.markdown(
    '<div class="eyebrow">Energy intelligence / research workspace</div>',
    unsafe_allow_html=True,
)
st.title("Crude oil, in context." if page == "Overview" else page)
if run:
    combined = run["combined"]
    color = COLORS[combined["direction"]]
    methods = [x["method"] for x in run["components"].values()]
    ai_count = sum(x.startswith("AI ") for x in methods)
    probability_text = (
        f"Estimated P(higher): {combined['probability_higher']:.0%}"
        if combined.get("probability_higher") is not None
        else "Estimate unavailable"
    )
    combined_method = combined.get("method", "Equal-vote baseline")
    subtitle = f"Reference {run['reference_session']} → target {run['outcome_session']} · {combined['coverage']} of 3 components · {ai_count} AI assessments"
    st.markdown(
        f'<div class="hero"><div class="eyebrow">Combined five-session outlook</div><div class="hero-title" style="color:{color}">{LABEL[combined["direction"]]}</div><div class="subtle">{html.escape(subtitle)}</div><span class="chip">{html.escape(probability_text)}</span><span class="chip">{html.escape(combined_method)}</span><span class="chip">Unvalidated estimate</span></div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Generated "
        + friendly(run["generated_at"])
        + " • Information cutoff "
        + friendly(run["information_cutoff"])
    )
    if pd.Timestamp(run["reference_session"]) < expected_latest(
        utc_now(), config(ROOT)
    ):
        st.warning(
            "This is a dated outlook. Refresh in developer mode before treating it as current."
        )
    for issue in run.get("issues", []):
        st.warning(issue)
else:
    st.info(
        "No V2.1 outlook saved yet. Complete setup and generate an outlook in developer mode."
    )

if page == "Overview":
    a, b = st.columns([8, 1])
    a.subheader("Price activity")
    with b:
        question("chart", "chart_help")
    path = ROOT / "data/processed/prices.parquet"
    if not path.exists() and demo:
        path = ROOT / "demo/prices.parquet"
    finz = ROOT / "data/processed/finz_contracts.parquet"
    choices = ["Yahoo CL=F • historical provider series"] if path.exists() else []
    if finz.exists():
        choices.append("FinzData • individual futures contract")
    if choices:
        provider = st.selectbox("Chart source", choices)
        if provider.startswith("Finz"):
            df = pd.read_parquet(finz)
            contract = st.selectbox("Contract", sorted(df.contract.unique()))
            df = df[df.contract == contract].set_index("session").sort_index()
            df = df.reindex(sessions(df.index.min(), df.index.max()))
            st.caption(
                "Separate contract chart. The market forecast uses Yahoo CL=F; these series are not interchangeable."
            )
            if read("reports/finz_latest.json", {}).get("status") == "failed":
                st.warning(
                    "FinzData refresh failed; retained contract prices may be stale."
                )
        else:
            df = pd.read_parquet(path)
        valid = df.dropna(subset=["close"])
        if len(valid):
            latest = valid.iloc[-1]
            columns = st.columns(4)
            if valid.index[-1] < expected_latest(utc_now(), config(ROOT)):
                st.warning(
                    "This chart has delayed prices. Check the displayed price date."
                )
            columns[0].metric("Latest completed close", f"${latest.close:,.2f}")
            idx = df.index.get_loc(valid.index[-1])
            prev = df.iloc[idx - 1].close if idx else float("nan")
            columns[1].metric(
                "Daily change",
                (
                    f"${latest.close-prev:+.2f}"
                    if pd.notna(prev)
                    else "Missing prior close"
                ),
            )
            columns[2].metric(
                "Session volume",
                f"{latest.volume:,.0f}" if pd.notna(latest.volume) else "Unavailable",
            )
            columns[3].metric("Price date", valid.index[-1].strftime("%d %b %Y"))
            period = st.select_slider(
                "Chart window",
                options=["1 month", "3 months", "6 months", "1 year", "All"],
                value="3 months",
            )
            days = {
                "1 month": 31,
                "3 months": 93,
                "6 months": 186,
                "1 year": 366,
                "All": 10000,
            }[period]
            view = df[df.index >= df.index.max() - pd.Timedelta(days=days)]
            lines = st.multiselect(
                "Optional reference lines", ["Mean close", "Period high", "Period low"]
            )
            fig = make_subplots(
                rows=2,
                cols=1,
                shared_xaxes=True,
                row_heights=[0.8, 0.2],
                vertical_spacing=0.04,
            )
            fig.add_trace(
                go.Candlestick(
                    x=view.index,
                    open=view.open,
                    high=view.high,
                    low=view.low,
                    close=view.close,
                    increasing_line_color="#65dfc0",
                    decreasing_line_color="#ffa2aa",
                    name="Daily price",
                ),
                row=1,
                col=1,
            )
            fig.add_trace(
                go.Bar(
                    x=view.index, y=view.volume, marker_color="#345b72", name="Volume"
                ),
                row=2,
                col=1,
            )
            for label, value in [
                ("Mean close", view.close.mean()),
                ("Period high", view.high.max()),
                ("Period low", view.low.min()),
            ]:
                if label in lines:
                    fig.add_hline(
                        y=value, line_dash="dot", annotation_text=label, row=1, col=1
                    )
            fig.update_layout(
                height=500,
                template="plotly_dark",
                paper_bgcolor="#0b1018",
                plot_bgcolor="#0b1018",
                xaxis_rangeslider_visible=False,
                showlegend=False,
                margin=dict(t=15, l=0, r=0, b=10),
            )
            fig.update_yaxes(title_text="USD / barrel", row=1, col=1)
            st.plotly_chart(fig, width="stretch")
            gaps = view.index[view.close.isna()]
            st.caption(
                f"{len(gaps)} missing scheduled closes in this view. Chart gaps remain visible; price history is not interpolated."
            )
            if len(gaps):
                if st.button("View missing dates"):
                    technical_or_dates = [str(d.date()) for d in gaps]
                    date_payload = {"Missing dates": technical_or_dates}
                    show_dates = True
                else:
                    show_dates = False
                if show_dates:
                    # This public popup contains dates only, never raw backend records.
                    @st.dialog("Missing scheduled prices")
                    def dates_dialog(values):
                        st.write(", ".join(values))
                        st.write(HELP["quality"])

                    dates_dialog(technical_or_dates)
    else:
        st.info("Collect market data to view the chart.")
    if st.button("How should I interpret this outlook?"):
        help_dialog("outlook")

elif page == "Three-component outlook":
    if run:
        for col, (key, comp) in zip(
            st.columns(3), [(k, run["components"][k]) for k in TITLES]
        ):
            with col:
                with st.container(border=True):
                    st.markdown(
                        f'<div class="component-label">{TITLES[key]}</div><div class="direction" style="color:{COLORS[comp["direction"]]}">{LABEL[comp["direction"]]}</div>',
                        unsafe_allow_html=True,
                    )
                    st.caption(comp["method"])
                    if comp["method"] == "Rule-based fallback":
                        st.warning("Fallback • AI not used")
                    elif comp["method"] == "AI partial signals":
                        st.info("Valid AI signals retained • limited evidence")
                    elif comp.get("status") == "insufficient_evidence":
                        st.info("AI found insufficient evidence")
                    if comp.get("probability_higher") is not None:
                        st.metric(
                            "Estimated P(higher)",
                            (
                                f"{comp['probability_higher']:.1%}"
                                if key == "market"
                                else f"{comp['probability_higher']:.0%}"
                            ),
                        )
                        st.caption(
                            comp.get("probability_kind", "Uncalibrated estimate")
                        )
                    if comp.get("quality"):
                        st.caption("Evidence quality: " + comp["quality"]["label"])
                    st.write(
                        comp["explanation"][:250]
                        + ("…" if len(comp["explanation"]) > 250 else "")
                    )
                    if st.button(
                        "View reasoning & evidence",
                        key="detail_" + key,
                        width="stretch",
                    ):
                        component_dialog(key, run)
        st.subheader("How the views combine")
        st.write(
            run["combined"].get(
                "explanation",
                run["combined"].get("agreement", "No usable component votes yet."),
            )
        )
        if run["combined"].get("ai_issue"):
            st.info(
                "Combined outlook uses the transparent weighted fallback. AI synthesis was not available for this run."
            )
        st.caption(
            " • ".join(
                f"{TITLES[k]} {v:.0%}" for k, v in run["combined"]["weights"].items()
            )
        )
        if st.button("Explain the combined outlook"):
            combined_dialog(run)
        if st.button("Read original reports & articles"):
            sources_dialog(run)

else:
    require_developer()
    section = st.selectbox(
        "Research tools",
        ["Diagnostics", "Sources", "Evaluation", "History", "Configuration"],
    )
    l, r = st.columns([12, 1])
    l.subheader(section)
    with r:
        question(
            {
                "Diagnostics": "diagnostics",
                "Sources": "sources",
                "Evaluation": "evaluation",
                "History": "history",
                "Configuration": "configuration",
            }[section],
            "dev_help",
        )
    if section == "Diagnostics":
        st.write("Service configuration", credential_status())
        update_report = read("reports/update22.json", {})
        if update_report:
            st.write(update_report)
        if run:
            st.dataframe(
                [
                    {
                        "Component": TITLES[k],
                        "Method": v["method"],
                        "Status": v["status"],
                        "Issue": v.get("ai_issue", ""),
                    }
                    for k, v in run["components"].items()
                ],
                hide_index=True,
                width="stretch",
            )
        failures = records(ROOT, "ai_failures22")
        st.caption(
            f"{len(failures)} retained validation/request issues; some may have been repaired successfully. No authentication headers are saved."
        )
        if run and st.button("Inspect combined synthesis and validation"):
            technical_dialog(run["combined"])
        if run and st.button("Inspect component validation and quality"):
            technical_dialog(run["components"])
        if failures:
            index = st.selectbox(
                "Failure to inspect",
                range(len(failures)),
                format_func=lambda i: failures[i]["role"]
                + " • "
                + friendly(failures[i]["at"]),
            )
            if st.button("Open private diagnostic"):
                technical_dialog(failures[index])
    elif section == "Sources":
        evidence = read("reports/evidence22.json", {})
        st.caption(
            "Latest collection checks; these may be newer than the saved forecast."
        )
        st.dataframe(evidence.get("checks", []), hide_index=True, width="stretch")
        if run and st.button("Open saved source list"):
            sources_dialog(run)
        if st.button("Inspect price validation record"):
            technical_dialog(read("data/processed/prices_metadata.json", {}))
        if st.button("Inspect FinzData integration"):
            technical_dialog(read("reports/finz_latest.json", {}))
        if st.button("Compare latest provider prices"):
            technical_dialog(read("reports/provider_comparison21.json", {}))
    elif section == "Evaluation":
        training = read("reports/latest_training.json", {})
        st.caption(
            "Market-only development evaluation. This is not a historical backtest of the AI components."
        )
        st.dataframe(training.get("metrics", []), hide_index=True, width="stretch")
        if st.button("Short-feature fallback results"):
            technical_dialog(read("reports/short_training.json", {}))
        outcomes = read("reports/outcomes22.json", [])
        primary = {r["forecast_id"] for r in records(ROOT, "primary22")}
        observed = [
            o
            for o in outcomes
            if o["forecast_id"] in primary and o["status"] == "observed_exploratory"
        ]
        st.metric("Completed primary forward outcomes", len(observed))
        if not observed:
            st.info(
                "No completed forward outcomes yet. Accuracy of the combined system is not established."
            )
        else:
            rows = []
            for k in ["market", "fundamentals", "macro_news", "combined"]:
                vals = [
                    (
                        o["combined_correct"]
                        if k == "combined"
                        else o["component_correct"].get(k)
                    )
                    for o in observed
                ]
                active = [x for x in vals if x is not None]
                rows.append(
                    {
                        "Component": k,
                        "Decisive forecasts": len(active),
                        "Coverage": len(active) / len(vals),
                        "Directional accuracy": (
                            sum(active) / len(active) if active else None
                        ),
                    }
                )
            baseline_values = [
                o.get("baseline_correct")
                for o in observed
                if o.get("baseline_correct") is not None
            ]
            rows.append(
                {
                    "Component": "Equal-vote baseline",
                    "Decisive forecasts": len(baseline_values),
                    "Coverage": len(baseline_values) / len(observed),
                    "Directional accuracy": (
                        sum(baseline_values) / len(baseline_values)
                        if baseline_values
                        else None
                    ),
                }
            )
            st.dataframe(rows, hide_index=True)
            st.caption(
                "Binary scoring: not-higher includes unchanged. No-clear-direction and unavailable are abstentions."
            )
            brier = []
            for key in [
                "market",
                "fundamentals",
                "macro_news",
                "combined",
                "weighted_baseline",
            ]:
                values = [o.get("probability_brier", {}).get(key) for o in observed]
                values = [v for v in values if v is not None]
                brier.append(
                    {
                        "Estimate": key,
                        "Count": len(values),
                        "Forward Brier error": (
                            sum(values) / len(values) if values else None
                        ),
                    }
                )
            st.dataframe(brier, hide_index=True)
            st.caption(
                "Compare methods on the same available forecast dates; small or overlapping samples do not establish an advantage."
            )
    elif section == "History":
        runs = records(ROOT, "outlooks22")
        st.caption(
            f'{len(runs)} versions; {len(set(x["reference_session"] for x in runs))} distinct reference sessions.'
        )
        if runs:
            selection = st.selectbox(
                "Saved outlook",
                range(len(runs)),
                index=len(runs) - 1,
                format_func=lambda i: f'{runs[i]["reference_session"]} • {friendly(runs[i]["generated_at"])} • {i+1}',
            )
            saved = runs[selection]
            st.write(saved["combined"])
            st.caption("These are the original saved judgments, not a recomputation.")
            if st.button("Open saved outlook record"):
                technical_dialog(saved)
            if st.button("Open saved configuration"):
                technical_dialog(
                    next(
                        (
                            v
                            for v in records(ROOT, "versions22")
                            if v["version_id"] == saved["version_id"]
                        ),
                        {},
                    )
                )
    else:
        st.write("Application version", "2.2")
        st.json(c)
        st.caption(
            "Local-only developer authentication. Keys are private and never displayed here."
        )
        st.code(
            "python -m atlas.cli setup\npython -m atlas.cli train\npython -m atlas.cli train-short\npython -m atlas.cli update"
        )

if st.session_state.get("login_open", False) and not developer():
    sign_in()
