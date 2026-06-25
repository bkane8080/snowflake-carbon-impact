# Emission Factors by Cloud Region

## Grid Carbon Intensity (kgCO2/kWh)

| Snowflake Region | Cloud Region | Intensity | Notes |
|------------------|--------------|-----------|-------|
| AWS_US_WEST_2 | Oregon | 0.05 | Clean (hydro) |
| AWS_US_EAST_1 | Virginia | 0.28 | Mixed |
| AWS_US_EAST_2 | Ohio | 0.35 | Mixed (coal+gas) |
| AWS_EU_CENTRAL_1 | Frankfurt | 0.34 | Mixed (coal+renewables) |
| AWS_EU_WEST_1 | Ireland | 0.25 | Moderate (wind) |
| AWS_EU_WEST_2 | London | 0.20 | Moderate (gas+wind) |
| AWS_EU_WEST_3 | Paris | 0.06 | Very clean (nuclear) |
| AWS_EU_NORTH_1 | Stockholm | 0.02 | Very clean (hydro+nuclear) |
| AWS_CA_CENTRAL_1 | Montreal | 0.03 | Very clean (hydro) |
| AWS_AP_SOUTHEAST_1 | Singapore | 0.40 | High (gas) |
| AWS_AP_SOUTHEAST_2 | Sydney | 0.55 | High (coal) |
| AWS_AP_NORTHEAST_1 | Tokyo | 0.45 | Moderate (LNG+nuclear) |
| AWS_AP_SOUTH_1 | Mumbai | 0.70 | High (coal) |
| AZURE_WESTEUROPE | Netherlands | 0.30 | Mixed |
| AZURE_EASTUS2 | Virginia | 0.28 | Mixed |
| AZURE_WESTUS2 | Washington | 0.05 | Clean (hydro) |
| AZURE_NORTHEUROPE | Ireland | 0.25 | Moderate (wind) |
| GCP_US_CENTRAL1 | Iowa | 0.24 | Mixed |
| GCP_EUROPE_WEST1 | Belgium | 0.15 | Moderate (nuclear+wind) |
| GCP_EUROPE_WEST3 | Frankfurt | 0.34 | Mixed (coal+renewables) |
| GCP_EUROPE_WEST4 | Netherlands | 0.30 | Mixed |
| GCP_EUROPE_NORTH1 | Finland | 0.08 | Clean (nuclear+hydro) |

Default for unknown regions: 0.30 kgCO2/kWh (global average)

## Water Usage Effectiveness (L/kWh)

| Region Group | WUE Direct | WUE Indirect | Notes |
|--------------|------------|--------------|-------|
| US West (OR, WA) | 0.5 | 1.0 | Hydro, dry climate |
| US East (VA, OH) | 1.5 | 3.0 | Mixed, humid |
| EU Central (DE, NL) | 1.2 | 2.0 | Mixed cooling |
| EU West (IE, UK, FR) | 0.8 | 1.5 | Wind/nuclear, cool climate |
| EU North (SE, FI) | 0.3 | 0.5 | Cold climate, free cooling |
| Canada | 0.3 | 0.5 | Cold, hydro |
| APAC (SG, AU, JP, IN) | 1.5 | 3.0 | Hot, evaporative cooling |

Default: 1.2 L/kWh direct, 2.0 L/kWh indirect

## PUE

Default: 1.2 (typical for hyperscale data centers)
Range: 1.1 (best-in-class) to 1.5 (older facilities)

## Equivalences

| 1 unit | Approximately |
|--------|---------------|
| 1 kg CO2 | 4.5 km driving (avg EU car at 220g/km) |
| 1 kWh | 100 smartphone charges (~10 Wh each) |
| 1 L water | 0.4 glasses (250 mL glass) |

## Sources

- IEA Emissions Factors 2025
- Electricity Maps (2025)
- Etsy Cloud Jewels (vCPU watt-hour benchmark)
- Li et al. 2023 (water usage)
- Samsi et al. 2023 (LLM energy)
- LBNL US Data Center Energy Report 2024
- AWS/Azure/GCP sustainability reports
