import streamlit as st
import pandas as pd
from datetime import date, timedelta

st.set_page_config(page_title="Snowflake Org Carbon Impact", page_icon="🌍", layout="wide")

# --- Connection ---
conn = st.connection("snowflake")

# --- Constants ---
PUE_DEFAULT = 1.2
WH_PER_CREDIT = 18.48  # 8 vCPUs * 2.1 Wh/vCPU * 1.1 metadata overhead
WATTS_PER_TB = 0.89
REPLICATION_FACTOR = 3
HOURS_PER_YEAR = 8760

WORKLOAD_CATEGORY_MAP = {
    "WAREHOUSE_METERING": "Data Engineering",
    "AUTO_CLUSTERING": "Data Engineering",
    "MATERIALIZED_VIEW": "Data Engineering",
    "PIPE": "Data Engineering",
    "SNOWPIPE_STREAMING": "Data Engineering",
    "REPLICATION": "Data Engineering",
    "SEARCH_OPTIMIZATION": "Data Engineering",
    "SERVERLESS_TASK": "Data Engineering",
    "COPY_FILES": "Data Engineering",
    "AI_SERVICES": "AI",
    "AI_FUNCTIONS": "AI",
    "AI_INFERENCE": "AI",
    "CORTEX_CODE_SNOWSIGHT": "AI",
    "CORTEX_CODE_CLI": "AI",
    "CORTEX_CODE_DESKTOP": "AI",
    "CORTEX_AGENTS": "AI",
    "CORTEX_SEARCH": "AI",
    "SNOWFLAKE_INTELLIGENCE": "AI",
    "CORTEX_ANALYST": "AI",
    "SNOWPARK_CONTAINER_SERVICES": "Collaboration & Application",
    "WAREHOUSE_METERING_READER": "Collaboration & Application",
    "LISTING_AUTO_FULFILLMENT": "Collaboration & Application",
    "QUERY_ACCELERATION": "Collaboration & Application",
    "DATA_EXCHANGE": "Collaboration & Application",
    "DATA_SHARING": "Collaboration & Application",
    "TELEMETRY_DATA_INGEST": "Collaboration & Application",
    "TRUST_CENTER": "Collaboration & Application",
}

REGION_EMISSION_FACTORS = {
    "AWS_US_WEST_2": {"name": "Oregon", "intensity": 0.05, "wue_direct": 0.5, "wue_indirect": 1.0},
    "AWS_US_EAST_1": {"name": "Virginia", "intensity": 0.28, "wue_direct": 1.5, "wue_indirect": 3.0},
    "AWS_US_EAST_2": {"name": "Ohio", "intensity": 0.35, "wue_direct": 1.5, "wue_indirect": 3.0},
    "AWS_EU_CENTRAL_1": {"name": "Frankfurt", "intensity": 0.34, "wue_direct": 1.2, "wue_indirect": 2.0},
    "AWS_EU_WEST_1": {"name": "Ireland", "intensity": 0.25, "wue_direct": 0.8, "wue_indirect": 1.5},
    "AWS_EU_WEST_2": {"name": "London", "intensity": 0.20, "wue_direct": 0.8, "wue_indirect": 1.5},
    "AWS_EU_WEST_3": {"name": "Paris", "intensity": 0.06, "wue_direct": 0.8, "wue_indirect": 1.5},
    "AWS_EU_NORTH_1": {"name": "Stockholm", "intensity": 0.02, "wue_direct": 0.3, "wue_indirect": 0.5},
    "AWS_CA_CENTRAL_1": {"name": "Montreal", "intensity": 0.03, "wue_direct": 0.3, "wue_indirect": 0.5},
    "AWS_AP_SOUTHEAST_1": {"name": "Singapore", "intensity": 0.40, "wue_direct": 1.5, "wue_indirect": 3.0},
    "AWS_AP_SOUTHEAST_2": {"name": "Sydney", "intensity": 0.55, "wue_direct": 1.5, "wue_indirect": 3.0},
    "AWS_AP_NORTHEAST_1": {"name": "Tokyo", "intensity": 0.45, "wue_direct": 1.5, "wue_indirect": 3.0},
    "AWS_AP_SOUTH_1": {"name": "Mumbai", "intensity": 0.70, "wue_direct": 1.5, "wue_indirect": 3.0},
    "AZURE_WESTEUROPE": {"name": "Netherlands", "intensity": 0.30, "wue_direct": 1.2, "wue_indirect": 2.0},
    "AZURE_EASTUS2": {"name": "Virginia", "intensity": 0.28, "wue_direct": 1.5, "wue_indirect": 3.0},
    "AZURE_WESTUS2": {"name": "Washington", "intensity": 0.05, "wue_direct": 0.5, "wue_indirect": 1.0},
    "AZURE_NORTHEUROPE": {"name": "Ireland", "intensity": 0.25, "wue_direct": 0.8, "wue_indirect": 1.5},
    "GCP_US_CENTRAL1": {"name": "Iowa", "intensity": 0.24, "wue_direct": 1.5, "wue_indirect": 3.0},
    "GCP_EUROPE_WEST1": {"name": "Belgium", "intensity": 0.15, "wue_direct": 1.2, "wue_indirect": 2.0},
    "GCP_EUROPE_WEST3": {"name": "Frankfurt", "intensity": 0.34, "wue_direct": 1.2, "wue_indirect": 2.0},
    "GCP_EUROPE_WEST4": {"name": "Netherlands", "intensity": 0.30, "wue_direct": 1.2, "wue_indirect": 2.0},
    "GCP_EUROPE_NORTH1": {"name": "Finland", "intensity": 0.08, "wue_direct": 0.3, "wue_indirect": 0.5},
}

