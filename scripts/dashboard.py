"""Build an offline dashboard from the report files for one run."""
import json
import os
import sys
from html import escape
from pathlib import Path


root = Path(sys.argv[1])
root.mkdir(exist_ok=True, parents=True)
sections = []


def read(name):
    path = root / name
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else None


def table(headers, rows):
    def row(tag, values):
        return "<tr>" + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values) + "</tr>"
    return "<table><thead>" + row("th", headers) + "</thead><tbody>" + "".join(row("td", r) for r in rows) + "</tbody></table>"


def section(title, summary, details, files):
    links = " · ".join(f'<a href="{name}">{name}</a>' for name in files if (root / name).is_file())
    sections.append(f"<section><h2>{escape(title)}</h2><p>{escape(summary)}</p>{details}<footer>{links}</footer></section>")


def count_summary(items, label):
    return "Report unavailable" if items is None else f"{len(items)} {label}"


outcomes = read("checks.json") or {}
run_id = os.environ.get("GITHUB_RUN_ID", "")
revision = os.environ.get("GITHUB_SHA", "")
jobs = [("SonarQube job", os.getenv("SONAR_JOB", "unrecorded")),
        ("Scanner and runtime job", os.getenv("CHECKS_JOB", "unrecorded"))]
if run_id or outcomes:
    section("Pipeline", f"Run {run_id} · {revision}", table(("Check", "Outcome"), jobs + list(outcomes.items())), ["checks.json"])

gate = read("sonar-gate.json")
measures = read("sonar-metrics.json") or {}
issues = read("sonar-issues.json")
metric_rows = [(m["metric"], m.get("value", "—")) for m in measures.get("component", {}).get("measures", [])]
issue_rows = [(i["rule"], i.get("severity", ""), i["component"], i.get("line", "—"), i["message"]) for i in issues or []]
gate_status = gate["projectStatus"]["status"] if gate else "unavailable"
section("SAST · SonarQube", f"Quality gate {gate_status} · " + count_summary(issues, "open issues"),
        table(("Overall metric", "Value"), metric_rows) + (table(("Rule", "Severity", "File", "Line", "Message"), issue_rows) if issue_rows else ""),
        ["sonar-metrics.json", "sonar-gate.json", "sonar-issues.json", "coverage.xml"])

for tool, filename in [("Bandit", "bandit.json"), ("Semgrep", "semgrep.json")]:
    report = read(filename)
    results = report["results"] if report is not None else None
    rows = []
    for item in results or []:
        if tool == "Bandit":
            rows.append((item["test_id"], item["issue_severity"], item["filename"], item["line_number"], item["issue_text"]))
        else:
            rows.append((item["check_id"], item["extra"]["severity"], item["path"], item["start"]["line"], item["extra"]["message"]))
    section("SAST · " + tool, count_summary(results, "findings"),
            table(("Rule", "Severity", "File", "Line", "Finding"), rows) if rows else "", [filename])

audit = read("pip-audit.json")
deps = audit["dependencies"] if audit is not None else []
vulns = [(d["name"], d.get("version", ""), v["id"], ", ".join(v.get("fix_versions", [])), v.get("description", "")) for d in deps for v in d.get("vulns", [])]
inventory = table(("Package", "Version", "Audit"), [(d["name"], d.get("version", "—"), d.get("skip_reason", str(len(d.get("vulns", []))) + " findings")) for d in deps])
section("SCA · Python dependencies", f"{len(vulns)} known vulnerabilities across {len(deps)} packages" if audit is not None else "Report unavailable",
        (table(("Package", "Installed", "Advisory", "Fix versions", "Description"), vulns) if vulns else "") + "<details><summary>Package inventory</summary>" + inventory + "</details>", ["pip-audit.json"])

zap = read("zap.json")
alerts = [a for site in (zap or {}).get("site", []) for a in site.get("alerts", [])]
section("DAST · ZAP Baseline", count_summary(alerts if zap is not None else None, "alert types from passive scanning"),
        table(("Alert", "Risk", "Instances", "Example URL"), [(a["alert"], a["riskdesc"], a.get("count", len(a.get("instances", []))), next((i.get("uri", "") for i in a.get("instances", [])), "")) for a in alerts]) if alerts else "", ["zap.html", "zap.json"])

leaks = read("gitleaks.json")
section("Secrets · Gitleaks", count_summary(leaks, "findings in Git history"),
        table(("Rule", "File", "Line", "Commit"), [(i["RuleID"], i["File"], i["StartLine"], i["Commit"][:8]) for i in leaks]) if leaks else "", ["gitleaks.json"])

k6 = read("k6.json")
metrics = (k6 or {}).get("metrics", {})
rates = metrics.get("http_req_duration", {}).get("values", {})
section("Performance · k6 and Locust", "Locust write/read workload and k6 task-list reads",
        table(("k6 metric", "Result"), [("Requests", metrics.get("http_reqs", {}).get("values", {}).get("count", "unavailable")),
                                        ("95th percentile (ms)", round(rates["p(95)"], 2) if "p(95)" in rates else "unavailable")]),
        ["k6.json", "locust.html"])

style = """body{font:16px/1.55 system-ui,sans-serif;margin:0;background:#f3f5f7;color:#152936}
main{max-width:1060px;margin:auto;padding:30px 4vw}h1{font-size:2.4rem}section{background:white;
border:1px solid #cdd8dd;border-radius:8px;margin:1rem 0;padding:1rem 1.4rem;overflow-x:auto}
h2{margin:0;color:#145157}p{margin:.4rem 0}table{width:100%;border-collapse:collapse}
th,td{text-align:left;vertical-align:top;padding:.4rem;border-bottom:1px solid #dde5e7;overflow-wrap:anywhere}
th{color:#405b67}footer,details{margin-top:.7rem}a{color:#075e77}summary{cursor:pointer}"""
html = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>FastAPI security report</title><style>' + style + '</style><main><h1>FastAPI security report</h1>' + "".join(sections) + '</main></html>'
(root / "index.html").write_text(html, encoding="utf-8")
