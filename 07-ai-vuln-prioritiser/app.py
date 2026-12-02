import os
import streamlit as st
import matplotlib.pyplot as plt
import numpy as np
from groq import Groq
from etl_pipeline import get_enriched_vulnerabilities
from model_engine import train_prioritisation_model, score_and_explain, FEATURES

st.set_page_config(page_title="AI VMaaS Prioritisation Engine", layout="wide")

st.title("AI-Enabled Vulnerability Management (VMaaS) Engine")
st.caption("SentinelLabs · Predictive Risk Prioritisation (CVSS + Live CISA KEV + EPSS + XGBoost + SHAP) & AI Copilot")


@st.cache_resource
def load_engine():
    return train_prioritisation_model()


@st.cache_data(ttl=3600)
def load_data():
    return get_enriched_vulnerabilities()


def get_groq_client():
    api_key = st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY"))
    return Groq(api_key=api_key) if api_key else None


def generate_vmaas_briefing(row) -> str:
    client = get_groq_client()
    if not client:
        return (
            f"**1. Business Risk:** {row['asset']} ({row['vendor']}) is affected by {row['cve_id']} "
            f"(AI Priority: {row['ai_priority_score']}/100). Key risk factors: {row['shap_drivers']}.\n\n"
            f"**2. Recommended Action:** {'Apply emergency vendor patch within 24–48 hours and restrict external management access.' if row['priority_tier'] == 'Immediate Action' else 'Schedule patching within standard 14-day maintenance window.'}\n\n"
            f"**3. Assurance Note:** Document remediation evidence to satisfy ISO 27001 A.8.8 and NIST CSF PR.IP-12."
        )

    prompt = (
        f"You are a senior managed security service (MSP) vulnerability analyst briefing a client.\n"
        f"Asset: {row['asset']} ({row['vendor']})\n"
        f"Vulnerability: {row['cve_id']} | CVSS Base: {row['cvss_base']} | EPSS: {row['epss_score']:.2%} | "
        f"Actively Exploited (CISA KEV): {'Yes' if row['in_cisa_kev'] else 'No'}\n"
        f"AI Priority Score: {row['ai_priority_score']}/100 ({row['priority_tier']})\n"
        f"Top SHAP Risk Drivers: {row['shap_drivers']}\n\n"
        f"Write a concise, 3-bullet VMaaS client advisory covering: "
        f"(1) Business risk in plain English, (2) Recommended SLA & immediate mitigation/patch steps, "
        f"and (3) Assurance/compliance note (ISO 27001 / NIST CSF)."
    )
        chat = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=2048,
        reasoning_effort="low",
    )
    return chat.choices[0].message.content


model, explainer = load_engine()
raw_df = load_data()
results_df = score_and_explain(raw_df, model, explainer)

cvss_critical = (results_df["cvss_base"] >= 9.0).sum()
ai_immediate = (results_df["priority_tier"] == "Immediate Action").sum()
reduction = round((1 - ai_immediate / max(cvss_critical, 1)) * 100)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Assets Scanned", len(results_df))
c2.metric("Raw CVSS >= 9.0 Alerts", int(cvss_critical))
c3.metric("AI Immediate Action", int(ai_immediate))
c4.metric("Alert Fatigue Reduction", f"{max(reduction, 0)}%")

st.subheader("Prioritised VMaaS Remediation Queue")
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

st.subheader("Explainable AI & Automated Client Remediation Briefing")
selected_label = st.selectbox(
    "Select Vulnerability to Inspect & Generate Client Advisory:",
    results_df["asset"] + " (" + results_df["cve_id"] + ")",
)
idx = results_df.index[(results_df["asset"] + " (" + results_df["cve_id"] + ")") == selected_label][0]
selected_row = results_df.loc[idx]

col_left, col_right = st.columns([1.1, 1])

with col_left:
    row_features = results_df.loc[[idx], FEATURES]
    shap_values = explainer.shap_values(row_features)[0]

    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    colors = ["#d9534f" if v > 0 else "#5bc0de" for v in shap_values]
    y_pos = np.arange(len(FEATURES))
    ax.barh(y_pos, shap_values, color=colors)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(FEATURES)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("SHAP Impact on Risk Score")
    ax.set_title(f"Why AI Ranked This #{idx + 1}")
    plt.tight_layout()
    st.pyplot(fig)

with col_right:
    st.markdown("**Automated VMaaS Client Briefing (Groq AI)**")
    if st.button("Generate Remediation Advisory", type="primary"):
        with st.spinner("Generating client advisory..."):
            st.info(generate_vmaas_briefing(selected_row))
    else:
        st.caption("Click above to generate an AI-assisted patch plan and ISO 27001 / NIST CSF assurance note.")

st.divider()
st.subheader("VMaaS Remediation Copilot")
st.caption("Ask about next actions, patch sequencing, compensating controls, or client escalation emails based on the live scan queue.")

if "vmaas_messages" not in st.session_state:
    st.session_state.vmaas_messages = []

for msg in st.session_state.vmaas_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if user_prompt := st.chat_input("e.g., What should our engineers patch first today and why?"):
    st.session_state.vmaas_messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    client = get_groq_client()
    if not client:
        reply = "Groq API key not configured. Add `GROQ_API_KEY` in Streamlit Secrets to enable the interactive copilot."
    else:
        queue_context = results_df[display_cols].to_csv(index=False)
        system_msg = (
            "You are an AI Vulnerability Management (VMaaS) Copilot assisting MSP security engineers and clients. "
            "Use the live prioritised vulnerability queue below (ranked by XGBoost + SHAP using CVSS, CISA KEV, EPSS, "
            "and asset exposure/criticality) to give concrete, actionable remediation steps, compensating controls, "
            "and compliance guidance (ISO 27001, NIST CSF). Keep responses concise and practical.\n\n"
            f"LIVE VULNERABILITY QUEUE:\n{queue_context}"
        )
        history = [{"role": "system", "content": system_msg}] + st.session_state.vmaas_messages[-6:]
        with st.chat_message("assistant"):
            with st.spinner("Analysing queue..."):
                                resp = client.chat.completions.create(
                    model="openai/gpt-oss-120b",
                    messages=history,
                    temperature=0.3,
                    max_tokens=2048,
                    reasoning_effort="low",
                )
                reply = resp.choices[0].message.content
                st.markdown(reply)

    st.session_state.vmaas_messages.append({"role": "assistant", "content": reply})
