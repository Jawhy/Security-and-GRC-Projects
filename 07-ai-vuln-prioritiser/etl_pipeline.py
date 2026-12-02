import requests
import pandas as pd
import numpy as np

CISA_KEV_URL = "https://cisa.gov"
EPSS_API_URL = "https://first.org"


def fetch_cisa_kev() -> set:
    try:
        resp = requests.get(CISA_KEV_URL, timeout=15)
        resp.raise_for_status()
        vulns = resp.json().get("vulnerabilities", [])
        return {v["cveID"] for v in vulns}
    except Exception:
        return {"CVE-2024-21887", "CVE-2023-4966", "CVE-2023-27532", "CVE-2021-44228"}


def fetch_epss_scores(cve_list: list) -> dict:
    try:
        params = {"cve": ",".join(cve_list)}
        resp = requests.get(EPSS_API_URL, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("data", [])
        return {item["cve"]: float(item["epss"]) for item in data}
    except Exception:
        return {}


def get_enriched_vulnerabilities() -> pd.DataFrame:
    sample_findings = [
        {"cve_id": "CVE-2024-21887", "asset": "FortiGate-Perimeter-FW01", "vendor": "Fortinet", "cvss_base": 9.1, "internet_facing": 1, "asset_criticality": 5, "network_vector": 1, "privs_none": 0},
        {"cve_id": "CVE-2023-27532", "asset": "Veeam-Backup-Core01", "vendor": "Veeam", "cvss_base": 7.5, "internet_facing": 0, "asset_criticality": 5, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2023-34048", "asset": "VMware-vCenter-Prod", "vendor": "VMware", "cvss_base": 9.8, "internet_facing": 0, "asset_criticality": 5, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2023-2868", "asset": "Barracuda-ESG-Gateway", "vendor": "Barracuda", "cvss_base": 9.8, "internet_facing": 1, "asset_criticality": 4, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2024-3094", "asset": "Internal-Linux-Build02", "vendor": "Linux", "cvss_base": 10.0, "internet_facing": 0, "asset_criticality": 2, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2023-23397", "asset": "Corp-Mail-Relay01", "vendor": "Microsoft", "cvss_base": 9.8, "internet_facing": 1, "asset_criticality": 4, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2022-22965", "asset": "Legacy-Intranet-App", "vendor": "VMware", "cvss_base": 9.8, "internet_facing": 0, "asset_criticality": 2, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2023-4966", "asset": "Remote-Access-GW02", "vendor": "Citrix", "cvss_base": 9.4, "internet_facing": 1, "asset_criticality": 5, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2021-40438", "asset": "Test-Web-Staging01", "vendor": "Apache", "cvss_base": 9.0, "internet_facing": 0, "asset_criticality": 1, "network_vector": 1, "privs_none": 1},
        {"cve_id": "CVE-2023-20198", "asset": "Core-Switch-Mgmt", "vendor": "Cisco", "cvss_base": 10.0, "internet_facing": 0, "asset_criticality": 4, "network_vector": 1, "privs_none": 1},
    ]

    df = pd.DataFrame(sample_findings)
    kev_set = fetch_cisa_kev()
    epss_map = fetch_epss_scores(df["cve_id"].tolist())

    df["in_cisa_kev"] = df["cve_id"].apply(lambda c: 1 if c in kev_set else 0)
    df["epss_score"] = df["cve_id"].map(epss_map).fillna(0.15)
    return df