DEFAULT_FACTORS = {"name": "Unknown", "intensity": 0.30, "wue_direct": 1.2, "wue_indirect": 2.0}


def get_region_factors(region: str) -> dict:
    if not region:
        return DEFAULT_FACTORS
    for key, val in REGION_EMISSION_FACTORS.items():
        if key in region or region in key:
            return val
    return DEFAULT_FACTORS


def compute_credit_co2(credits, grid_intensity: float, pue: float) -> dict:
    energy_kwh = float(credits) * WH_PER_CREDIT * pue / 1000
    co2_kg = energy_kwh * grid_intensity
    return {"energy_kwh": energy_kwh, "co2_kg": co2_kg}


def compute_storage_co2(storage_tb, grid_intensity: float, days: int) -> dict:
    annual_energy_kwh = float(storage_tb) * WATTS_PER_TB * HOURS_PER_YEAR * REPLICATION_FACTOR / 1000
    period_energy_kwh = annual_energy_kwh * (days / 365)
    co2_kg = period_energy_kwh * grid_intensity
    return {"energy_kwh": period_energy_kwh, "co2_kg": co2_kg}


# --- Detect mode: Org-level vs Account-level ---
@st.cache_data(ttl=3600)
def detect_org_access():
    try:
        result = conn.query("SELECT COUNT(*) AS CNT FROM SNOWFLAKE.ORGANIZATION_USAGE.METERING_DAILY_HISTORY WHERE USAGE_DATE >= DATEADD('day', -7, CURRENT_DATE())")
        return result["CNT"].iloc[0] > 0
    except Exception:
        return False


@st.cache_data(ttl=3600)
def get_current_region():
    result = conn.query("SELECT CURRENT_REGION() AS REGION, CURRENT_ACCOUNT_NAME() AS ACCOUNT_NAME")
    return result["REGION"].iloc[0], result["ACCOUNT_NAME"].iloc[0]


has_org_access = detect_org_access()
current_region, current_account = get_current_region()

# --- Sidebar ---
st.sidebar.title("⚙️ Configuration")

if has_org_access:
    st.sidebar.success("Organization-level access detected")
    data_scope = "Organization"
else:
    st.sidebar.info("Using account-level data (ORGADMIN not available)")
    data_scope = "Account"

st.sidebar.caption(f"Region: **{current_region}**")

days_back = st.sidebar.slider("Period (days)", min_value=7, max_value=365, value=30)
start_date = date.today() - timedelta(days=days_back)
end_date = date.today()
st.sidebar.caption(f"{start_date} → {end_date}")

pue = st.sidebar.slider("PUE (Power Usage Effectiveness)", min_value=1.0, max_value=1.8, value=PUE_DEFAULT, step=0.05)

# --- Data fetching ---

@st.cache_data(ttl=600)
def fetch_metering_org(days: int):
    return conn.query(f"""
    SELECT
        ACCOUNT_NAME,
        REGION,
        SERVICE_TYPE,
        USAGE_DATE AS USAGE_DAY,
        SUM(CREDITS_USED) AS CREDITS_USED
    FROM SNOWFLAKE.ORGANIZATION_USAGE.METERING_DAILY_HISTORY
    WHERE USAGE_DATE >= DATEADD('day', -{days}, CURRENT_DATE())
    GROUP BY 1, 2, 3, 4
    ORDER BY USAGE_DAY DESC
    """)


