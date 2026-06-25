# Streamlit App Template

The production-ready app source is bundled at `<SKILL_DIR>/assets/streamlit_app.py`. Copy it directly rather than writing from scratch.

When deploying for a user, adapt the following to their context:
- Region emission factors (add any missing regions)
- Default region comparison picks (based on user's current region)
- Workload category map (if they have custom service types)

## Important: SiS Compatibility Notes

1. **Connection**: Use `conn = st.connection("snowflake")` with NO extra kwargs. SiS passes `connection_name` internally — passing it again causes a duplicate keyword error.
2. **environment.yml**: Do NOT use version specifiers (e.g. `>=1.26.0`). SiS Anaconda rejects special characters in dependency names.
3. **Decimal handling**: Snowflake returns numeric columns as `decimal.Decimal`. Always cast with `float()` before arithmetic with Python floats.

## environment.yml

```yaml
dependencies:
  - streamlit
  - snowflake-snowpark-python
  - pandas
```

## Key App Sections

The app auto-detects org vs account mode and provides:
1. KPI cards (CO2, energy, equivalences)
2. Bar charts by workload category and account
3. Time series of daily emissions
4. Account x Workload cross-tabulation
5. Region "what if" comparison
6. Full service type detail table
7. Methodology explanation
8. Disclaimer

## Deployment Steps

```sql
CREATE DATABASE IF NOT EXISTS GREEN_IMPACT_DB;
CREATE SCHEMA IF NOT EXISTS GREEN_IMPACT_DB.APP;
CREATE STAGE IF NOT EXISTS GREEN_IMPACT_DB.APP.STREAMLIT_STAGE DIRECTORY = (ENABLE = TRUE);
```

```bash
snow stage copy streamlit_app.py @GREEN_IMPACT_DB.APP.STREAMLIT_STAGE --connection <CONN>
snow stage copy environment.yml @GREEN_IMPACT_DB.APP.STREAMLIT_STAGE --connection <CONN>
```

```sql
CREATE OR REPLACE STREAMLIT GREEN_IMPACT_DB.APP.CARBON_IMPACT_DASHBOARD
  ROOT_LOCATION = '@GREEN_IMPACT_DB.APP.STREAMLIT_STAGE'
  MAIN_FILE = 'streamlit_app.py'
  QUERY_WAREHOUSE = '<WAREHOUSE>'
  TITLE = 'Snowflake Carbon Impact Dashboard';
```

## Running Locally

```bash
SNOWFLAKE_DEFAULT_CONNECTION_NAME=<connection> streamlit run streamlit_app.py
```
