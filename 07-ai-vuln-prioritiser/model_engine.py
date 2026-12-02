import numpy as np
import pandas as pd
import xgboost as xgb
import shap

FEATURES = [
    "cvss_base",
    "epss_score",
    "in_cisa_kev",
    "internet_facing",
    "asset_criticality",
    "network_vector",
    "privs_none",
]


def train_prioritisation_model():
    rng = np.random.default_rng(42)
    n = 600

    X = pd.DataFrame({
        "cvss_base": rng.uniform(4.0, 10.0, n),
        "epss_score": rng.beta(1.2, 4.0, n),
        "in_cisa_kev": rng.binomial(1, 0.25, n),
        "internet_facing": rng.binomial(1, 0.35, n),
        "asset_criticality": rng.integers(1, 6, n),
        "network_vector": rng.binomial(1, 0.8, n),
        "privs_none": rng.binomial(1, 0.6, n),
    })

    risk_signal = (
        0.15 * (X["cvss_base"] / 10.0)
        + 0.30 * X["epss_score"]
        + 0.25 * X["in_cisa_kev"]
        + 0.15 * X["internet_facing"]
        + 0.15 * (X["asset_criticality"] / 5.0)
    )
    y = (risk_signal + rng.normal(0, 0.05, n) > 0.52).astype(int)

    model = xgb.XGBClassifier(
        n_estimators=80,
        max_depth=3,
        learning_rate=0.08,
        random_state=42,
        eval_metric="logloss",
    )
    model.fit(X, y)
    explainer = shap.TreeExplainer(model)
    return model, explainer


def score_and_explain(df: pd.DataFrame, model, explainer) -> pd.DataFrame:
    X_eval = df[FEATURES]
    probs = model.predict_proba(X_eval)[:, 1]
    shap_vals = explainer.shap_values(X_eval)

    scored = df.copy()
    scored["ai_priority_score"] = np.round(probs * 100, 1)
    scored["priority_tier"] = pd.cut(
        scored["ai_priority_score"],
        bins=[-1, 40, 75, 101],
        labels=["Defer / Routine", "High Priority", "Immediate Action"],
    )

    reasons = []
    for row_shap in shap_vals:
        top_idx = np.argsort(np.abs(row_shap))[::-1][:3]
        parts = [f"{FEATURES[i]} ({row_shap[i]:+.2f})" for i in top_idx]
        reasons.append(", ".join(parts))

    scored["shap_drivers"] = reasons
    return scored.sort_values("ai_priority_score", ascending=False).reset_index(drop=True)
