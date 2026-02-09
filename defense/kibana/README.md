Kibana Dashboard (baseline)

This directory contains a placeholder NDJSON file `dashboards.ndjson` which can be imported into Kibana (Management > Saved Objects > Import) to create a simple dashboard.

The baseline dashboard is minimal; once the system is running and indexing defense events to the `defense_recommendations` index, you can add visualizations for:
- Count of recommendations by priority
- Recent events timeline
- Approvals & remediations log

I can craft richer dashboards (panels, visualizations) once you confirm which KPIs you want surfaced.
