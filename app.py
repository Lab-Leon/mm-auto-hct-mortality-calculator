from __future__ import annotations

import json
import math
from pathlib import Path

import streamlit as st


MODEL_PATH = Path(__file__).with_name("model.json")

FIELD_LABELS = {
    "sex": "Sex",
    "race": "Race",
    "kps": "Karnofsky performance status",
    "hct_ci": "HCT-CI",
    "iss_stage": "International Staging System stage",
    "cytogenetic_risk": "Cytogenetic finding or risk group",
    "disease_status": "Disease response or diagnosis-to-transplant interval",
    "myeloma_status": "Myeloma status before auto-HCT",
    "melphalan_or_conditioning": "Conditioning regimen",
}

FIELD_HELP = {
    "hct_ci": (
        "Select the recorded HCT-CI value. In one source cohort, values 1 and 2 represented "
        "grouped scores of 0-2 and >=3, respectively."
    ),
    "cytogenetic_risk": (
        "Definitions differed across source cohorts. Select the description that matches the "
        "available registry or clinical record."
    ),
    "disease_status": (
        "The source variable represented either disease response or time from diagnosis to "
        "transplant. Select the applicable description."
    ),
}

# Each entry is (clinician-facing label, locked model value). Some source cohorts
# used different definitions for the same stored value; those meanings are shown
# separately here so that the interface does not expose unexplained numeric codes.
INPUT_OPTIONS = {
    "sex": [
        ("Male", "1"),
        ("Female", "2"),
        ("Unknown or not recorded", "Missing/Unknown"),
    ],
    "race": [
        ("White", "1.0"),
        ("Black or African American", "2.0"),
        ("Other race", "88.0"),
        ("Unknown or not recorded", "Missing/Unknown"),
    ],
    "kps": [
        ("90-100", "1.0"),
        ("Below 90", "2.0"),
        ("Unknown or not recorded", "Missing/Unknown"),
    ],
    "hct_ci": [
        ("0", "0.0"),
        ("1 (or grouped score 0-2 in the source record)", "1.0"),
        ("2 (or grouped score >=3 in the source record)", "2.0"),
        ("3", "3.0"),
        ("4", "4.0"),
        ("5", "5.0"),
        (">=6", "6.0"),
        ("Unknown or not recorded", "Missing/Unknown"),
    ],
    "iss_stage": [
        ("Stage III", "1.0"),
        ("Stage I-II", "2.0"),
        ("Unknown or not recorded", "Missing/Unknown"),
    ],
    "cytogenetic_risk": [
        ("No cytogenetic abnormality", "0.0"),
        ("Standard risk", "3.0"),
        ("High risk", "1.0"),
        ("Isolated t(11;14)", "1.0"),
        ("t(11;14) with another standard-risk abnormality", "2.0"),
        ("t(11;14) with another high-risk abnormality", "3.0"),
        ("Standard risk in the t(11;14)-focused source definition", "4.0"),
        ("High-risk abnormality other than isolated t(11;14)", "5.0"),
        ("Testing not done or result unknown", "7.0"),
        ("Not recorded", "Missing/Unknown"),
    ],
    "disease_status": [
        ("Response: sCR or CR", "1.0"),
        ("Response: VGPR", "2.0"),
        ("Response: PR", "3.0"),
        ("Response: SD, PD or relapse", "4.0"),
        ("Timing: less than 6 months from diagnosis to transplant", "1.0"),
        ("Timing: 6-12 months from diagnosis to transplant", "2.0"),
        ("Timing: 12-24 months from diagnosis to transplant", "3.0"),
        ("Timing: 24 months or longer from diagnosis to transplant", "4.0"),
        ("Unknown or not recorded", "Missing/Unknown"),
    ],
    "myeloma_status": [
        ("sCR or CR", "1.0"),
        ("VGPR", "2.0"),
        ("PR", "3.0"),
        ("Stable disease", "4.0"),
        ("Progressive disease or relapse", "5.0"),
        ("Unknown or not recorded", "Missing/Unknown"),
    ],
    "melphalan_or_conditioning": [
        ("Melphalan 140 mg/m2", "1.0"),
        ("Melphalan 200 mg/m2", "2.0"),
        ("Other, unknown or not recorded", "Missing/Unknown"),
    ],
}


