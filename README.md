# # Automated SPC, Yield & Supplier Quality Dashboard

End-to-end Statistical Process Control (SPC) and incoming supplier quality pipeline built with **SQL (SQLite)**, **Python**, and **Plotly** across 5,000 precision component inspection records.

## Key Engineering Results
- **Supplier Qualification ($C_{pk}$ & PPM):** Evaluated 5 suppliers against a $C_{pk} \ge 1.33$ benchmark, flagging `SUP-04 BavariaMech` as `Action Required` due to dimensional drift and elevated defect PPM.
- **Statistical Process Control:** Grouped 5,000 parts into 200 inspection lots ($n=25$) and flagged $\pm 3\sigma$ X-bar control-limit breaches automatically.
- **Pareto Root-Cause Analysis:** Isolated top dimensional and surface defect drivers to prioritize incoming inspection gates.

## Dashboard Preview
![Quality Dashboard](dashboard_preview.png)
