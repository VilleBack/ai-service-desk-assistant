# AI Service Desk Assistant

A learning and portfolio project inspired by practical IT Service Desk work. It processes fictional support tickets and compares straightforward rule-based classification with optional Google Gemini analysis. The project was developed with AI-assisted software development using ChatGPT, GitHub Copilot, and Codex. It is a functional prototype, not a production-ready service.

## What it does

- Classifies ticket categories and suggests priorities using case-insensitive keyword rules.
- Optionally asks Gemini (`gemini-3.5-flash-lite`) to return a category and priority as structured JSON.
- Validates ticket inputs and AI responses, and logs API failures without logging raw exception messages.
- Rule-based mode recommends an action based on the ticket's original priority; AI-assisted mode uses the final suggested priority. Issue descriptions are displayed in application output in both modes and sent to Gemini when AI analysis is performed. The application does not execute support actions or connect to a ticketing system.

### Rule-based classification

The current category rules map VPN issues to Network, Outlook issues to Software, laptop or mouse issues to Hardware, and other issues to Other. Priority rules classify “server is down” and “won't start” as High; “crashing” and “slow” as Medium; “mouse” as Low; and other cases as Medium. These keyword rules are intentionally simple and can produce incorrect results.

### Optional AI behavior

In `main.py --ai` mode, each valid ticket's issue description is sent to Gemini. If an API key is missing or an analysis fails validation or the API request fails, the application uses the rule-based result as a fallback. If the ticket's original priority is High and the rule-based suggestion is lower, fallback preserves the original High priority. This safeguard applies only to rule-based fallback; a successful AI prediction can still lower the original High priority, which is a limitation for production use. The application reports the final result and continues; fallback does not make the application run fail.

The Gemini request uses a configured 10-second request timeout. This is a per-request timeout setting, not a guaranteed total execution deadline.

Tickets must be objects with a positive integer ID, a non-empty issue, an allowed priority, and an allowed status. Invalid individual tickets are skipped. Invalid input files, invalid JSON, or an invalid top-level ticket structure cause an error.

## Project structure and technologies

- `main.py` loads and validates `tickets.json`, applies rule-based or optional AI analysis, prints results, and writes application logs to `app.log`.
- `ai_service.py` resolves Gemini credentials, sends structured requests, validates responses, and safely logs API failures.
- `evaluate.py` evaluates `evaluation_tickets.json` with rules and, optionally, AI. AI evaluation does not use rule-based fallback.
- `gemini_demo.py` and `list_models.py` are standalone development scripts for a sample Gemini analysis and model listing.
- `test_main.py`, `test_ai_service.py`, and `test_evaluate.py` contain the automated pytest suite.
- `tickets.json` and `evaluation_tickets.json` contain fictional ticket data; the evaluation file has 30 labeled tickets.

The project uses Python 3.13, the Google Gen AI SDK, `python-dotenv`, pytest, Docker, Git, and GitHub. Direct Python dependencies are pinned in `requirements.txt`; transitive dependencies are not fully locked.

## Installation and configuration

Prerequisites for local installation: Git and Python 3.13. In Windows PowerShell, clone the repository and enter the project directory:

```powershell
git clone https://github.com/VilleBack/ai-service-desk-assistant.git
Set-Location ai-service-desk-assistant
```

If you plan to run the application directly with Python, create and activate a virtual environment, then install the dependencies. Docker users can skip this step; Docker instructions are below.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Optional API key configuration

An API key is optional for local or Docker rule-based mode and for automated tests; it is required for live Gemini AI analysis. Without an API key, the main application in AI mode uses rule-based fallback. `get_api_key()` checks the `GEMINI_API_KEY` environment variable first. If it is not set, it loads the project `.env` file. An environment variable therefore takes precedence over a value in `.env`.

