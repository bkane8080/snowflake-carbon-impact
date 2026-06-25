---
name: snowflake-carbon-impact
description: "Estimate and visualize the carbon footprint (CO2, energy, water) of a Snowflake account or organization. Deploys a Streamlit dashboard showing emissions by workload category (Storage, Data Engineering, AI, Collaboration & Application) and by account. Use when: carbon footprint, environmental impact, sustainability, green IT, energy usage of Snowflake, CO2 emissions, ecological cost, ESG reporting, carbon estimation, green cloud. Triggers: carbon impact, carbon footprint, CO2, green, sustainability, energy usage, ecological cost, climate impact, carbon emissions, ESG, green cloud, environmental dashboard."
---

# Snowflake Carbon Impact

Estimates energy consumption and CO2 emissions from Snowflake usage and deploys a Streamlit dashboard for visualization. Works at both account level (ACCOUNT_USAGE) and organization level (ORGANIZATION_USAGE with ORGADMIN).

## Methodology

Two complementary models:

### Credit-Based Model (Compute)
```
wh_per_credit = 8 vCPUs × 2.1 Wh/vCPU × 1.1 metadata = 18.48 Wh
energy_kwh = credits × 18.48 × PUE / 1000
co2_kg = energy_kwh × grid_carbon_intensity
```
Source: Etsy Cloud Jewels benchmark, IEA Emissions Factors 2025.

### Storage Model
```
energy_kwh/year = storage_TB × 0.89 W/TB × 8760h × 3 AZ / 1000
co2_kg = energy_kwh × grid_carbon_intensity (pro-rated to period)
```

### Token-Based Model (AI workloads, optional enrichment)
```
energy_kwh = active_params_B × tokens × 7.6e-9 × PUE
co2_kg = energy_kwh × grid_intensity + tokens × 3e-6 (embodied)
```
Source: Samsi et al. 2023. Used when CORTEX_AISQL_USAGE_HISTORY has token data.

## Workload Classification

| Category | Service Types |
|----------|--------------|
| Storage | From STORAGE_USAGE / STORAGE_DAILY_HISTORY |
| Data Engineering | WAREHOUSE_METERING, AUTO_CLUSTERING, PIPE, SERVERLESS_TASK, COPY_FILES, REPLICATION, SEARCH_OPTIMIZATION, SNOWPIPE_STREAMING, MATERIALIZED_VIEW |
| AI | AI_SERVICES, AI_FUNCTIONS, AI_INFERENCE, CORTEX_CODE_*, CORTEX_AGENTS, CORTEX_SEARCH, CORTEX_ANALYST, SNOWFLAKE_INTELLIGENCE |
| Collaboration & Application | SNOWPARK_CONTAINER_SERVICES, WAREHOUSE_METERING_READER, DATA_SHARING, LISTING_AUTO_FULFILLMENT, TRUST_CENTER, TELEMETRY_DATA_INGEST, QUERY_ACCELERATION |

## Region Emission Factors

**Load** `references/emission_factors.md` for the full table of grid carbon intensities by Snowflake region.

Key values (kgCO2/kWh): Stockholm 0.02, Montreal 0.03, Oregon 0.05, Paris 0.06, Belgium 0.15, London 0.20, Ireland 0.25, Virginia 0.28, Frankfurt 0.34, Singapore 0.40, Mumbai 0.70.

Default for unknown regions: 0.30

## Workflow

### Step 1: Detect Environment

1. **Run** `SELECT CURRENT_REGION(), CURRENT_ACCOUNT_NAME(), CURRENT_ROLE()` to identify the account context.
2. **Check** org-level access:
   ```sql
   SELECT COUNT(*) FROM SNOWFLAKE.ORGANIZATION_USAGE.METERING_DAILY_HISTORY
   WHERE USAGE_DATE >= DATEADD('day', -7, CURRENT_DATE())
   ```
   If count > 0 → org mode (multi-account). Otherwise → account mode (single account).

3. **Map** the region to emission factors from `references/emission_factors.md`.

**Present** detected environment to user. Allow region/PUE override.

### Step 2: Determine Scope

**Ask** user:
```
Configuration:
- Period: Last N days (default: 30)
- PUE override? (default: 1.2)
- Specific accounts to include? (org mode only)
- Output: Streamlit app / SQL report / both?
```

**⚠️ STOP**: Confirm scope before proceeding.

### Step 3: Query Usage Data

**Account mode** — use `SNOWFLAKE.ACCOUNT_USAGE`:
```sql
-- Compute credits by service type and day
SELECT
    CURRENT_ACCOUNT_NAME() AS ACCOUNT_NAME,
    CURRENT_REGION() AS REGION,
    SERVICE_TYPE,
    DATE_TRUNC('day', START_TIME) AS USAGE_DAY,
    SUM(CREDITS_USED) AS CREDITS_USED
FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_HISTORY
WHERE START_TIME >= DATEADD('day', -<DAYS>, CURRENT_TIMESTAMP())
GROUP BY 1, 2, 3, 4
ORDER BY USAGE_DAY DESC;

-- Storage
SELECT
    CURRENT_ACCOUNT_NAME() AS ACCOUNT_NAME,
    USAGE_DATE,
    STORAGE_BYTES + STAGE_BYTES + FAILSAFE_BYTES AS TOTAL_BYTES
FROM SNOWFLAKE.ACCOUNT_USAGE.STORAGE_USAGE
WHERE USAGE_DATE >= DATEADD('day', -<DAYS>, CURRENT_DATE());
```

