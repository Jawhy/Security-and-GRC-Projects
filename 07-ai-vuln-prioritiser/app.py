import streamlit as st
import matplotlib.pyplot as plt
import numpy as np
from etl_pipeline import get_enriched_vulnerabilities
from model_engine import train_prioritisation_model, score_and_explain, FEATURES

st.set_page_config(page_title="AI Vulnerability Prioritisation Engine", layout="wide")

st.title("AI Vulnerability Prioritisation Engine")
st.caption("SentinelLabs · Context-Aware Triage using CVSS, Live CISA KEV, FIRST EPSS, XGBoost & SHAP")


@st.cache_resource
def load_engine():
    return train_prioritisation_model()


@st.cache_data(ttl=3600)
def load_data():
    return get_enriched_vulnerabilities()


model, explainer = load_engine()
raw_df = load_data()
results_df = score_and_explain(raw_df, model, explainer)

cvss_critical = (results_df["cvss_base"] >= 9.0).sum()
ai_immediate = (results_df["priority_tier"] == "Immediate Action").sum()
reduction = round((1 - ai_immediate / max(cvss_critical, 1)) * 100)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Findings Ingested", len(results_df))
c2.metric("Raw CVSS >= 9.0 Alerts", int(cvss_critical))
c3.metric("AI Immediate Action", int(ai_immediate))
c4.metric("Alert Fatigue Reduction", f"{max(reduction, 0)}%")

st.subheader("Prioritised Remediation Queue")
display_cols = [
    "cve_id",
    "asset",
    "vendor",
    "cvss_base",
    "epss_score",
    "in_cisa_kev",
    "ai_priority_score",
    "priority_tier",
    "shap_drivers",
]
st.dataframe(results_df[display_cols], use_container_width=True)

st.subheader("SHAP Explainability Breakdown")
selected_asset = st.selectbox("Select Finding to Inspect:", results_df["asset"] + " (" + results_df["cve_id"] + ")")
idx = results_df.index[(results_df["asset"] + " (" + results_df["cve_id"] + ")") == selected_asset][0]

row_features = results_df.loc[[idx], FEATURES]
shap_values = explainer.shap_values(row_features)[0]

fig, ax = plt.subplots(figsize=(7, 3.2))
colors = ["#d9534f" if v > 0 else "#5bc0de" for v in shap_values]
y_pos = np.arange(len(FEATURES))
ax.barh(y_pos, shap_values, color=colors)
ax.set_yticks(y_pos)
ax.set_yticklabels(FEATURES)
ax.axvline(0, color="black", linewidth=0.8)
ax.set_xlabel("SHAP Impact on Risk Score (Log-Odds)")
ax.set_title(f"Feature Contributions — {selected_asset}")
plt.tight_layout()
st.pyplot(fig)
