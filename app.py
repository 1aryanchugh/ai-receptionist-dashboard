import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

st.set_page_config(page_title="AI vs Human Receptionist | SiteNova AI", page_icon="📞")

# SiteNova brand palette (taken from sitenovaai.com.au)
PURPLE = "#8B5CF6"
LAVENDER = "#C4B5FD"
AI_OTHER = "#3B3550"   # muted so SiteNova is the only bright bar
HUMAN = "#6B7280"
LOST = "#F87171"
OFF = "#1E1B29"
TEXT = "#F4F4F6"
MUTED = "#9CA3AF"
GRID = "rgba(255,255,255,0.08)"

# Brand font - swap both lines if SiteNova uses something else
FONT = "Plus Jakarta Sans"
FONT_URL = "https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap"

SITENOVA_URL = "https://sitenovaai.com.au/"
SITENOVA_ROW = "SiteNova AI Starter (first year incl. setup)"
# SiteNova's pricing lives in .streamlit/secrets.toml so it's not in the public code
SITENOVA_SETUP = st.secrets["sitenova"]["setup"]
SITENOVA_MONTHLY = st.secrets["sitenova"]["monthly"]

# Fixed assumptions
BUSINESS_DAYS = 22           # per month
UNANSWERED_RATE = 0.44       # Invoca 2026: 56% of callers reach a person
COMPETITOR_RATE = 0.21       # CallRail 2025: call another business straight away
HUMAN_HOURS = 38             # Fair Work full-time week


# --- Styles ---

