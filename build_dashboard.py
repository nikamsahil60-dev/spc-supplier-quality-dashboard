import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

sup = pd.read_csv("pbi_supplier_scorecard.csv")
lots = pd.read_csv("pbi_spc_lots.csv")
pareto = pd.read_csv("pbi_pareto.csv")

fig = make_subplots(
    rows=2, cols=2,
    subplot_titles=(
        "X-Bar SPC Control Chart (Incoming Diameter mm)",
        "Supplier Defect Rate (PPM) by Vendor",
        "Defect Mode Pareto Analysis",
        "Supplier Qualification Scorecard (Cpk >= 1.33)"
    ),
    specs=[[{"type": "xy"}, {"type": "xy"}],
           [{"type": "xy", "secondary_y": True}, {"type": "table"}]]
)

# 1. SPC Control Chart
fig.add_trace(go.Scatter(x=lots["lot_id"], y=lots["batch_mean_mm"], mode="lines+markers", name="Lot Mean", marker=dict(size=4)), row=1, col=1)
fig.add_trace(go.Scatter(x=lots["lot_id"], y=lots["ucl"], mode="lines", name="UCL (+3σ)", line=dict(color="red", dash="dash")), row=1, col=1)
fig.add_trace(go.Scatter(x=lots["lot_id"], y=lots["lcl"], mode="lines", name="LCL (-3σ)", line=dict(color="red", dash="dash")), row=1, col=1)
fig.add_trace(go.Scatter(x=lots["lot_id"], y=lots["grand_mean"], mode="lines", name="Grand Mean", line=dict(color="green")), row=1, col=1)

# 2. Supplier PPM Bar Chart
colors = ["#D9534F" if s == "Action Required" else "#2B5B84" for s in sup["status"]]
fig.add_trace(go.Bar(x=sup["supplier"], y=sup["defect_ppm"], marker_color=colors, name="Defect PPM"), row=1, col=2)

# 3. Pareto Chart
fig.add_trace(go.Bar(x=pareto["defect_mode"], y=pareto["defect_count"], name="Defect Count", marker_color="#4A777A"), row=2, col=1, secondary_y=False)
fig.add_trace(go.Scatter(x=pareto["defect_mode"], y=pareto["cumulative_pct"], mode="lines+markers", name="Cumulative %", line=dict(color="#D97724")), row=2, col=1, secondary_y=True)

# 4. Scorecard Table
fig.add_trace(go.Table(
    header=dict(values=["Supplier", "PPM", "Yield %", "Cpk", "Status"], fill_color="#2B5B84", font=dict(color="white")),
    cells=dict(values=[sup["supplier"], sup["defect_ppm"], sup["first_pass_yield_pct"], sup["cpk"], sup["status"]])
), row=2, col=2)

fig.update_layout(height=780, title_text="Incoming Quality Assurance & SPC Dashboard (Python / SQL / Plotly)", showlegend=False)
fig.write_html("quality_dashboard.html")
print("Dashboard created! Opening now...")