@st.cache_data(ttl=600)
def fetch_metering_account(days: int):
    return conn.query(f"""
    SELECT
        CURRENT_ACCOUNT_NAME() AS ACCOUNT_NAME,
        CURRENT_REGION() AS REGION,
        SERVICE_TYPE,
        DATE_TRUNC('day', START_TIME) AS USAGE_DAY,
        SUM(CREDITS_USED) AS CREDITS_USED
    FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_HISTORY
    WHERE START_TIME >= DATEADD('day', -{days}, CURRENT_TIMESTAMP())
    GROUP BY 1, 2, 3, 4
    ORDER BY USAGE_DAY DESC
    """)


@st.cache_data(ttl=600)
def fetch_storage_org(days: int):
    return conn.query(f"""
    SELECT
        ACCOUNT_NAME,
        USAGE_DATE,
        AVERAGE_STAGE_BYTES + AVERAGE_DATABASE_BYTES + AVERAGE_FAILSAFE_BYTES AS TOTAL_BYTES
    FROM SNOWFLAKE.ORGANIZATION_USAGE.STORAGE_DAILY_HISTORY
    WHERE USAGE_DATE >= DATEADD('day', -{days}, CURRENT_DATE())
    """)


@st.cache_data(ttl=600)
def fetch_storage_account(days: int):
    return conn.query(f"""
    SELECT
        CURRENT_ACCOUNT_NAME() AS ACCOUNT_NAME,
        USAGE_DATE,
        STORAGE_BYTES + STAGE_BYTES + FAILSAFE_BYTES AS TOTAL_BYTES
    FROM SNOWFLAKE.ACCOUNT_USAGE.STORAGE_USAGE
    WHERE USAGE_DATE >= DATEADD('day', -{days}, CURRENT_DATE())
    """)


# Load data
try:
    if has_org_access:
        metering_df = fetch_metering_org(days_back)
        storage_df = fetch_storage_org(days_back)
    else:
        metering_df = fetch_metering_account(days_back)
        storage_df = fetch_storage_account(days_back)
except Exception as e:
    st.error(f"Failed to query usage views.\n\nError: {e}")
    st.stop()

if metering_df.empty:
    st.warning("No metering data found for the selected period.")
    st.stop()

# --- Sidebar: account filter ---
all_accounts = sorted(metering_df["ACCOUNT_NAME"].unique().tolist())
if len(all_accounts) > 1:
    selected_accounts = st.sidebar.multiselect("Filter Accounts", options=all_accounts, default=all_accounts)
else:
    selected_accounts = all_accounts

if not selected_accounts:
    st.warning("Please select at least one account.")
    st.stop()

metering_df = metering_df[metering_df["ACCOUNT_NAME"].isin(selected_accounts)]
storage_df = storage_df[storage_df["ACCOUNT_NAME"].isin(selected_accounts)]

# --- Compute Carbon Impact ---

metering_df["WORKLOAD"] = metering_df["SERVICE_TYPE"].map(WORKLOAD_CATEGORY_MAP).fillna("Other")

# Get region for each account
account_regions = {}
for account in selected_accounts:
    acct_data = metering_df[metering_df["ACCOUNT_NAME"] == account]
    if not acct_data.empty and "REGION" in acct_data.columns:
        regions = acct_data["REGION"].dropna()
        if not regions.empty:
            account_regions[account] = regions.mode().iloc[0]
            continue
    account_regions[account] = current_region

# Compute CO2 for compute workloads
compute_results = []
for _, row in metering_df.iterrows():
    region = row.get("REGION", current_region) or current_region
    factors = get_region_factors(region)
    impact = compute_credit_co2(row["CREDITS_USED"], factors["intensity"], pue)
    compute_results.append({
        "ACCOUNT_NAME": row["ACCOUNT_NAME"],
        "REGION": region,
        "REGION_NAME": factors["name"],
        "SERVICE_TYPE": row["SERVICE_TYPE"],
        "WORKLOAD": row["WORKLOAD"],
        "USAGE_DAY": row["USAGE_DAY"],
        "CREDITS_USED": row["CREDITS_USED"],
        "ENERGY_KWH": impact["energy_kwh"],
        "CO2_KG": impact["co2_kg"],
    })

compute_impact_df = pd.DataFrame(compute_results)

