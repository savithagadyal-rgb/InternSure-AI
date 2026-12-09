from flask import Flask, jsonify, request
from flask_cors import CORS

from agents.company_agent import run_company_agent

app = Flask(__name__)
CORS(app)


@app.get("/")
def home():
    return jsonify({
        "message": "InternSure AI backend is running.",
        "module": "Company Verification Agent",
        "framework": "LangGraph"
    })


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/analyze")
def analyze():
    data = request.get_json(silent=True) or {}

    company_name = str(data.get("company_name", "")).strip()
    website = str(data.get("website", "")).strip()
    recruiter_email = str(data.get("recruiter_email", "")).strip()
    offer_details = str(data.get("offer_details", "")).strip()

    if not company_name:
        return jsonify({"error": "Please enter the company name."}), 400
    if not website and not recruiter_email and not offer_details:
        return jsonify({
            "error": "Enter at least a website, recruiter email, or job/offer details."
        }), 400

    try:
        result = run_company_agent(data)
        return jsonify(result)
    except Exception as exc:
        app.logger.exception("Company agent failed")
        return jsonify({
            "error": "The company verification workflow failed.",
            "details": type(exc).__name__
        }), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