For local Python or Docker AI use, create `.env` from the safe template only if you do not already have a `.env` file:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
notepad .env
```

Replace the placeholder in `.env` with your own key:

```text
GEMINI_API_KEY=your_api_key_here
```

Do not commit `.env` or put API keys in source code. Git ignores environment files, and Docker excludes them from its build context. For Docker AI commands, pass the local file at runtime with `--env-file .env`; the key is not built into the image.

## Usage

Run the application in rule-based mode or with optional Gemini analysis:

```powershell
python main.py
python main.py --ai
```

Run rule-based evaluation or evaluate both rules and Gemini. AI evaluation waits five seconds between requests by default; `--delay` can set another non-negative delay in seconds:

```powershell
python evaluate.py
python evaluate.py --ai
python evaluate.py --ai --delay 2
```

The application returns exit code 0 after processing tickets, including when it uses rule-based fallback. It returns 1 for unrecoverable ticket-file or top-level input errors. Evaluation returns 1 for an invalid dataset, a missing API key when `--ai` is requested, or when all AI analyses fail. An AI evaluation with at least one valid AI response returns 0; rule-based evaluation returns 0 for a valid dataset.

## Evaluation metrics and results

The evaluation reports:

- **Category accuracy:** correctly predicted categories divided by valid predictions.
- **Priority accuracy:** correctly predicted priorities divided by valid predictions.
- **Exact-match accuracy:** predictions with both category and priority correct divided by valid predictions.
- **Per-priority recall:** tickets correctly assigned each expected priority divided by all tickets with that expected priority. A priority with no expected tickets is reported as N/A.
- **AI coverage:** valid AI predictions divided by all attempted AI analyses.
- **Average analysis latency:** total time spent inside the individual analysis calls divided by attempts. The configured delay between AI requests is excluded.

For AI evaluation, failed analyses are excluded from category, priority, and exact-match accuracy denominators. They count as missed predictions for priority recall and reduce AI coverage. Evaluation measures AI predictions directly, without rule-based fallback.

### Final Docker-based evaluation

The final evaluation was run on December 3, 2026, using `gemini-3.5-flash-lite`, all 30 synthetic evaluation tickets, and a five-second delay between AI requests.

| Metric | Rule-based | Gemini AI |
| --- | ---: | ---: |
| Category accuracy | 14/30 (46.7%) | 30/30 (100.0%) |
| Priority accuracy | 11/30 (36.7%) | 24/30 (80.0%) |
| Exact-match accuracy | 5/30 (16.7%) | 24/30 (80.0%) |
| High priority recall | 0/10 (0.0%) | 10/10 (100.0%) |
| Medium priority recall | 10/10 (100.0%) | 5/10 (50.0%) |
| Low priority recall | 1/10 (10.0%) | 9/10 (90.0%) |
| Average analysis latency | 0.001 ms | 2749.725 ms |
| AI coverage | Not applicable | 30/30 (100.0%) |

All 30 AI analyses succeeded, none failed, and the evaluation returned exit code 0. Of the six incorrect AI priority predictions, five were higher than expected and one was lower.

### Historical AI observations

Earlier local and Docker evaluations are retained here as historical observations; they are not the final results above. Results can vary between runs.

| Previous run | Successful analyses | Category accuracy | Priority accuracy | Both labels correct | Average latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Local | 30/30 | 100% | 80% | 80% | Approximately 897 ms |
| Docker | 29/30 | 100% | 86.2% | 86.2% | Approximately 844 ms |

The earlier Docker run included one HTTP 503 failure; its accuracy denominator was 29 successful analyses.

The dataset is small, synthetic, and was used during prompt development. These results are not evidence of production-level accuracy or generalization to real service desk tickets.

## Testing

The automated suite currently has **114 passing pytest tests**. Tests use mocked API responses and clients to exercise application behavior without making live Gemini requests or consuming API quota.

Verified pytest runs:

| Environment | Result |
| --- | --- |
| Local | 114 passed in 1.27 seconds |
| Docker | 114 passed in 0.92 seconds |

Run tests locally:

```powershell
python -m pytest -q
```

Separate mocked development-script checks have also verified `gemini_demo.py` and `list_models.py`, including side-effect-free imports and API success and failure handling. These checks are separate from the pytest suite.

Runtime checks on December 3, 2026 confirmed:

- The rule-based application processed all four tickets and returned exit code 0.
- AI mode without credentials processed all four tickets using rule-based fallback and returned exit code 0; the original High priority was preserved in fallback.
- AI evaluation without credentials returned exit code 1.
- A live Gemini application test completed four successful AI analyses, with zero fallbacks, one disagreement with rule-based results, and exit code 0.
- The final live AI evaluation completed 30 analyses with zero failures and exit code 0; its metrics are shown above.

### Second-computer validation (December 3, 2026)

This validation was performed on a second Windows computer. The repository was cloned from `feature/ai-integration`. The Docker image built successfully in 32 seconds; no local Python environment or locally installed project dependencies were used. All application, test, and evaluation commands in this validation returned exit code 0.

- Rule-based mode processed all four tickets. AI mode without an API key used fallback for all four and preserved ticket 1001's original High priority.
- The live AI application completed three successful AI analyses and one successful rule-based fallback. The cause of the failed AI request was not established.
- All 114 automated tests passed in 1.73 seconds. Rule-based evaluation reproduced the existing accuracy results.
- A separate live AI evaluation with a five-second request delay returned:

  | Metric | Result |
  | --- | ---: |
  | Category accuracy | 30/30 (100%) |
  | Priority accuracy | 25/30 (83.3%) |
  | Exact-match accuracy | 25/30 (83.3%) |
  | High priority recall | 10/10 (100%) |
  | Medium priority recall | 5/10 (50%) |
  | Low priority recall | 10/10 (100%) |
  | AI coverage | 30/30 (100%) |
  | Failed AI analyses | 0 |
  | Average analysis latency | 2540.754 ms |

This was a separate run; its AI results do not replace the primary final evaluation above.

## Docker

Docker runs the application in a container without requiring Python, a virtual environment, or locally installed project dependencies. Rule-based Docker mode does not require an API key.

### Docker prerequisites

- For this Windows setup, use Linux containers with Docker Desktop's WSL 2 backend. WSL 2 is specific to the Windows configuration described here, not a universal Docker requirement.
- Ensure hardware virtualization is enabled.
- Check WSL availability in PowerShell:

  ```powershell
  wsl --status
  ```

- If WSL is not installed, open the Windows Start menu, search for PowerShell, right-click it, and select **Run as administrator**. Run:

  ```powershell
  wsl --install --no-distribution
  ```

- Restart Windows if required, then run `wsl --status` again to verify WSL.
- After completing the WSL prerequisites, install and start [Docker Desktop](https://www.docker.com/products/docker-desktop/) with the WSL 2 backend enabled.
- Verify Docker installation:

  ```powershell
  docker --version
  docker run --rm hello-world
  ```

Build the image:

```powershell
docker build -t ai-service-desk-assistant .
```

Before running a Docker AI command, follow the existing [Optional API key configuration](#optional-api-key-configuration) instructions. Pass `.env` at runtime with `--env-file .env`; creating or updating `.env` does not require rebuilding the Docker image.

Run the rule-based application, AI application, or evaluations:

```powershell
docker run --rm ai-service-desk-assistant
docker run --rm --env-file .env ai-service-desk-assistant python main.py --ai
docker run --rm ai-service-desk-assistant python evaluate.py
docker run --rm --env-file .env ai-service-desk-assistant python evaluate.py --ai --delay 5
```

Run the automated tests in the image:

```powershell
docker run --rm ai-service-desk-assistant python -m pytest -q
```

The image runs as a non-root user. Application logs are written inside the container; with `--rm`, the container and its local `app.log` are removed when it exits. Use an appropriately configured volume if logs need to persist.

The Docker image built successfully. Runtime checks confirmed that the application runs as `appuser` (UID 10001) and can write application logs under that user. They also confirmed that `/app/.env` was absent and no API key was available without runtime credential injection. Passing `--env-file .env` made the API key available to the process without copying the `.env` file into the container. These are runtime checks, not a complete image-layer security audit.

## Security and privacy

Current controls include:

- `.gitignore` excludes `.env` and other environment files except `.env.example`; `.dockerignore` excludes environment files from the build context. The application reads the key at runtime from the environment or local `.env`.
- The Docker image runs as a non-root user.
- Ticket inputs and AI responses are validated.
- API failures are logged using a safe HTTP status code or exception type, rather than raw exception details.
- API credentials are stripped of leading and trailing whitespace; whitespace-only values are treated as missing. Expected dotenv errors, including `ValueError`, are handled with logging limited to the exception type.
- All three Gemini clients explicitly set the official Gemini Developer API endpoint (`https://generativelanguage.googleapis.com/`), preventing an inherited `GOOGLE_GEMINI_BASE_URL` from redirecting requests. The configured request timeout remains 10,000 milliseconds.

Previously performed security checks are historical results, not guarantees of current security:

- Gitleaks detected no secrets in the locally scanned Git history.
- `pip-audit` detected no known vulnerabilities in the dependency resolution scanned at that time.
- A previous Trivy image scan reduced High-severity findings from 59 to 54 and reported zero Critical findings. The remaining findings were not fully resolved; the image should not be considered vulnerability-free.

Do not use confidential, personal, or real customer ticket data without appropriate authorization and privacy controls. Ticket text may contain prompt injection attempts; treat AI output as untrusted and require human review before acting on recommendations.

## Limitations and future work

- The evaluation set is small and synthetic, and rule-based keyword matching is limited.
- Priority labels can be subjective and may vary between reviewers.
- AI output can vary; Gemini availability, rate limits, and request delays affect use.
- There is no production deployment or production validation.
- Token usage and API cost tracking are not implemented.
- Direct Python dependencies are pinned, but transitive dependencies are not fully locked. The Docker base image uses a mutable tag and system packages are not locked, so builds may not be fully reproducible.
- Retrieval-Augmented Generation (RAG), AI agents, and cloud deployment are possible future improvements; they are not implemented features.