# Compute CO2 for storage
storage_results = []
for account in selected_accounts:
    account_storage = storage_df[storage_df["ACCOUNT_NAME"] == account]
    if account_storage.empty:
        continue
    avg_bytes = account_storage["TOTAL_BYTES"].mean()
    avg_tb = avg_bytes / (1024**4) if pd.notna(avg_bytes) else 0
    region = account_regions.get(account, current_region)
    factors = get_region_factors(region)
    impact = compute_storage_co2(avg_tb, factors["intensity"], days_back)
    storage_results.append({
        "ACCOUNT_NAME": account,
        "REGION": region,
        "REGION_NAME": factors["name"],
        "SERVICE_TYPE": "STORAGE",
        "WORKLOAD": "Storage",
        "CREDITS_USED": 0,
        "ENERGY_KWH": impact["energy_kwh"],
        "CO2_KG": impact["co2_kg"],
    })

storage_impact_df = pd.DataFrame(storage_results) if storage_results else pd.DataFrame()

# Combine all impacts
cols = ["ACCOUNT_NAME", "REGION_NAME", "WORKLOAD", "CREDITS_USED", "ENERGY_KWH", "CO2_KG"]
if not compute_impact_df.empty and not storage_impact_df.empty:
    all_impact_df = pd.concat([compute_impact_df[cols], storage_impact_df[cols]], ignore_index=True)
elif not compute_impact_df.empty:
    all_impact_df = compute_impact_df[cols]
else:
    all_impact_df = pd.DataFrame(columns=cols)

# --- Header ---
st.title("🌍 Snowflake Carbon Impact Dashboard")
st.caption(f"Estimated carbon emissions • {data_scope} scope • {len(selected_accounts)} account(s) • Last {days_back} days • Region: {current_region}")

# --- KPI Cards ---
total_co2_kg = all_impact_df["CO2_KG"].sum()
total_energy_kwh = all_impact_df["ENERGY_KWH"].sum()
total_credits = all_impact_df["CREDITS_USED"].sum()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total CO₂", f"{total_co2_kg:,.2f} kg", help="Total estimated carbon emissions")
col2.metric("Energy Consumed", f"{total_energy_kwh:,.2f} kWh", help="Total estimated energy consumption")
col3.metric("Equivalent km Driven", f"{total_co2_kg * 4.5:,.0f} km", help="1 kg CO₂ ≈ 4.5 km in an avg EU car")
col4.metric("Smartphone Charges", f"{total_energy_kwh * 100:,.0f}", help="1 kWh ≈ 100 smartphone charges")

st.divider()

# --- Charts ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("CO₂ by Workload Category")
    workload_summary = all_impact_df.groupby("WORKLOAD").agg(
        CO2_KG=("CO2_KG", "sum"),
        ENERGY_KWH=("ENERGY_KWH", "sum"),
        CREDITS=("CREDITS_USED", "sum"),
    ).reset_index().sort_values("CO2_KG", ascending=False)

    if not workload_summary.empty:
        st.bar_chart(workload_summary, x="WORKLOAD", y="CO2_KG", color="WORKLOAD", horizontal=False)
        st.dataframe(
            workload_summary.rename(columns={"CO2_KG": "CO₂ (kg)", "ENERGY_KWH": "Energy (kWh)", "CREDITS": "Credits"}).round(3),
            hide_index=True, use_container_width=True,
        )

with col_right:
    st.subheader("CO₂ by Account")
    account_summary = all_impact_df.groupby("ACCOUNT_NAME").agg(
        CO2_KG=("CO2_KG", "sum"),
        ENERGY_KWH=("ENERGY_KWH", "sum"),
        CREDITS=("CREDITS_USED", "sum"),
    ).reset_index().sort_values("CO2_KG", ascending=False)

    if not account_summary.empty:
        st.bar_chart(account_summary, x="ACCOUNT_NAME", y="CO2_KG", horizontal=False)
        st.dataframe(
            account_summary.rename(columns={"CO2_KG": "CO₂ (kg)", "ENERGY_KWH": "Energy (kWh)", "CREDITS": "Credits"}).round(3),
            hide_index=True, use_container_width=True,
        )

st.divider()

# --- Trend Over Time ---
st.subheader("CO₂ Emissions Over Time")

if not compute_impact_df.empty and "USAGE_DAY" in compute_impact_df.columns:
    daily_trend = compute_impact_df.groupby(["USAGE_DAY", "WORKLOAD"]).agg(
        CO2_KG=("CO2_KG", "sum"),
    ).reset_index()
    daily_trend["USAGE_DAY"] = pd.to_datetime(daily_trend["USAGE_DAY"])
    daily_trend = daily_trend.sort_values("USAGE_DAY")

    st.line_chart(daily_trend, x="USAGE_DAY", y="CO2_KG", color="WORKLOAD")