# Targets text elements only - a blanket div/span rule breaks Streamlit's icon font
st.markdown(
    f"""
    <link href="{FONT_URL}" rel="stylesheet">
    <style>
    html, body, p, h1, h2, h3, h4, label, li, a,
    [data-testid="stMarkdownContainer"],
    [data-testid="stCaptionContainer"],
    [data-testid="stMetricLabel"],
    [data-testid="stMetricValue"] {{
        font-family: '{FONT}', sans-serif !important;
    }}
    [data-testid="stMetricValue"] {{
        font-weight: 800 !important;
        letter-spacing: -0.02em;
    }}
    h1 {{
        font-weight: 800 !important;
        letter-spacing: -0.03em;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# SiteNova card, button and banner styles
st.markdown(
    """
    <style>
    .sn-card {
        background: linear-gradient(135deg, rgba(139,92,246,0.24), rgba(109,40,217,0.06));
        border: 1px solid rgba(139,92,246,0.6);
        border-radius: 18px;
        padding: 24px 26px;
        margin: 22px 0 10px 0;
        box-shadow: 0 0 45px rgba(139,92,246,0.22);
    }
    .sn-tag {
        font-size: 0.75rem; font-weight: 700; color: #C4B5FD;
        letter-spacing: 0.1em; text-transform: uppercase;
    }
    .sn-title {
        font-size: 1.55rem; font-weight: 800; color: #F4F4F6;
        letter-spacing: -0.02em; line-height: 1.2; margin: 6px 0 18px 0;
    }
    .sn-stats { display: flex; flex-wrap: wrap; gap: 28px; margin-bottom: 16px; }
    .sn-stat .v { font-size: 1.9rem; font-weight: 800; color: #C4B5FD; letter-spacing: -0.02em; }
    .sn-stat .l { font-size: 0.85rem; color: #9CA3AF; }
    .sn-ticks { font-size: 0.92rem; color: #F4F4F6; line-height: 1.8; margin-bottom: 18px; }
    .sn-btn {
        display: inline-block; background: #8B5CF6; color: #FFFFFF !important;
        padding: 12px 24px; border-radius: 999px; font-weight: 700;
        text-decoration: none !important;
    }
    .sn-btn:hover { background: #7C3AED; }
    .sn-fine { font-size: 0.75rem; color: #9CA3AF; margin-top: 14px; }
    .sn-note { color: #C4B5FD; font-weight: 700; margin: 4px 0 22px 0; }
    .sn-section { font-size: 1.15rem; font-weight: 800; color: #F4F4F6; margin: 18px 0 4px 0; }
    .sn-banner {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
        gap: 14px; padding: 20px 24px; margin: 28px 0 18px 0; border-radius: 16px;
        background: linear-gradient(135deg, #6D28D9, #8B5CF6);
    }
    .sn-banner .t { font-size: 1.2rem; font-weight: 800; color: #FFFFFF; }
    .sn-banner a {
        display: inline-block; background: #FFFFFF; color: #6D28D9 !important;
        padding: 10px 20px; border-radius: 999px; font-weight: 700;
        text-decoration: none !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Header ---

# Reserve the top spot now, fill it after the sliders since the hook uses their values
header = st.container()


# --- Inputs ---

st.markdown('<div class="sn-section">Your business</div>', unsafe_allow_html=True)
st.caption("Move the sliders to match your business. Every number below updates.")

with st.container(border=True):
    in1, in2 = st.columns(2)
    calls_per_day = in1.slider("Calls per day", 5, 80, 20)
    call_length = in2.slider("Average call length (minutes)", 1, 10, 4)
    new_customer_pct = in1.slider("Calls from new customers (%)", 5, 80, 30)
    customer_value = in2.number_input(
        "Average value of a new customer (AUD)", min_value=50, max_value=10000, value=300, step=50
    )

calls_per_month = calls_per_day * BUSINESS_DAYS
minutes_per_month = calls_per_month * call_length
calls_per_year = calls_per_month * 12


# --- AI provider pricing ---

# Monthly price incl. GST for each provider, same rules as the AI Cost tab.
# None = no published price at this volume, left out of the average.
def provider_prices(m, c):
    # m = minutes per month, c = calls per month
    prices = {
        "Siptalk": m * 0.275,
        "Yes AI": (599 + max(0, m - 1500) * 0.4) * 1.1,
        "AiDial": min(149 + max(0, c - 60) * 2.49, 249 + max(0, c - 150) * 1.99, 449 + max(0, c - 400) * 1.49),
        "Johnni.ai": min(
            49 + max(0, m - 60) * 0.5, 134 + max(0, m - 200) * 0.45,
            269 + max(0, m - 600) * 0.4, 809 + max(0, m - 1500) * 0.35,
        ) * 1.1,
        "AI Reception": min(599 + max(0, c - 500) * 1.5, 1299),
        "Waboom AI": 910 if m <= 1165 else (2230 if m <= 3030 else None),
        "AIssie": min(99 + max(0, m - 70) * 0.65, 250 + max(0, m - 500) * 0.65, 670 + max(0, m - 2000) * 0.65),
        "Valory": min(
            149 + max(0, m - 100) * 0.9, 299 + max(0, m - 250) * 0.7,
            499 + max(0, m - 700) * 0.5, 1299 + max(0, m - 3000) * 0.3,
        ),
        "AI Answering Service": 48 if c <= 200 else None,
        "HeyJodie": 199 * 1.1,
        "DentalReception": min(329 + max(0, m - 700) * 0.15, 599 + max(0, m - 1800) * 0.15),
    }
    return {name: price for name, price in prices.items() if price is not None}


ai_prices = provider_prices(minutes_per_month, calls_per_month)
ai_avg_year = sum(ai_prices.values()) / len(ai_prices) * 12
ai_min_year = min(ai_prices.values()) * 12


# --- Human cost (from the Human Cost tab via scenarios.csv) ---

csv = pd.read_csv("scenarios.csv")
human_cost = float(
    csv.loc[csv["Scenario"] == "Human receptionist", "Yearly cost"].iloc[0]
    .replace("$", "").replace(",", "")
)


# --- Missed calls ---

unanswered = calls_per_month * UNANSWERED_RATE
new_customers = unanswered * new_customer_pct / 100
lost_customers = new_customers * COMPETITOR_RATE
lost_revenue_month = lost_customers * customer_value
lost_revenue_year = lost_revenue_month * 12

# Hook at the top of the page
header.markdown(
    f"""<div style="display:inline-block; padding:6px 14px; border:1px solid rgba(139,92,246,0.45); border-radius:999px; color:{LAVENDER}; font-size:0.85rem; margin-bottom:14px;">● SiteNova AI · Cost Analysis</div>
<h1 style="font-size:2.7rem; line-height:1.08; margin:0 0 14px 0; color:{TEXT};">Your receptionist goes home at 5. <span style="color:{LAVENDER};">Your customers don't.</span></h1>
<p style="font-size:1.1rem; line-height:1.5; color:{MUTED}; margin:0 0 8px 0;">{UNANSWERED_RATE:.0%} of callers never reach a person. For a business taking {calls_per_day} calls a day, that's about <b style="color:{LAVENDER};">&#36;{lost_revenue_year:,.0f} a year</b> in customers calling someone else.</p>""",
    unsafe_allow_html=True,
)


# --- Scenarios table ---

sitenova_first_year = SITENOVA_SETUP + SITENOVA_MONTHLY * 12

df = pd.DataFrame(
    [
        ("Human receptionist", human_cost, HUMAN_HOURS, lost_revenue_year),
        ("AI receptionist (market average)", ai_avg_year, 168, 0),
        ("AI receptionist (cheapest)", ai_min_year, 168, 0),
        (SITENOVA_ROW, sitenova_first_year, 168, 0),
    ],
    columns=["Scenario", "Yearly cost", "Hours answering per week", "Revenue lost to unanswered calls per year"],
)
df["Share of week covered"] = df["Hours answering per week"] / 168
df["Total yearly cost incl. lost revenue"] = df["Yearly cost"] + df["Revenue lost to unanswered calls per year"]
df["Yearly saving vs human"] = df["Total yearly cost incl. lost revenue"].iloc[0] - df["Total yearly cost incl. lost revenue"]

# Shorter chart labels, SiteNova in bold lavender
LABELS = {
    "Human receptionist": "Human receptionist",
    "AI receptionist (market average)": "Other AI (market average)",
    "AI receptionist (cheapest)": "Other AI (cheapest)",
    SITENOVA_ROW: f"<b><span style='color:{LAVENDER}'>SiteNova AI</span></b>",
}
df["Label"] = df["Scenario"].map(LABELS)

human = df.iloc[0]
avg_ai = df.iloc[1]
sitenova = df.iloc[3]

# Days of a receptionist's total employment cost that cover SiteNova's first month
payback_days = (SITENOVA_SETUP + SITENOVA_MONTHLY) / (human_cost / 365)


# --- Helpers ---

def money(x):
    # &#36; instead of $ so Streamlit doesn't read it as LaTeX
    return f"&#36;{x:,.0f}"


def bar_colour(name):
    # SiteNova bright, other AI options muted, human in grey
    if name == "Human receptionist":
        return HUMAN
    if name == SITENOVA_ROW:
        return PURPLE
    return AI_OTHER


bar_colours = [bar_colour(name) for name in df["Scenario"]]
# Lavender outline on SiteNova's bar only
outline_widths = [2 if name == SITENOVA_ROW else 0 for name in df["Scenario"]]


def style_chart(fig, height, legend_y=-0.15):
    # Shared styling so every chart matches the brand
    fig.update_layout(
        barmode="stack",
        height=height,
        margin=dict(l=10, r=20, t=60, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=f"{FONT}, sans-serif", color=TEXT),
        title_font=dict(family=f"{FONT}, sans-serif", size=17, color=TEXT),
        legend=dict(orientation="h", y=legend_y, font=dict(color=MUTED)),
        hoverlabel=dict(font_family=f"{FONT}, sans-serif"),
    )
    fig.update_xaxes(title=None, gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED))
    fig.update_yaxes(title=None, tickfont=dict(color=TEXT))
    return fig


DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOUR_LABELS = [f"{h % 12 or 12}{'am' if h < 12 else 'pm'}" for h in range(24)]


def coverage_grid(open_hour, close_hour, weekdays_only):
    # 7x24 grid of 1 (answered) / 0 (nobody answering)
    grid = []
    for day in DAYS:
        is_weekend = day in ("Sat", "Sun")
        row = []
        for hour in range(24):
            answered = open_hour <= hour < close_hour and not (weekdays_only and is_weekend)
            row.append(1 if answered else 0)
        grid.append(row)
    return grid


# --- KPIs ---

st.markdown('<div class="sn-section">The results</div>', unsafe_allow_html=True)
st.caption(f"Australian small business, {calls_per_day} calls a day. Prices as at October 2026.")

col1, col2, col3 = st.columns(3)
col1.metric(
    "Average AI saving per year",
    f"${avg_ai['Yearly saving vs human']:,.0f}",
    help="Average across Australian AI receptionist providers, compared with a full-time receptionist. Includes missed-call revenue.",
)
col2.metric("A human costs", f"{human['Yearly cost'] / avg_ai['Yearly cost']:.1f}× more")
col3.metric(
    "Unanswered each week",
    f"{168 - HUMAN_HOURS} hrs",
    help="With a full-time receptionist: 38 of the 168 hours in a week are covered.",
)
col4, col5, _ = st.columns(3)
col4.metric("Cost per call: human", f"${human['Yearly cost'] / calls_per_year:,.2f}")
col5.metric("Cost per call: AI average", f"${avg_ai['Yearly cost'] / calls_per_year:,.2f}")


# --- SiteNova feature card ---

# No blank lines or indents inside the HTML, otherwise markdown breaks it
st.markdown(
    f"""<div class="sn-card">
<div class="sn-tag">Featured · SiteNova AI</div>
<div class="sn-title">Your first month costs less than one week of a receptionist.</div>
<div class="sn-stats">
<div class="sn-stat"><div class="v">{money(sitenova['Yearly saving vs human'])}</div><div class="l">Saved vs a receptionist in year one</div></div>
<div class="sn-stat"><div class="v">{payback_days:.0f} days</div><div class="l">To pay for itself</div></div>
<div class="sn-stat"><div class="v">&lt;2 wks</div><div class="l">To go live</div></div>
</div>
<div class="sn-ticks">✓ Answers calls 24/7 &nbsp;·&nbsp; ✓ Landing page + CRM setup included &nbsp;·&nbsp; ✓ Monthly reporting &nbsp;·&nbsp; ✓ No lock-in contracts</div>
<a class="sn-btn" href="{SITENOVA_URL}" target="_blank">Get your free AI audit →</a>
<div class="sn-fine">Savings based on SiteNova's Starter plan. Pricing varies by business, book a free AI audit for your quote. "Pays for itself" compares SiteNova's first month with a full-time receptionist's total employment cost.</div>
</div>""",
    unsafe_allow_html=True,
)


# --- Chart 1: total yearly cost incl. lost revenue ---

# SiteNova's price varies by client, so show its saving instead of its cost
cost_hover = [
    f"SiteNova AI<br>Saves ${row['Yearly saving vs human']:,.0f} a year vs a receptionist"
    if row["Scenario"] == SITENOVA_ROW
    else f"{row['Scenario']}<br>Cost: ${row['Yearly cost']:,.0f}"
    for _, row in df.iterrows()
]

fig = go.Figure()
# Legend hidden: one series with mixed colours, the y-axis labels already explain it
fig.add_bar(
    y=df["Label"], x=df["Yearly cost"], orientation="h",
    name="Yearly cost", showlegend=False,
    marker=dict(color=bar_colours, line=dict(color=LAVENDER, width=outline_widths)),
    hovertext=cost_hover,
    hovertemplate="%{hovertext}<extra></extra>",
)
fig.add_bar(
    y=df["Label"], x=df["Revenue lost to unanswered calls per year"], orientation="h",
    name="Revenue lost to unanswered calls", marker_color=LOST,
    customdata=df["Scenario"],
    hovertemplate="%{customdata}<br>Lost revenue: $%{x:,.0f}<extra></extra>",
)
for _, row in df.iterrows():
    is_sitenova = row["Scenario"] == SITENOVA_ROW
    if is_sitenova:
        label = f"<b>Saves ${row['Yearly saving vs human']:,.0f} a year</b>"
    else:
        label = f"<b>${row['Total yearly cost incl. lost revenue']:,.0f}</b>"
    fig.add_annotation(
        x=row["Total yearly cost incl. lost revenue"], y=row["Label"],
        text=label,
        showarrow=False, xanchor="left", xshift=6,
        font=dict(family=f"{FONT}, sans-serif", color=LAVENDER if is_sitenova else MUTED,
                  size=15 if is_sitenova else 13),
    )
fig.update_layout(title="Total yearly cost, including lost calls")
style_chart(fig, height=380)
# Extra headroom on the x-axis so the total labels don't get clipped
fig.update_xaxes(
    tickprefix="$", tickformat=",.0f",
    range=[0, df["Total yearly cost incl. lost revenue"].max() * 1.18],
)
st.plotly_chart(fig, config={"displayModeBar": False})
st.caption(f"AI market figures use the {len(ai_prices)} Australian providers with a published price at this call volume.")


# --- Chart 2: money saved over the first year ---

# Only the running saving is shown, not SiteNova's own cost line (pricing varies by client)
months = list(range(13))
# Wages saved + missed-call revenue won back, so month 12 matches the card
saved = [
    max(0, (human_cost / 12 + lost_revenue_month) * m - (SITENOVA_SETUP + SITENOVA_MONTHLY * m))
    for m in months
]

savings_chart = go.Figure()
savings_chart.add_scatter(
    x=months, y=saved, name="Saved with SiteNova", mode="lines+markers",
    line=dict(color=PURPLE, width=4), marker=dict(size=6),
    fill="tozeroy", fillcolor="rgba(139,92,246,0.18)",
    hovertemplate="Month %{x}: $%{y:,.0f} saved<extra></extra>",
)
savings_chart.add_annotation(
    x=12, y=saved[-1],
    text=f"<b>${saved[-1]:,.0f} saved</b>", showarrow=False, xanchor="right", yanchor="bottom",
    yshift=10, font=dict(family=f"{FONT}, sans-serif", color=LAVENDER, size=16),
)
savings_chart.update_layout(title="Money saved with SiteNova in the first 12 months", showlegend=False)
style_chart(savings_chart, height=360)
savings_chart.update_xaxes(dtick=1, range=[0, 12.3], title=dict(text="Months after switching", font=dict(color=MUTED, size=12)))
savings_chart.update_yaxes(
    tickprefix="$", tickformat=",.0f", gridcolor=GRID, tickfont=dict(color=MUTED),
    range=[0, saved[-1] * 1.2],
)
st.plotly_chart(savings_chart, config={"displayModeBar": False})
st.caption(
    "Compared with a full-time receptionist: total employment cost plus revenue from calls "
    "that would otherwise go unanswered. Based on SiteNova's Starter plan."
)


# --- Chart 3: missed-call funnel ---

funnel = go.Figure(go.Funnel(
    y=["Calls per month", "Don't reach a person", "Are new customers", "Call a competitor instead"],
    x=[calls_per_month, unanswered, new_customers, lost_customers],
    texttemplate="<b>%{x:,.0f}</b>",
    textfont=dict(color=TEXT),
    marker=dict(color=[HUMAN, "#7A6F8F", "#A0727F", LOST]),
    connector=dict(fillcolor="rgba(255,255,255,0.04)"),
    hovertemplate="%{y}: %{x:,.1f}<extra></extra>",
))
funnel.update_layout(title=f"How a business loses ${lost_revenue_month:,.0f} a month to unanswered calls")
style_chart(funnel, height=360)
st.plotly_chart(funnel, config={"displayModeBar": False})
st.caption(
    f"Assumes {UNANSWERED_RATE:.0%} of callers don't reach a person (Invoca 2026), "
    f"{new_customer_pct}% of calls are new customers, "
    f"{COMPETITOR_RATE:.0%} call a competitor straight away (CallRail 2025), "
    f"and an average customer is worth \\${customer_value:,}."
)
st.markdown(
    f'<div class="sn-note">With SiteNova answering every call, those {unanswered:.0f} unanswered calls a month drop to zero.</div>',
    unsafe_allow_html=True,
)


# --- Chart 4: weekly coverage heat map ---

grids = [
    (coverage_grid(9, 17, weekdays_only=True), HUMAN),
    (coverage_grid(0, 24, weekdays_only=False), PURPLE),
]

heat = make_subplots(
    rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.14,
    subplot_titles=("Human receptionist: office hours only", "SiteNova AI: every hour, every day"),
)
for i, (grid, colour) in enumerate(grids, start=1):
    labels = [["Answered" if cell else "Nobody answering" for cell in row] for row in grid]
    heat.add_trace(
        go.Heatmap(
            z=grid, x=HOUR_LABELS, y=DAYS, text=labels,
            colorscale=[[0, OFF], [1, colour]], zmin=0, zmax=1,
            showscale=False, xgap=2, ygap=2,
            hovertemplate="%{y} %{x}: %{text}<extra></extra>",
        ),
        row=i, col=1,
    )

heat.update_layout(title="When the phone gets answered")
style_chart(heat, height=460)
heat.update_yaxes(autorange="reversed", showgrid=False)   # Monday at the top
heat.update_xaxes(showgrid=False, tickvals=HOUR_LABELS[::3])
# Left-align the subplot titles, SiteNova's in lavender
heat.update_annotations(x=0, xanchor="left", font=dict(family=f"{FONT}, sans-serif", size=13, color=MUTED))
heat.layout.annotations[1].update(font=dict(color=LAVENDER, size=14), text="<b>SiteNova AI: every hour, every day</b>")
st.plotly_chart(heat, config={"displayModeBar": False})
st.caption("Illustrative: a typical receptionist works weekday office hours (9am to 5pm). Nights, weekends and public holidays go unanswered.")


# --- Call to action ---

st.markdown(
    f"""<div class="sn-banner">
<div class="t">Stop missing calls. Start booking them.</div>
<a href="{SITENOVA_URL}" target="_blank">Get your free AI audit →</a>
</div>""",
    unsafe_allow_html=True,
)


# --- Raw data + sources ---

with st.expander("See the data"):
    st.dataframe(
        # SiteNova left out so its price isn't shown
        df[df["Scenario"] != SITENOVA_ROW].drop(columns="Label"),
        hide_index=True,
        column_config={
            "Yearly cost": st.column_config.NumberColumn(format="dollar"),
            "Revenue lost to unanswered calls per year": st.column_config.NumberColumn(format="dollar"),
            "Total yearly cost incl. lost revenue": st.column_config.NumberColumn(format="dollar"),
            "Yearly saving vs human": st.column_config.NumberColumn(format="dollar"),
            "Share of week covered": st.column_config.NumberColumn(format="percent"),
        },
    )

# \$ escapes the dollar sign, otherwise Streamlit renders it as LaTeX
st.caption(
    "Sources: Fair Work Clerks Award pay guide (1 July 2026), ATO, WorkSafe Victoria, "
    "published prices of 10 Australian AI receptionist providers, Invoca 2026, CallRail 2025. "
    "SiteNova AI savings based on its Starter plan, pricing varies by business."
)
