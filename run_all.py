import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import plotly.graph_objects as go
from plotly.subplots import make_subplots

np.random.seed(42)

# 1. Simulate 5,000 incoming inspection records across 5 suppliers
n_rows = 5000
suppliers = ["SUP-01 PrecisionTech", "SUP-02 NordOptik", "SUP-03 RheinMetal", "SUP-04 BavariaMech", "SUP-05 SaxonyFab"]
defect_modes = ["None", "Dimensional Drift", "Surface Micro-Crack", "Torque Out-of-Spec", "Coating Peel"]

df = pd.DataFrame({
    "lot_id": [f"LOT-{1000 + i // 25}" for i in range(n_rows)],
    "part_id": range(1, n_rows + 1),
    "supplier": np.random.choice(suppliers, size=n_rows, p=[0.25, 0.20, 0.20, 0.20, 0.15]),
    "nominal_mm": 25.00,
    "measured_mm": np.random.normal(loc=25.00, scale=0.012, size=n_rows),
    "torque_nm": np.random.normal(loc=40.0, scale=2.8, size=n_rows),
})

# Inject dimensional drift on SUP-04 BavariaMech
mask_sup4 = df["supplier"] == "SUP-04 BavariaMech"
df.loc[mask_sup4, "measured_mm"] += np.random.normal(0.018, 0.008, size=mask_sup4.sum())

df["out_of_spec"] = np.where(
    (df["measured_mm"] < 24.96) | (df["measured_mm"] > 25.04) |
    (df["torque_nm"] < 31.5) | (df["torque_nm"] > 48.5), 1, 0
)
df["defect_mode"] = np.where(
    df["out_of_spec"] == 0, "None",
    np.random.choice(defect_modes[1:], size=n_rows, p=[0.45, 0.25, 0.20, 0.10])
)

# 2. Load into relational SQLite database and run SQL queries
conn = sqlite3.connect("quality_warehouse.db")
df.to_sql("incoming_inspections", conn, if_exists="replace", index=False)

supplier_df = pd.read_sql_query("""
SELECT supplier, COUNT(*) AS total_inspected, SUM(out_of_spec) AS defective_units,
       ROUND((1.0 - CAST(SUM(out_of_spec) AS FLOAT) / COUNT(*)) * 100, 2) AS first_pass_yield_pct,
       ROUND(CAST(SUM(out_of_spec) AS FLOAT) / COUNT(*) * 1000000, 0) AS defect_ppm
FROM incoming_inspections GROUP BY supplier ORDER BY defect_ppm DESC;
""", conn)

batch_df = pd.read_sql_query("""
SELECT lot_id, COUNT(*) AS sample_size, ROUND(AVG(measured_mm), 5) AS batch_mean_mm,
       SUM(out_of_spec) AS lot_defects
FROM incoming_inspections GROUP BY lot_id ORDER BY lot_id;
""", conn)

pareto_df = pd.read_sql_query("""
SELECT defect_mode, COUNT(*) AS defect_count
FROM incoming_inspections WHERE out_of_spec = 1 GROUP BY defect_mode ORDER BY defect_count DESC;
""", conn)
conn.close()

# 3. Calculate Cp & Cpk per supplier (Target >= 1.33)
USL, LSL = 25.040, 24.960
cap_rows = []
for sup, grp in df.groupby("supplier"):
    mu, sigma = grp["measured_mm"].mean(), grp["measured_mm"].std(ddof=1)
    cp = (USL - LSL) / (6 * sigma)
    cpk = min((USL - mu) / (3 * sigma), (mu - LSL) / (3 * sigma))
    cap_rows.append({"supplier": sup, "cp": round(cp, 2), "cpk": round(cpk, 2), "status": "Qualified" if cpk >= 1.33 else "Action Required"})

final_supplier = supplier_df.merge(pd.DataFrame(cap_rows), on="supplier")
final_supplier.to_csv("pbi_supplier_scorecard.csv", index=False)

# 4. X-Bar Control Limits across 200 lots
grand_mean = batch_df["batch_mean_mm"].mean()
batch_sigma = batch_df["batch_mean_mm"].std(ddof=1)
ucl, lcl = grand_mean + 3 * batch_sigma, grand_mean - 3 * batch_sigma