else:
    st.info("No daily trend data available.")

st.divider()

# --- Stacked view: Account x Workload ---
st.subheader("CO₂ Breakdown: Account × Workload")

pivot_df = all_impact_df.groupby(["ACCOUNT_NAME", "WORKLOAD"])["CO2_KG"].sum().reset_index()
pivot_table = pivot_df.pivot_table(index="ACCOUNT_NAME", columns="WORKLOAD", values="CO2_KG", fill_value=0)

if not pivot_table.empty:
    st.bar_chart(pivot_table)
    with st.expander("View detailed table"):
        display_pivot = pivot_table.copy()
        display_pivot["Total CO₂ (kg)"] = display_pivot.sum(axis=1)
        st.dataframe(display_pivot.sort_values("Total CO₂ (kg)", ascending=False).round(3), use_container_width=True)

st.divider()

# --- Region Comparison ---
st.subheader("🌐 Region Comparison: What If?")
st.caption("See how your carbon footprint would change if workloads ran in a different region.")

comparison_regions = st.multiselect(
    "Compare with regions",
    options=[f"{k} ({v['name']})" for k, v in REGION_EMISSION_FACTORS.items()],
    default=["AWS_EU_NORTH_1 (Stockholm)", "AWS_US_WEST_2 (Oregon)", "AWS_EU_WEST_3 (Paris)"],
)

if comparison_regions and total_energy_kwh > 0:
    comparison_data = [{"Region": f"Current ({current_region})", "CO₂ (kg)": total_co2_kg}]
    for region_str in comparison_regions:
        region_key = region_str.split(" (")[0]
        factors = get_region_factors(region_key)
        alt_co2 = total_energy_kwh * factors["intensity"]
        comparison_data.append({"Region": f"{factors['name']} ({region_key})", "CO₂ (kg)": alt_co2})

    comparison_df = pd.DataFrame(comparison_data)
    st.bar_chart(comparison_df, x="Region", y="CO₂ (kg)")

    best = comparison_df.loc[comparison_df["CO₂ (kg)"].idxmin()]
    if best["CO₂ (kg)"] < total_co2_kg:
        savings = total_co2_kg - best["CO₂ (kg)"]
        pct = (savings / total_co2_kg * 100) if total_co2_kg > 0 else 0
        st.success(f"Moving to **{best['Region']}** could save **{savings:,.2f} kg CO₂** ({pct:.0f}% reduction)")

st.divider()

# --- Service Type Detail ---
with st.expander("📋 Full Service Type Breakdown"):
    service_detail = compute_impact_df.groupby(["SERVICE_TYPE", "WORKLOAD"]).agg(
        CREDITS=("CREDITS_USED", "sum"),
        ENERGY_KWH=("ENERGY_KWH", "sum"),
        CO2_KG=("CO2_KG", "sum"),
    ).reset_index().sort_values("CO2_KG", ascending=False)
    st.dataframe(
        service_detail.rename(columns={"CO2_KG": "CO₂ (kg)", "ENERGY_KWH": "Energy (kWh)", "CREDITS": "Credits"}).round(4),
        hide_index=True, use_container_width=True,
    )

# --- Methodology ---
with st.expander("📐 Methodology"):
    st.markdown("""
**Compute (credit-based model)**
- 8 vCPUs per credit × 2.1 Wh/vCPU × 1.1 (metadata overhead) = **18.48 Wh per credit**
- Energy (kWh) = credits × 18.48 × PUE / 1000
- CO₂ (kg) = Energy × grid carbon intensity (region-specific)

**Storage**
- 0.89 W/TB × 8,760 hours × 3 AZ replication / 1000 → kWh/year/TB
- Pro-rated to selected period

**Grid Carbon Intensity (kgCO₂/kWh)**
| Region | Intensity | Source |
|--------|-----------|--------|
| Paris (AWS_EU_WEST_3) | 0.06 | French nuclear grid |
| Stockholm | 0.02 | Hydro + nuclear |
| Oregon | 0.05 | Hydroelectric |
| Frankfurt | 0.34 | Coal + renewables |
| Virginia | 0.28 | Mixed |

**Sources**: Etsy Cloud Jewels, IEA Emissions Factors 2025, Electricity Maps, Samsi et al. 2023
    """)

# --- Disclaimer ---
st.divider()
st.caption(
    "⚠️ **Disclaimer**: These are rough estimates based on public benchmarks. "
    "Actual Snowflake infrastructure efficiency, PUE, and cooling technology are not publicly disclosed. "
    "This is not official Snowflake guidance."
)
