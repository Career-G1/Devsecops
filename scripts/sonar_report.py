"""Export the gate, overall metrics and issue list while the server is available."""
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def fetch(endpoint, **params):
    url = os.environ["SONAR_HOST"] + "/api/" + endpoint + "?" + urlencode(params)
    request = Request(url, headers={"Authorization": "Bearer " + os.environ["SONAR_TOKEN"]})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def save(name, data):
    Path("reports", name).write_text(json.dumps(data, indent=2), encoding="utf-8")


project = "fastapi-lab"
save("sonar-gate.json", fetch("qualitygates/project_status", projectKey=project))
metrics = "coverage,lines_to_cover,uncovered_lines,ncloc,duplicated_lines_density,security_rating,reliability_rating,sqale_rating,security_hotspots"
save("sonar-metrics.json", fetch("measures/component", component=project, metricKeys=metrics))
issues = []
page = 1
while True:
    result = fetch("issues/search", componentKeys=project, resolved="false", p=page, ps=100)
    issues.extend(result["issues"])
    if len(issues) >= result["paging"]["total"] or not result["issues"]:
        break
    page += 1
save("sonar-issues.json", issues)