def expit(value: float) -> float:
    value = max(min(float(value), 40.0), -40.0)
    return 1.0 / (1.0 + math.exp(-value))


def logit(probability: float) -> float:
    probability = min(max(float(probability), 1e-6), 1.0 - 1e-6)
    return math.log(probability / (1.0 - probability))


def predict_raw(values: dict[str, object], artifact: dict) -> float:
    coefficients = artifact["coefficients"]
    linear_predictor = coefficients.get("__intercept__", 0.0)
    for field, spec in artifact["numeric"].items():
        value = float(values.get(field, spec["median"]))
        linear_predictor += coefficients.get(field, 0.0) * (
            (value - spec["mean"]) / spec["sd"]
        )
    for field, spec in artifact["categorical"].items():
        value = str(values.get(field, spec["default"]))
        linear_predictor += coefficients.get(f"{field}={value}", 0.0)
    return expit(linear_predictor)


def apply_platt(raw_score: float, alpha: float, gamma: float) -> float:
    return expit(alpha + gamma * logit(raw_score))


def option_index(field: str, default_value: str) -> int:
    for index, (_, model_value) in enumerate(INPUT_OPTIONS[field]):
        if model_value == default_value:
            return index
    return 0


def clinical_select(field: str, artifact: dict) -> str:
    options = INPUT_OPTIONS[field]
    selected = st.selectbox(
        FIELD_LABELS[field],
        options,
        index=option_index(field, artifact["categorical"][field]["default"]),
        format_func=lambda option: option[0],
        help=FIELD_HELP.get(field),
        key=field,
    )
    return selected[1]


