"""
InternSure AI - Company Verification Agent

LangGraph coordinates three steps:
1. Check whether the supplied website can be reached safely.
2. Compare the website domain with the recruiter's email domain.
3. Ask an LLM to explain the supplied evidence and suggest follow-up checks.

The LLM does NOT independently verify company registration or employment.
"""

import ipaddress
import json
import os
import re
import socket
from typing import Any, TypedDict
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from openai import OpenAI

load_dotenv()


class CompanyState(TypedDict, total=False):
    company_name: str
    website: str
    recruiter_email: str
    offer_details: str
    website_result: dict[str, Any]
    domain_result: dict[str, Any]
    llm_result: dict[str, Any]
    final_result: dict[str, Any]


FREE_EMAIL_PROVIDERS = {
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com",
    "live.com", "icloud.com", "proton.me", "protonmail.com",
    "rediffmail.com"
}


def normalize_website(raw_website: str) -> str:
    """Add https:// when the user enters a bare domain."""
    value = (raw_website or "").strip()
    if not value:
        return ""
    if not re.match(r"^https?://", value, re.IGNORECASE):
        value = "https://" + value
    return value


def get_host(value: str) -> str:
    """Return a normalized host from a website URL or email address."""
    value = (value or "").strip()
    if "@" in value and "://" not in value:
        return value.rsplit("@", 1)[1].lower().strip(".")
    parsed = urlparse(normalize_website(value))
    return (parsed.hostname or "").lower().removeprefix("www.").strip(".")


def is_public_host(host: str) -> bool:
    """
    Basic SSRF protection: reject localhost/private/reserved IP addresses.
    The request below also disables redirects so a website cannot redirect
    the server to a private address.
    """
    if not host or host in {"localhost", "localhost.localdomain"}:
        return False
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, None)}
    except socket.gaierror:
        return False

    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
            if not ip.is_global:
                return False
        except ValueError:
            return False
    return bool(addresses)


