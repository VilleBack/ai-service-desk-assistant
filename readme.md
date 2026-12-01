# AI Service Desk Assistant

A Python-based portfolio project that processes IT service desk tickets and compares two approaches to ticket classification and prioritization:

- Traditional rule-based analysis
- Generative AI analysis using Google Gemini

The project demonstrates how deterministic rules and a generative AI model handle the same fictional tickets.

## Features

- Rule-based category and priority analysis
- Google Gemini AI integration using `gemini-3.5-flash-lite`
- Automatic rule-based fallback when the API key is missing or AI analysis fails
- Input ticket validation and AI response validation
- Recommended support actions: rule-based mode uses the original ticket priority, while AI-assisted mode uses the final suggested priority
- Logging and priority mismatch detection
- Ticket counts, mismatch metrics and AI analysis metrics
- Rule-based and AI evaluation against manually reviewed labels

## Architecture

- `main.py` loads `tickets.json`, validates tickets, runs rule-based or AI-assisted analysis, prints results, and writes application logs to `app.log`.
- `ai_service.py` loads the API key, sends a structured ticket analysis request to Gemini, and validates the returned category and priority.
- `evaluate.py` loads `evaluation_tickets.json`, evaluates rule-based predictions, optionally evaluates Gemini predictions, and supports an adjustable delay between AI requests.
- `tickets.json` contains the ticket records used by the normal application.
- `evaluation_tickets.json` contains 30 fictional tickets with manually reviewed category and priority labels.
- `test_main.py`, `test_ai_service.py`, and `test_evaluate.py` contain the pytest unit tests. API calls are mocked, so unit tests do not require a real API key or external request.

## Technologies

- Python 3.13
- Google Gemini API
- Google Gen AI SDK
- python-dotenv
- pytest
- Docker
- Git
- GitHub

## Local Installation

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Optional API key configuration

An API key is optional for rule-based mode and unit tests. To use Gemini AI, create `.env` from the example only if the file does not already exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Open `.env` and replace `your_api_key_here` with a valid Gemini API key:

```text
GEMINI_API_KEY=your_api_key_here
```

Without an API key, AI mode reports that AI analysis is unavailable and falls back to rule-based category and priority values.

## Usage

Run rule-based mode:

```powershell
python main.py
```

Run AI-assisted mode:

```powershell
python main.py --ai
```

Run rule-based evaluation:

```powershell
python evaluate.py
```

Run both rule-based and AI evaluation with a five-second delay between AI requests:

```powershell
python evaluate.py --ai --delay 5
```

## Docker

Build the Docker image:

```powershell
docker build -t ai-service-desk-assistant .
```

Run rule-based mode:

```powershell
docker run --rm ai-service-desk-assistant
```

Run AI mode using the local `.env` file:

```powershell
docker run --rm --env-file .env ai-service-desk-assistant python main.py --ai
```

Run rule-based evaluation:

```powershell
docker run --rm ai-service-desk-assistant python evaluate.py
```

Run both rule-based and AI evaluation with a five-second delay:

```powershell
docker run --rm --env-file .env ai-service-desk-assistant python evaluate.py --ai --delay 5
```

Run unit tests inside the container:

```powershell
docker run --rm ai-service-desk-assistant python -m pytest -v
```

Because the container is run with `--rm`, `app.log` is not persisted after the container is removed.

## Evaluation Results

The evaluation dataset contains 30 fictional tickets that were manually reviewed during development.

| Metric | Rule-based | Gemini AI (local) | Gemini AI (Docker) |
| --- | ---: | ---: | ---: |
| Successful analyses | 30/30 | 30/30 | 29/30 |
| Category accuracy | 46.7% | 100% | 100% |
| Priority accuracy | 36.7% | 80% | 86.2% |
| Both category and priority correct | 16.7% | 80% | 86.2% |
| Average analysis latency | 0.002 ms | Approximately 897 ms | Approximately 844 ms |

The Docker AI evaluation produced one HTTP 503 failure, so Gemini AI accuracy for Docker is calculated using the 29 successful requests as the denominator. The local AI accuracy uses all 30 successful requests. AI accuracy results may vary between runs because external API behaviour and model responses can change.

Average analysis latency excludes the configured delay between AI requests. The dataset is small, synthetic and was used during prompt development. These observed results do not demonstrate general or production accuracy.

## Testing

The project contains 93 automated pytest tests. All 93 tests passed both locally and inside Docker.

Run the local unit tests:

```powershell
python -m pytest -v
```

External Gemini API calls are mocked in unit tests, so tests cover application behaviour without sending real API requests or requiring an API key.

## Security

- Gemini API keys are read from environment variables and the local `.env` file.
- `.gitignore` excludes virtual environments, caches, log files and environment files.
- `.env.example` provides a safe template for local configuration.
- `.dockerignore` excludes local and sensitive files from Docker build contexts.
- The Docker image runs as a dedicated non-root user.
- Ticket data and Gemini JSON responses are validated before use.
- API errors are logged using a status code or exception type, without raw API error details.

This project has not undergone a complete security audit.

## Limitations and Future Improvements

- The evaluation dataset is small and synthetic.
- Priority labels can be subjective and may vary between reviewers.
- AI responses can vary between runs and are not guaranteed to be deterministic.
- The application depends on an external API and can be affected by outages or rate limits.
- Token usage and cost tracking are not currently implemented.
- Future versions could explore AI agents and tool use.
- Retrieval-Augmented Generation (RAG) could improve responses by supplying relevant internal documentation.
- AWS deployment is outside the current project scope.

## Project Status

This is a functional portfolio prototype under development. It is not production-ready.

All tickets in the project are fictional.
