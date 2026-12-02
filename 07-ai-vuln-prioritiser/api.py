from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd
from model_engine import train_prioritisation_model, score_and_explain

app = FastAPI(title="SentinelLabs AI Vulnerability Prioritisation API")
model, explainer = train_prioritisation_model()


class VulnerabilityInput(BaseModel):
    cve_id: str
    asset: str
    cvss_base: float
    epss_score: float
    in_cisa_kev: int
    internet_facing: int
    asset_criticality: int
    network_vector: int = 1
    privs_none: int = 1


@app.post("/prioritise")
def prioritise_vulnerability(item: VulnerabilityInput):
    df = pd.DataFrame([item.model_dump()])
    result = score_and_explain(df, model, explainer).iloc[0]
    return {
        "cve_id": result["cve_id"],
        "asset": result["asset"],
        "ai_priority_score": float(result["ai_priority_score"]),
        "priority_tier": str(result["priority_tier"]),
        "shap_drivers": result["shap_drivers"],
    }
