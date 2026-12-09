const form = document.getElementById("jobForm");
const resultBox = document.getElementById("result");
const analyzeBtn = document.getElementById("analyzeBtn");

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const payload = {
    company_name: document.getElementById("companyName").value.trim(),
    website: document.getElementById("website").value.trim(),
    recruiter_email: document.getElementById("email").value.trim(),
    offer_details: document.getElementById("jobText").value.trim()
  };

  analyzeBtn.disabled = true;
  analyzeBtn.querySelector("span").textContent = "Agent is checking...";
  resultBox.classList.remove("hidden");
  resultBox.innerHTML = "<p>LangGraph is running the company verification workflow...</p>";

  try {
    const response = await fetch("http://127.0.0.1:5000/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not analyze these details.");

    const statusClass = String(data.level || "low").toLowerCase();
    const website = data.website_result || {};
    const domain = data.domain_result || {};
    const llm = data.llm_result || {};

    const list = (items) => (Array.isArray(items) && items.length)
      ? items.map(item => `<li>${escapeHtml(item)}</li>`).join("")
      : "<li>No additional points were returned.</li>";

    resultBox.innerHTML = `
      <div class="result-top">
        <div><p class="step-label">COMPANY AGENT RESULT</p><h2>${escapeHtml(data.company_name || "Company review")}</h2></div>
        <div class="score">${Number(data.risk_score || 0)}/100</div>
      </div>
      <p><span class="status ${statusClass}">${escapeHtml(data.level || "Unknown")} indicator level</span></p>
      <p class="muted">${escapeHtml(data.summary || "")}</p>
      <p class="hint">${escapeHtml(data.score_note || "")}</p>

      <h3>1. Website check</h3>
      <p>${escapeHtml(website.message || "No website check was completed.")}</p>
      ${website.title ? `<p><b>Page title:</b> ${escapeHtml(website.title)}</p>` : ""}

      <h3>2. Recruiter email domain check</h3>
      <p>${escapeHtml(domain.message || "Domain comparison was not possible.")}</p>

      <h3>3. AI observations</h3>
      <ul class="findings">${list(llm.observations)}</ul>

      <h3>Recommended next checks</h3>
      <ul class="findings">${list(llm.follow_up_checks)}</ul>

      <h3>Limitations</h3>
      <ul class="findings">${list(llm.limitations)}</ul>

      <div class="disclaimer"><b>Important:</b> This is a screening prototype. A reachable website or matching email domain does not prove that the company, recruiter or offer is genuine. Confirm the role using contact details you find independently on the company's official website.</div>
    `;
    resultBox.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    resultBox.innerHTML = `<p role="alert">Unable to complete the analysis. Check that the Flask server is running and your API configuration is correct. Details: ${escapeHtml(error.message)}</p>`;
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.querySelector("span").textContent = "Run company agent";
  }
});

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[char]));
}
