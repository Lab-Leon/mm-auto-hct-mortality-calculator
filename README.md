# MM auto-HCT 12-month mortality risk-ordering research interface

Minimal Streamlit package for the stable-core baseline research interface described in the manuscript.

## Scope

The app accepts clinician-facing baseline inputs, generates a locked raw model score and applies the study Platt layer to display an illustrative 12-month mortality estimate. The bundled calibration coefficients are from a validation split-sample feasibility analysis and require local validation before clinical implementation.

This repository contains no patient-level data and no source dataset identifiers.

## Files

- `app.py`: Streamlit entry point and calculator logic.
- `model.json`: locked transparent surrogate coefficients and calibration metadata.
- `requirements.txt`: minimal deployment dependency.
- `README.md`: local and cloud deployment instructions.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501` by default.

## Deploy on Streamlit Community Cloud

1. Create a GitHub repository and upload these four files to the repository root.
2. Sign in to Streamlit Community Cloud and choose **Create app**.
3. Select the repository and branch, and set the entrypoint to `app.py`.
4. Choose **Deploy**.

No secrets, database or external data download is required.

## Use

Enter the available baseline characteristics on the main page and select **Predict 12-month mortality**. The result area displays one illustrative 12-month estimate. Source-dependent registry definitions are written out in the relevant option lists rather than shown as internal numeric codes.

## Intended use

Research and model-audit use only. The interface does not recommend treatment or monitoring actions. Prospective use requires an independently estimated local calibration layer, calibration-drift monitoring and appropriate clinical governance.
