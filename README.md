# FastAPI security lab

Build a task list, save a task in PostgreSQL, and follow the same change through static analysis, secret detection, dependency auditing, runtime inspection and performance tests. GitHub Actions fits this lab because a push starts a fresh Docker-capable runner. Jenkins makes sense for a team that already operates a controller and agents or needs access to a private build network.

## Run the application

Start Docker Desktop in Linux container mode. From this directory in PowerShell, run the following. The first line creates a local database password on first use. Keep the same file when restarting the lab.

```powershell
if (!(Test-Path .env)) { "POSTGRES_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env }
docker compose up --build -d --wait api
```

Open [Swagger UI](http://localhost:8000/docs). Expand **POST /tasks**, choose **Try it out**, enter `{"title":"Learn SAST"}`, and select **Execute**. A successful write returns HTTP 201 and a database-generated ID. Execute **GET /tasks** to see the latest 100 entries. An empty title should return HTTP 422.

To inspect the same data directly, run the following from PowerShell.

```powershell
docker compose exec db psql -U postgres -d tasks -c "SELECT id, title FROM tasks ORDER BY id DESC LIMIT 5"
```

Only the API publishes a host port, bound to loopback. The API connects to the Compose service named `db` using a role with read and insert permissions. The database initializes its schema on first startup and keeps tasks in a named volume. Use `docker compose down` to stop the lab and preserve the data.

## Run the security and performance checks

Leave the API running for the final check. On Windows with Docker Desktop, run these commands from the project directory.

```powershell
New-Item -ItemType Directory -Force reports | Out-Null
docker compose build api sast sca
docker compose run --rm sast
docker compose run --rm semgrep
docker compose run --rm gitleaks
docker compose run --rm sca
docker compose run --rm dast
docker compose run --rm locust
docker compose run --rm k6
```

Each scan returns its own exit code. Check `$LASTEXITCODE` immediately after a command. Zero means that check passed its configured gate. Reports are written under `reports/`.

Gitleaks requires a Git checkout with commits. CI fetches the full history. Locust creates sample rows in whichever lab database is running. Both performance tests target the Compose service named `api`.

| Check | What to learn from this app | What blocks CI |
| --- | --- | --- |
| SAST · SonarQube | Inspect the project's Python issues in the SonarQube dashboard. The scanner waits for the server to finish analysis. | A failing quality gate or analysis error. CI saves the gate status and evaluated conditions in `sonar-gate.json`. |
| SAST · Semgrep | Review Python rule matches in `semgrep.json`. Follow the rule description and source location to decide how to fix each finding. | Any finding from the Python ruleset or a strict scan error. |
| Secrets · Gitleaks | Inspect committed history for potential credentials. Use the redacted report to locate the commit and file. Rotate an exposed credential before cleaning up its history. | Any detected secret or scan error. |
| Performance · Locust | Three simulated users repeatedly create and list tasks for 20 seconds. Inspect request counts and failures in `locust.html`. | Failed requests or test errors. |
| Performance · k6 | Three users read the task list for 20 seconds. Inspect the latency and threshold metrics in `k6.json`. | Any failed request, status check failure, or 95th-percentile latency of one second or more. |
| SAST · Bandit | Inspect the Python source before starting the server. Look at `create_task` in `app/main.py`. The SQL statement and the user-supplied title are passed to PostgreSQL separately. Bandit checks for risky Python patterns. | Any Bandit finding or scanner error. Open `bandit.json` and use the rule ID, filename, and line number to review a finding. |
| SCA · pip-audit | Compare installed Python package versions, including indirect dependencies, with published advisories. The API build saves its resolved versions before scanner tools are installed. Fresh builds can resolve newer versions within `requirements.txt`. | A known vulnerability or audit error. In `pip-audit.json`, look for a package with a nonempty `vulns` list. Review its advisory and fix versions, update the dependency, rebuild and rerun. |
| DAST · ZAP Baseline | Crawl the running API from its home page and inspect HTTP responses. The page links to the task list, database health check and API schema. Passive coverage depends on which URLs the crawler reaches. | Rule 10021 flags a missing `X-Content-Type-Options` header. That rule and scanner errors block CI. Other alerts remain visible as warnings in `zap.html`. |

### Run SonarQube locally

From the project root, run `docker compose run --build --rm tests` before running the scanner. Four API tests exercise validation, security headers, and PostgreSQL reads and writes. The test container writes `reports/coverage.xml` for the scanner to import.

Run `docker compose up -d sonarqube`. Open [SonarQube](http://localhost:9000) once startup finishes. On a fresh server, sign in with the initial admin/admin credentials and change the password. Under **My Account → Security**, create a user token for the lab administrator. The scanner uses that account's permission to create the lab project on first analysis. In PowerShell 7, enter the token at the masked prompt.

```powershell
$env:SONAR_TOKEN = Read-Host 'Sonar token' -MaskInput
docker compose run --rm sonar-scanner
Remove-Item Env:SONAR_TOKEN
```

Open **FastAPI security lab** in the dashboard to review issues and the gate. The local server can be stopped and restarted with `docker compose stop sonarqube` and `docker compose start sonarqube`. CI creates a separate disposable server and token for each run. Its embedded lab database starts fresh, so it has no previous-push baseline for new-code comparisons.

### Try a gate you can see

1. Run the baseline and open `reports/zap.html`. Inspect the URLs and the result for the content-type header.
2. In your local copy of `app/main.py`, temporarily remove the line that sets `X-Content-Type-Options`. Run `docker compose up --build -d --wait api`, then `docker compose run --rm dast`.
3. Inspect rule 10021 in the report and the scanner exit code. Restore the header, rebuild the API and repeat the check. This demonstrates how a change to a running response can block a release.

## Follow a change through GitHub Actions

Push the project, including `.github/workflows/security.yml`, to a GitHub repository with Actions enabled. Open **Actions → API security checks**. One job starts SonarQube in Docker and waits for its quality gate. A second builds the API and scanners, checks secrets, source and dependencies, then starts a disposable PostgreSQL-backed API for a smoke test, ZAP, Locust and k6. Independent checks continue after a finding so you can review several results from one push. Runtime checks require a healthy staging API. Download **security-reports** and **sonar-quality-gate** from the run summary. CI removes its staging data after the run.

To use this as a merge gate, make the **security** job a required status check in the target branch rules. A future deployment job can depend on it with `needs: security`. The lab ends at the security gate and uses a local, unauthenticated API for learning.

For the combined report, download **devsecops-dashboard** from the Actions run, extract the entire ZIP, and open **index.html**. The dashboard includes job outcomes, SAST findings, the dependency inventory and advisories, ZAP alerts, redacted secret findings, and performance results. Its links open the original reports offline. Missing reports are labeled when a scanner cannot finish. Each artifact describes one run.

The SCA check covers Python application dependencies. Container OS packages and license policy require separate checks. ZAP Baseline inspects ordinary responses and headers. A passing run gives no assurance about injection, authorization, or write paths that the crawler never exercises.

Tool references are available in the [Bandit CLI manual](https://bandit.readthedocs.io/en/latest/man/bandit.html), [pip-audit documentation](https://github.com/pypa/pip-audit), and [ZAP Baseline guide](https://www.zaproxy.org/docs/docker/baseline-scan/).

# Devsecops