batch_df["grand_mean"] = round(grand_mean, 5)
batch_df["ucl"] = round(ucl, 5)
batch_df["lcl"] = round(lcl, 5)
batch_df["spc_status"] = np.where((batch_df["batch_mean_mm"] > ucl) | (batch_df["batch_mean_mm"] < lcl), "Out of Control", "In Control")
batch_df.to_csv("pbi_spc_lots.csv", index=False)

pareto_df["cumulative_pct"] = (pareto_df["defect_count"].cumsum() / pareto_df["defect_count"].sum() * 100).round(1)
pareto_df.to_csv("pbi_pareto.csv", index=False)

# 5. Save static SPC Control Chart PNG
plt.figure(figsize=(11, 4.5))
plt.plot(range(len(batch_df)), batch_df["batch_mean_mm"], marker="o", markersize=2.5, linewidth=1, label="Lot Mean (mm)")
plt.axhline(grand_mean, color="green", label=f"Grand Mean ({grand_mean:.4f} mm)")
plt.axhline(ucl, color="red", linestyle="--", label=f"UCL ({ucl:.4f} mm)")
plt.axhline(lcl, color="red", linestyle="--", label=f"LCL ({lcl:.4f} mm)")
outliers = batch_df[batch_df["spc_status"] == "Out of Control"]
plt.scatter(outliers.index, outliers["batch_mean_mm"], color="red", zorder=5, label="Out-of-Control Lot")
plt.title("Incoming Dimensional SPC Control Chart (n = 25 per lot)")
plt.xlabel("Inspection Lot Sequence")
plt.ylabel("Measured Diameter (mm)")
plt.legend()
plt.tight_layout()
plt.savefig("spc_control_chart.png", dpi=300)

# 6. Build Plotly Dashboard HTML & PNG
fig = make_subplots(
    rows=2, cols=2,
    subplot_titles=("X-Bar SPC Control Chart (mm)", "Supplier Defect Rate (PPM)", "Defect Mode Pareto Analysis", "Supplier Qualification Scorecard (Cpk >= 1.33)"),
    specs=[[{"type": "xy"}, {"type": "xy"}], [{"type": "xy", "secondary_y": True}, {"type": "table"}]]
)
fig.add_trace(go.Scatter(x=batch_df["lot_id"], y=batch_df["batch_mean_mm"], mode="lines+markers", name="Lot Mean", marker=dict(size=4)), row=1, col=1)
fig.add_trace(go.Scatter(x=batch_df["lot_id"], y=batch_df["ucl"], mode="lines", name="UCL", line=dict(color="red", dash="dash")), row=1, col=1)
fig.add_trace(go.Scatter(x=batch_df["lot_id"], y=batch_df["lcl"], mode="lines", name="LCL", line=dict(color="red", dash="dash")), row=1, col=1)
fig.add_trace(go.Scatter(x=batch_df["lot_id"], y=batch_df["grand_mean"], mode="lines", name="Mean", line=dict(color="green")), row=1, col=1)

colors = ["#D9534F" if s == "Action Required" else "#2B5B84" for s in final_supplier["status"]]
fig.add_trace(go.Bar(x=final_supplier["supplier"], y=final_supplier["defect_ppm"], marker_color=colors, name="PPM"), row=1, col=2)

fig.add_trace(go.Bar(x=pareto_df["defect_mode"], y=pareto_df["defect_count"], name="Count", marker_color="#4A777A"), row=2, col=1, secondary_y=False)
fig.add_trace(go.Scatter(x=pareto_df["defect_mode"], y=pareto_df["cumulative_pct"], mode="lines+markers", name="Cum %", line=dict(color="#D97724")), row=2, col=1, secondary_y=True)

fig.add_trace(go.Table(
    header=dict(values=["Supplier", "PPM", "Yield %", "Cpk", "Status"], fill_color="#2B5B84", font=dict(color="white")),
    cells=dict(values=[final_supplier["supplier"], final_supplier["defect_ppm"], final_supplier["first_pass_yield_pct"], final_supplier["cpk"], final_supplier["status"]])
), row=2, col=2)

fig.update_layout(height=780, title_text="Incoming Quality Assurance & SPC Dashboard (Python / SQL / Plotly)", showlegend=False)
fig.write_html("quality_dashboard.html")
print("SUCCESS! All CSVs, spc_control_chart.png, and quality_dashboard.html generated.")
try:
    fig.write_image("dashboard_preview.png", width=1400, height=800, scale=2)
    print("SUCCESS! dashboard_preview.png saved.")
except Exception as e:
    print("HTML saved. If PNG skipped, open quality_dashboard.html and screenshot:", e)