**Org mode** — use `SNOWFLAKE.ORGANIZATION_USAGE`:
```sql
-- Compute credits by account, service type, and day
SELECT
    ACCOUNT_NAME, REGION, SERVICE_TYPE, USAGE_DATE AS USAGE_DAY,
    SUM(CREDITS_USED) AS CREDITS_USED
FROM SNOWFLAKE.ORGANIZATION_USAGE.METERING_DAILY_HISTORY
WHERE USAGE_DATE >= DATEADD('day', -<DAYS>, CURRENT_DATE())
GROUP BY 1, 2, 3, 4;

-- Storage by account
SELECT
    ACCOUNT_NAME, USAGE_DATE,
    AVERAGE_STAGE_BYTES + AVERAGE_DATABASE_BYTES + AVERAGE_FAILSAFE_BYTES AS TOTAL_BYTES
FROM SNOWFLAKE.ORGANIZATION_USAGE.STORAGE_DAILY_HISTORY
WHERE USAGE_DATE >= DATEADD('day', -<DAYS>, CURRENT_DATE());
```

### Step 4: Compute Carbon Impact

For each row of metering data:
1. Map SERVICE_TYPE → workload category (see table above)
2. Look up region → grid_intensity from emission factors
3. Apply credit-based formula: `co2_kg = credits × 18.48 × PUE / 1000 × grid_intensity`

For storage:
1. Compute average TB over the period
2. Apply storage formula (pro-rated to period length)

Sum totals by: workload category, account, day.

### Step 5: Deploy Streamlit Dashboard

1. **Create** database and schema:
   ```sql
   CREATE DATABASE IF NOT EXISTS GREEN_IMPACT_DB;
   CREATE SCHEMA IF NOT EXISTS GREEN_IMPACT_DB.APP;
   ```

2. **Create** internal stage:
   ```sql
   CREATE STAGE IF NOT EXISTS GREEN_IMPACT_DB.APP.STREAMLIT_STAGE
     DIRECTORY = (ENABLE = TRUE);
   ```

3. **Copy** the app files from skill assets:
   ```bash
   cp <SKILL_DIR>/assets/streamlit_app.py <USER_PROJECT_DIR>/streamlit_app.py
   cp <SKILL_DIR>/assets/environment.yml <USER_PROJECT_DIR>/environment.yml
   ```
   The assets contain the production-ready app (with `decimal.Decimal` handling and SiS-compatible connection).

4. **Upload** to stage:
   ```bash
   snow stage copy <USER_PROJECT_DIR>/streamlit_app.py @GREEN_IMPACT_DB.APP.STREAMLIT_STAGE --overwrite
   snow stage copy <USER_PROJECT_DIR>/environment.yml @GREEN_IMPACT_DB.APP.STREAMLIT_STAGE --overwrite
   ```

5. **Create** Streamlit object:
   ```sql
   CREATE OR REPLACE STREAMLIT GREEN_IMPACT_DB.APP.CARBON_IMPACT_DASHBOARD
     ROOT_LOCATION = '@GREEN_IMPACT_DB.APP.STREAMLIT_STAGE'
     MAIN_FILE = 'streamlit_app.py'
     QUERY_WAREHOUSE = '<WAREHOUSE>'
     TITLE = 'Snowflake Carbon Impact Dashboard';
   ```

6. **Verify**:
   ```sql
   SHOW STREAMLITS IN SCHEMA GREEN_IMPACT_DB.APP;
   ```

**⚠️ STOP**: Present the app URL and verify it loads.

### Step 6: Present Results

Display:
- Total CO₂ (kg), Energy (kWh)
- Equivalences: km driven (×4.5), smartphone charges (×100)
- Breakdown by workload category
- Breakdown by account (org mode)
- Region comparison ("what if" analysis)

Offer:
1. Region comparison with alternative regions
2. Detailed service-type breakdown
3. Export to CSV/spreadsheet

## Stopping Points

- ✋ After Step 1: Environment detection (allow override)
- ✋ After Step 2: Scope confirmation
- ✋ After Step 5: Dashboard deployment verification

## Output

- Deployed Streamlit dashboard at `GREEN_IMPACT_DB.APP.CARBON_IMPACT_DASHBOARD`
- CO₂ impact summary by workload and account
- Region comparison analysis

## Prerequisites

- Role with access to `SNOWFLAKE.ACCOUNT_USAGE` (ACCOUNTADMIN) or `SNOWFLAKE.ORGANIZATION_USAGE` (ORGADMIN)
- A warehouse for queries and the Streamlit app
- `snow` CLI available for file upload (or use PUT command)

## Disclaimer

Always append to output:
> These are rough estimates based on public benchmarks (Etsy Cloud Jewels, Samsi et al. 2023, IEA 2025). Actual Snowflake infrastructure efficiency is not publicly disclosed. This is not official Snowflake guidance.