def main() -> None:
    artifact = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
    platt = artifact["default_local_platt"]

    st.set_page_config(
        page_title="MM auto-HCT mortality estimate",
        page_icon=":material/clinical_notes:",
        layout="centered",
    )
    st.markdown(
        """
        <style>
        :root {
            --ink: #1f2927;
            --muted: #66736f;
            --line: #d9e0dc;
            --surface: #f5f7f5;
            --accent: #176b62;
            --warm: #a34b32;
        }
        .stApp, [data-testid="stAppViewContainer"] {
            background: #ffffff;
            color: var(--ink);
        }
        [data-testid="stHeader"] {background: rgba(255,255,255,.96);}
        .block-container {
            max-width: 980px;
            padding-top: 2.2rem;
            padding-bottom: 2.5rem;
        }
        h1 {
            color: var(--ink);
            font-family: Georgia, "Times New Roman", serif;
            font-size: 2.15rem !important;
            font-weight: 600 !important;
            line-height: 1.18 !important;
            letter-spacing: 0 !important;
        }
        h2, h3 {
            color: var(--ink);
            font-family: Georgia, "Times New Roman", serif;
            letter-spacing: 0 !important;
        }
        p, label, [data-testid="stCaptionContainer"] {
            color: var(--ink);
            letter-spacing: 0 !important;
        }
        .section-label {
            border-bottom: 1px solid var(--line);
            color: var(--accent);
            font-size: .84rem;
            font-weight: 700;
            letter-spacing: .04rem;
            margin: 1.15rem 0 .85rem;
            padding-bottom: .45rem;
            text-transform: uppercase;
        }
        div[data-testid="stForm"] {
            border: 0;
            padding: 0;
        }
        div[data-baseweb="select"] > div,
        [data-testid="stNumberInput"] input {
            background: #ffffff !important;
            border-color: var(--line);
            border-radius: 5px;
            color: var(--ink) !important;
            min-height: 2.75rem;
        }
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] svg {
            color: var(--ink) !important;
            fill: var(--ink) !important;
        }
        li[role="option"] {
            line-height: 1.3;
            white-space: normal !important;
        }
        [data-testid="stNumberInput"] [data-baseweb="input"],
        [data-testid="stNumberInput"] button {
            background: #ffffff !important;
            color: var(--ink) !important;
        }
        div[data-testid="stFormSubmitButton"] button {
            background: var(--accent) !important;
            border: 1px solid var(--accent) !important;
            border-radius: 5px;
            color: #ffffff !important;
            font-weight: 700;
            min-height: 3rem;
        }
        div[data-testid="stFormSubmitButton"] button p {
            color: #ffffff !important;
        }
        div[data-testid="stFormSubmitButton"] button:hover {
            background: #0f574f !important;
            border-color: #0f574f !important;
            color: #ffffff !important;
        }
        .result-panel {
            background: var(--surface);
            border-left: 5px solid var(--warm);
            margin-top: 1.5rem;
            padding: 1.25rem 1.4rem 1.3rem;
        }
        .result-label {
            color: var(--muted);
            font-size: .9rem;
            font-weight: 700;
            margin-bottom: .25rem;
            text-transform: uppercase;
        }
        .result-value {
            color: var(--ink);
            font-family: Georgia, "Times New Roman", serif;
            font-size: 2.75rem;
            font-weight: 600;
            line-height: 1.05;
        }
        .result-note {
            color: var(--muted);
            font-size: .9rem;
            margin-top: .45rem;
        }
        @media (max-width: 640px) {
            .block-container {padding-top: 1.35rem;}
            h1 {font-size: 1.75rem !important;}
            .result-value {font-size: 2.25rem;}
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("MM auto-HCT 12-month mortality estimate")
    st.caption(
        "Enter baseline information available before autologous hematopoietic cell transplantation."
    )

    with st.form("prediction_form", border=False):
        st.markdown('<div class="section-label">Patient and functional status</div>', unsafe_allow_html=True)
        left, right = st.columns(2, gap="large")
        with left:
            age_spec = artifact["numeric"]["age"]
            age = st.number_input(
                "Age at auto-HCT (years)",
                min_value=20.0,
                max_value=84.0,
                value=round(float(age_spec["median"]), 1),
                step=1.0,
            )
            sex = clinical_select("sex", artifact)
            race = clinical_select("race", artifact)
        with right:
            kps = clinical_select("kps", artifact)
            hct_ci = clinical_select("hct_ci", artifact)

        st.markdown('<div class="section-label">Disease and transplant characteristics</div>', unsafe_allow_html=True)
        left, right = st.columns(2, gap="large")
        with left:
            iss_stage = clinical_select("iss_stage", artifact)
            cytogenetic_risk = clinical_select("cytogenetic_risk", artifact)
            disease_status = clinical_select("disease_status", artifact)
        with right:
            myeloma_status = clinical_select("myeloma_status", artifact)
            conditioning = clinical_select("melphalan_or_conditioning", artifact)

        submitted = st.form_submit_button(
            "Predict 12-month mortality",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        values = {
            "age": age,
            "sex": sex,
            "race": race,
            "kps": kps,
            "hct_ci": hct_ci,
            "iss_stage": iss_stage,
            "cytogenetic_risk": cytogenetic_risk,
            "disease_status": disease_status,
            "myeloma_status": myeloma_status,
            "melphalan_or_conditioning": conditioning,
        }
        raw_score = predict_raw(values, artifact)
        mapped_risk = apply_platt(raw_score, float(platt["alpha"]), float(platt["gamma"]))
        st.session_state["mortality_estimate"] = mapped_risk

    if "mortality_estimate" in st.session_state:
        estimate = 100.0 * st.session_state["mortality_estimate"]
        st.markdown(
            f"""
            <div class="result-panel">
                <div class="result-label">Illustrative 12-month mortality estimate</div>
                <div class="result-value">{estimate:.1f}%</div>
                <div class="result-note">Research estimate using the study probability-mapping layer.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("About this estimate"):
        st.write(
            "The estimate combines the locked stable-core score with the study's split-sample "
            "Platt mapping. Local validation and recalibration are required before clinical implementation."
        )

    st.caption(
        "Research interface. The application does not write entered patient information to a database or file."
    )


if __name__ == "__main__":
    main()
