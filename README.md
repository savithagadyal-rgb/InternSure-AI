# InternSure AI - Agentic AI Upgrade (Company Module)

This version upgrades the starter Flask project with a LangGraph workflow and an OpenAI API-powered explanation step.

## What the first module does

1. Website check: tries to reach the website and reads its page title.
2. Domain comparison: compares the recruiter email domain with the supplied company website domain.
3. LLM explanation: explains only the evidence provided to it and suggests follow-up checks.
4. Final report: combines the results into an illustrative indicator score.

**Important:** This is not a company registry lookup, employee-directory lookup, or proof of recruiter employment. A website responding or an email domain matching does not prove an offer is genuine. The score is a simple demonstration score, not a trained model or calibrated probability.

## Folder structure

```text
InternSure-AI/
  backend/
    agents/
      __init__.py
      company_agent.py
    app.py
  frontend/
    index.html
    style.css
    script.js
  .env.example
  .gitignore
  requirements.txt
  README.md
```

## Requirements

- Python 3.10 or newer
- VS Code
- Internet connection for website checks and the LLM API
- An OpenAI API key with API billing/credits enabled

## Windows installation

Open VS Code, choose **File > Open Folder**, and open the `InternSure-AI` folder.

Open the VS Code terminal (**Terminal > New Terminal**) and run:

```powershell
python --version
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Configure the API key

In the project root, make a copy of `.env.example` and name the copy `.env`.

Open `.env` and replace `your_api_key_here` with your own key:

```text
OPENAI_API_KEY=your_real_api_key
OPENAI_MODEL=gpt-5.5
```

Do not share your API key, upload `.env` to GitHub, or paste the key into frontend JavaScript. The key must stay on the backend.

If you do not configure an API key, the website and domain checks still run, but the LLM explanation is skipped.

## Run the backend

In the VS Code terminal, make sure you are in the project root and the virtual environment is active. Then run:

```powershell
cd backend
python app.py
```

You should see Flask running at `http://127.0.0.1:5000`.

Keep this terminal open.

## Run the frontend

Open a **second** VS Code terminal. From the project root, run:

```powershell
cd frontend
python -m http.server 5500
```

Open this address in your browser:

```text
http://127.0.0.1:5500
```

## Test the backend directly (optional)

With Flask running, open a third terminal and run:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:5000/analyze -Method Post -ContentType "application/json" -Body '{"company_name":"Example Company","website":"https://example.com","recruiter_email":"hr@example.com","offer_details":"Software engineering internship"}'
```

The example.com domain is for testing only; this does not endorse or verify any company.

## How LangGraph is used

`company_agent.py` defines a shared state (`CompanyState`) and four nodes:

- `website_check`
- `domain_comparison`
- `llm_review`
- `create_report`

The graph connects them from `START` to `END`. The Flask route calls `run_company_agent()`, which invokes the graph and returns the report.

## Troubleshooting

- `OPENAI_API_KEY is not configured`: check that `.env` is in the project root (same level as `requirements.txt`) and that the key name is exactly `OPENAI_API_KEY`.
- `ModuleNotFoundError`: activate `venv` and run `pip install -r requirements.txt` again.
- API authentication or quota error: check the API key and API billing/usage in your API account.
- Website check fails: some websites block automated requests, require browser JavaScript, or are temporarily unavailable. That is not proof of fraud.
- Port already in use: stop the other server or change the port in `app.py`.

## Next modules

After testing this company module, add separate LangGraph nodes/agents for:
- Recruiter verification
- Offer-letter analysis and document extraction
- Fraud-risk aggregation using your ML model