def check_website(state: CompanyState) -> dict:
    website = normalize_website(state.get("website", ""))
    if not website:
        return {
            "website_result": {
                "provided": False,
                "reachable": None,
                "message": "No company website was supplied."
            }
        }

    parsed = urlparse(website)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return {"website_result": {
            "provided": True, "reachable": False,
            "message": "The website address is not a valid HTTP or HTTPS URL."
        }}

    host = parsed.hostname.lower()
    if not is_public_host(host):
        return {"website_result": {
            "provided": True, "reachable": False,
            "message": "The website host could not be safely checked (it may be private, local, or unavailable)."
        }}

    try:
        response = requests.get(
            website,
            timeout=8,
            headers={"User-Agent": "InternSureAI-StudentProject/1.0"},
            allow_redirects=False
        )
        # Do not follow redirects: the destination has not been validated.
        soup = BeautifulSoup(response.text[:500_000], "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        is_reachable = 200 <= response.status_code < 400 and response.status_code != 399

        message = f"Website responded with HTTP status {response.status_code}."
        if 300 <= response.status_code < 400:
            message += " It redirects; the destination was not followed automatically."
        return {"website_result": {
            "provided": True,
            "reachable": is_reachable,
            "status_code": response.status_code,
            "title": title[:180],
            "host": host,
            "message": message
        }}
    except requests.RequestException as exc:
        return {"website_result": {
            "provided": True,
            "reachable": False,
            "host": host,
            "message": f"Could not reach the supplied website: {type(exc).__name__}."
        }}


def compare_domains(state: CompanyState) -> dict:
    website_host = get_host(state.get("website", ""))
    email = (state.get("recruiter_email") or "").strip().lower()

    email_domain = None
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        email_domain = email.rsplit("@", 1)[1]

    if not website_host or not email_domain:
        return {"domain_result": {
            "checked": False,
            "website_domain": website_host or None,
            "email_domain": email_domain,
            "match": None,
            "message": "A valid website and recruiter email are both needed for a domain comparison."
        }}

    is_free_email = email_domain in FREE_EMAIL_PROVIDERS
    # Accept the same host and subdomains, with a dot boundary.
    domain_match = (
        email_domain == website_host
        or email_domain.endswith("." + website_host)
        or website_host.endswith("." + email_domain)
    )

    if is_free_email:
        message = (
            "The recruiter uses a public email provider. This is not proof of fraud, "
            "but it does not independently connect the sender to the company."
        )
        domain_match = False
    elif domain_match:
        message = (
            "The email domain is the same as, or a subdomain of, the supplied website domain. "
            "This is a consistency signal only; it does not prove the sender works there."
        )
    else:
        message = (
            "The recruiter email domain differs from the supplied company website domain. "
            "Ask the company to confirm the recruiter using contact details found independently."
        )

    return {"domain_result": {
        "checked": True,
        "website_domain": website_host,
        "email_domain": email_domain,
        "match": domain_match,
        "free_email_provider": is_free_email,
        "message": message
    }}


def ask_llm_to_review(state: CompanyState) -> dict:
    """Use the OpenAI API to explain evidence without inventing verification."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {"llm_result": {
            "available": False,
            "assessment": (
                "LLM review was skipped because OPENAI_API_KEY is not configured. "
                "The website and domain checks above still ran."
            ),
            "follow_up_checks": [
                "Contact the company using a phone number or email found independently on its official website.",
                "Ask the company to confirm the recruiter and the exact role.",
                "Do not pay application, registration, training, or security-deposit fees."
            ]
        }}

    client = OpenAI(api_key=api_key)
    evidence = {
        "company_name_entered_by_user": state.get("company_name", ""),
        "website_entered_by_user": state.get("website", ""),
        "recruiter_email_entered_by_user": state.get("recruiter_email", ""),
        "offer_or_job_details_entered_by_user": state.get("offer_details", ""),
        "website_check": state.get("website_result", {}),
        "domain_comparison": state.get("domain_result", {})
    }

    instructions = """
You are the explanation component of InternSure AI, a student safety screening prototype.
Analyze ONLY the evidence supplied by the user and the deterministic checks.
Do not claim that you searched company registries, LinkedIn, employee databases, or the web.
A reachable website does not prove that a company is legitimate.
A matching email domain does not prove that the sender is an employee.
A mismatched or free email domain is a reason to verify, not proof of fraud.
Do not invent company facts or claim a company is verified.
Return valid JSON only with these keys:
{
  "assessment": "2-4 clear sentences for a student",
  "observations": ["evidence-based observation"],
  "follow_up_checks": ["specific check the student can perform"],
  "limitations": ["what this analysis cannot establish"]
}
Use cautious language. If evidence is missing, say so.
"""

    try:
        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-5.5"),
            instructions=instructions,
            input=json.dumps(evidence, ensure_ascii=False)
        )
        raw_text = response.output_text.strip()
        # Be tolerant if a model wraps JSON in a markdown code fence.
        raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.IGNORECASE)
        parsed = json.loads(raw_text)
        return {"llm_result": {
            "available": True,
            "model": os.getenv("OPENAI_MODEL", "gpt-5.5"),
            "assessment": str(parsed.get("assessment", "")),
            "observations": parsed.get("observations", []),
            "follow_up_checks": parsed.get("follow_up_checks", []),
            "limitations": parsed.get("limitations", [])
        }}
    except Exception as exc:
        return {"llm_result": {
            "available": False,
            "error": type(exc).__name__,
            "assessment": (
                "The LLM explanation could not be generated. Review the website and domain "
                "evidence manually; do not treat this as a verification result."
            ),
            "follow_up_checks": [
                "Contact the company through independently located official contact details.",
                "Ask the company to confirm the recruiter and job opening."
            ]
        }}


def build_final_result(state: CompanyState) -> dict:
    website = state.get("website_result", {})
    domain = state.get("domain_result", {})
    llm = state.get("llm_result", {})

    # Transparent demonstration score, NOT a trained or calibrated probability.
    score = 0
    findings = []

    if website.get("provided") and website.get("reachable") is False:
        score += 15
        findings.append("The supplied website could not be reached or safely checked.")
    if domain.get("checked") and domain.get("match") is False:
        score += 25
        findings.append(domain.get("message", "Email domain mismatch."))
    if not website.get("provided"):
        findings.append("No company website was supplied.")
    if not domain.get("checked"):
        findings.append("Recruiter email and website domain could not both be compared.")
    if website.get("reachable") is True:
        findings.append("The website responded. This does not establish that the company or offer is genuine.")

    score = min(score, 100)
    if score >= 30:
        level = "High"
    elif score >= 15:
        level = "Medium"
    else:
        level = "Low"

    result = {
        "risk_score": score,
        "level": level,
        "score_note": "Illustrative rule-based indicator score, not a fraud probability or trained ML prediction.",
        "company_name": state.get("company_name", ""),
        "website_result": website,
        "domain_result": domain,
        "llm_result": llm,
        "findings": findings,
        "summary": llm.get("assessment") or "Review the evidence and independently contact the company before trusting the opportunity.",
        "method": "langgraph_company_agent"
    }
    return {"final_result": result}


# Each function above is a LangGraph node. LangGraph passes shared state
# from one node to the next in the order defined below.
builder = StateGraph(CompanyState)
builder.add_node("website_check", check_website)
builder.add_node("domain_comparison", compare_domains)
builder.add_node("llm_review", ask_llm_to_review)
builder.add_node("create_report", build_final_result)

builder.add_edge(START, "website_check")
builder.add_edge("website_check", "domain_comparison")
builder.add_edge("domain_comparison", "llm_review")
builder.add_edge("llm_review", "create_report")
builder.add_edge("create_report", END)

company_graph = builder.compile()


def run_company_agent(payload: dict) -> dict:
    """Public function called by the Flask API."""
    initial_state: CompanyState = {
        "company_name": str(payload.get("company_name", "")).strip(),
        "website": str(payload.get("website", "")).strip(),
        "recruiter_email": str(payload.get("recruiter_email", "")).strip(),
        "offer_details": str(payload.get("offer_details", "")).strip()
    }
    result = company_graph.invoke(initial_state)
    return result["final_result"]
