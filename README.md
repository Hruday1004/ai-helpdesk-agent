<p align="center">
  <img src="docs/images/hero-banner.jpg" alt="AI Help Desk Agent Hero Banner" width="100%" />
</p>

<h1 align="center">AI Help Desk Agent</h1>

<p align="center">
  <strong>Enterprise-Ready RAG-Based IT Support, Automated Ticket Triage, Secure Auth &amp; Interactive 3D Bee Chatbot</strong>
</p>

<p align="center">
  <a href="https://ai-helpdesk-agent-oqie.onrender.com">
    <img src="https://img.shields.io/badge/Live%20Demo-Render%20Cloud-46E3B7?style=for-the-badge&logo=render&logoColor=0f172a" alt="Live Demo" />
  </a>
  <a href="https://ai-helpdesk-agent-oqie.onrender.com/docs">
    <img src="https://img.shields.io/badge/API%20Docs-Swagger%20UI-85EA2D?style=for-the-badge&logo=swagger&logoColor=0f172a" alt="Swagger Docs" />
  </a>
  <a href="https://ai-helpdesk-agent-oqie.onrender.com/login">
    <img src="https://img.shields.io/badge/Auth-Sign%20In%20%2F%20Sign%20Up-2563EB?style=for-the-badge" alt="Sign In / Sign Up" />
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Scikit--learn-TF--IDF%20RAG-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white" alt="Scikit-learn" />
  <img src="https://img.shields.io/badge/SQLite-WAL%20Mode-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite" />
  <img src="https://img.shields.io/badge/Anthropic-Claude%20Optional-191919?style=for-the-badge" alt="Anthropic Claude" />
  <img src="https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
  <img src="https://img.shields.io/badge/Tests-21%20Passed-059669?style=for-the-badge&logo=pytest&logoColor=white" alt="Tests" />
</p>

<p align="center">
  <a href="#-key-features">Features</a> •
  <a href="#-product-preview">Preview</a> •
  <a href="#-system-architecture">Architecture</a> •
  <a href="#-quick-start-local">Quick Start</a> •
  <a href="#-api-reference">API Reference</a> •
  <a href="#-security--password-storage">Security</a> •
  <a href="#-docker-deployment">Docker</a> •
  <a href="#-automated-testing">Testing</a>
</p>

---

## 📌 Overview

**AI Help Desk Agent** is a complete, production-structured IT support automation platform designed for both immediate real-world use and future enterprise scalability.

Instead of forcing users to wait in ticket queues for common issues, the platform:
1. **Answers IT & customer questions instantly** using a **Retrieval-Augmented Generation (RAG)** Knowledge Base powered by Scikit-learn (`TF-IDF` + cosine similarity + clean paragraph/word-boundary chunking).
2. **Runs 100% free offline OR with Anthropic Claude** — if `ANTHROPIC_API_KEY` is provided, responses are synthesized by Claude with inline citations (`[Source: KB-XXX]`); if unset or unavailable, the system seamlessly falls back to a deterministic extractive RAG synthesizer with zero downtime.
3. **Automatically triages, categorizes, prioritizes, and escalates tickets** using an explainable rule-based engine with SLA targets (`1h / 4h / 24h / 72h`).
4. **Delivers a delightful customer experience** through **Buzzy**, a floating **3D animated Bee Support Chatbot** that flies in a smooth figure-8 loop with golden sparkles when touched/hovered, guides users with quick-reply buttons, looks up live tickets, and creates/escalates tickets directly from conversation context.
5. **Includes full user authentication** with standalone **Sign In / Sign Up** pages (`/login`, `/signup`), salted `scrypt` password hashing in SQLite, and HS256 JWT sessions.

---

## ✨ Key Features

<p align="center">
  <img src="docs/images/features-overview.jpg" alt="Core Platform Features" width="100%" />
</p>

| Pillar | Capabilities |
| :--- | :--- |
| **🔍 RAG Knowledge Base** | Paragraph/word-boundary chunking, Scikit-learn TF-IDF (unigrams + bigrams, sublinear TF), tag-overlap boosting, live index rebuild on KB CRUD, pluggable `BaseRetriever` interface for future vector DBs. |
| **⚡ Smart Triage & SLA** | Deterministic rule-based classification across 9 IT categories, P1–P4 priority scoring, SLA deadline calculation, team routing, auto-escalation, and auditable `triage_reasons`. |
| **🐝 Buzzy 3D Bee Chatbot** | Pure CSS/SVG 3D sculpted bee with flapping iridescent wings, hover/touch figure-8 flight physics, golden sparkle trail, persistent multi-turn SQLite chat sessions, quick-reply guidance, live ticket lookup, and auto-escalation. |
| **🔐 Secure Authentication** | Dedicated `/login` and `/signup` pages, username-or-email login, salted `scrypt` password hashing (never plain text!), HS256 JWT tokens, and automatic user pre-fill across forms and chat. |
| **📊 Operations Dashboard** | Zero-build modern SaaS UI with **AI Support Desk**, **Ticket Queue** (filters, drawer, comments, escalation, audit trail), **Knowledge Base Manager & RAG Tester**, and **Analytics & SLA** bar charts. |
| **🐳 Docker & API Ready** | Multi-stage non-root `Dockerfile`, `docker-compose.yml` with persistent volume, optional `X-API-Key` protection, health/readiness probes, and auto-generated Swagger (`/docs`) & ReDoc (`/redoc`). |

---

## 🖥 Product Preview

<p align="center">
  <img src="docs/images/product-showcase.jpg" alt="AI Help Desk Agent Dashboard and Buzzy 3D Bee Chatbot" width="100%" />
</p>

> *Illustrative showcase of the IT Help Desk dashboard and **Buzzy**, the interactive 3D flying bee support assistant.*

### Built-In Web Pages
| Route | Live URL | Description |
| :--- | :--- | :--- |
| `/` | [Open Dashboard](https://ai-helpdesk-agent-oqie.onrender.com/) | Main Operations Dashboard (**AI Support Desk**, **Ticket Queue**, **Knowledge Base**, **Analytics & SLA**) + **3D Bee Chatbot** |
| `/login` | [Open Sign In](https://ai-helpdesk-agent-oqie.onrender.com/login) | Dedicated Sign In page (supports username or email) |
| `/signup` | [Open Sign Up](https://ai-helpdesk-agent-oqie.onrender.com/signup) | Dedicated Sign Up page with password visibility toggle & validation |
| `/docs` | [Open Swagger UI](https://ai-helpdesk-agent-oqie.onrender.com/docs) | Interactive OpenAPI / Swagger UI to inspect and test every endpoint live |
| `/redoc` | [Open ReDoc](https://ai-helpdesk-agent-oqie.onrender.com/redoc) | Clean API reference documentation |

---

## 🏗 System Architecture

<p align="center">
  <img src="docs/images/architecture-diagram.jpg" alt="AI Help Desk Agent System Architecture" width="100%" />
</p>

### Clean Modular Design (Built for Future Growth)
Every major dependency sits behind a clear abstraction so the system can evolve without rewriting business logic:
- **Retrieval Layer (`app/services/rag_engine.py`)** → `BaseRetriever` interface lets you swap TF-IDF for `pgvector`, `Qdrant`, or `Chroma` dense embeddings seamlessly.
- **LLM Layer (`app/services/llm_provider.py`)** → `LLMProvider` interface supports `AnthropicProvider` (Claude) and `ExtractiveRAGProvider` (offline fallback), ready for OpenAI, Gemini, or local vLLM.
- **Repository Layer (`app/repositories/`)** → `TicketRepository`, `KBRepository`, `ChatRepository`, and `UserRepository` isolate all SQL queries so SQLite can later be replaced by PostgreSQL + SQLAlchemy/Alembic.

---

## 🧠 Rule-Based Triage & Escalation Matrix

Every incoming ticket or chat issue is automatically analyzed for **category**, **priority**, **SLA deadline**, **routing team**, and **escalation**:

| Priority | SLA Target | Trigger Examples | Auto-Escalate |
| :--- | :---: | :--- | :---: |
| **P1 — Critical** | **1 hour** | Phishing credential exposure, ransomware, malware, data breach, production/database outage, Sev1, swollen battery hazard | ✅ Yes |
| **P2 — High** | **4 hours** | MFA lockout / new phone reset, VPN outage blocking work, user locked out, multi-team impact, BSOD, urgent deadlines | ✅ Security / MFA / Low-confidence high-priority |
| **P3 — Medium** | **24 hours** | Standard single-user software/hardware issue or performance glitch with a workaround | ❌ No (manual available) |
| **P4 — Low** | **72 hours** | How-to inquiries, policy questions, standard license or peripheral requests | ❌ No |

**Supported Categories & Default Routing Teams:**
- `security` → Security Operations (SecOps)
- `cloud_devops` → Infrastructure & SRE
- `network` → Network & Connectivity
- `access_identity` → Identity & Access Management
- `email_collab` → Messaging & Collaboration
- `hardware` → Endpoint & Hardware Logistics
- `software` → Service Desk Tier 2
- `onboarding` → People IT & Onboarding
- `general` → Service Desk Tier 1

---

## 🐝 Buzzy — The 3D Flying Bee Chatbot

Buzzy isn't just a static chat bubble — it is handcrafted in pure SVG/CSS 3D and vanilla JavaScript (zero external CDN dependencies):
- **3D Visuals**: Glossy honey-gold & obsidian stripes, specular glass highlights, blinking eyes, wiggling antennae, glowing honey halo, and 4 rapidly flapping translucent iridescent wings.
- **Mesmerizing Flight Physics**: Hovering or touching the bee accelerates its wings into a blur and launches it along a smooth **figure-8 loop**, banking and pitching in 3D along its velocity vector with a **shrinking ground shadow** and a **golden sparkle pollen trail**.
- **Click Interaction**: Clicking the bee triggers a **360° joyful loop with a golden sparkle burst** and opens the multi-turn support chat window.
- **Smart Capabilities**:
  - Friendly greetings & interactive help menu
  - Multi-turn RAG troubleshooting with inline `[Source: KB-XXX]` badges
  - Remembers the user's previous issue so clicking **"Didn't work — Create ticket"** automatically opens a triaged ticket
  - Auto-escalates critical/phishing incidents right inside the chat
  - Live ticket status lookup (type `"Check my tickets"` or paste an ID like `INC-20261225-XXXXXX`)
  - Respects `prefers-reduced-motion` accessibility settings and adapts responsively on mobile/narrow screens

---

## 🔐 Security & Password Storage

- **Where credentials live**: SQLite database (`data/helpdesk.db`), inside the `users` table (`id`, `full_name`, `username`, `email`, `password_hash`, `role`, `is_active`, `created_at`, `last_login_at`).
- **Password Protection**: Plain-text passwords are **never stored**. Every password is hashed with Python's memory-hard **`hashlib.scrypt`** (`N=16384, r=8, p=1`) using a unique 16-byte random salt per user (`scrypt$<salt_b64>$<hash_b64>`) and verified via constant-time `hmac.compare_digest`.
- **Sessions**: Signed **HS256 JWT tokens** (`PyJWT`) issued on `/login` and `/signup`, valid for `JWT_EXPIRE_MINUTES` (default 24 hours).
- **Optional API Key Protection**: Set `API_KEY` in `.env` to enforce `X-API-Key` on backend `/api/v1/*` routes for server-to-server deployments. *(Keep `API_KEY=""` when using the browser dashboard directly.)*
- **Git & Docker Hygiene**: `.env` and `data/*.db` are strictly ignored in `.gitignore` and `.dockerignore` so secrets and local databases are never committed.

---

## 🚀 Quick Start (Local)

### 1. Clone the repository
```bash
git clone https://github.com/Hruday1004/ai-helpdesk-agent.git
cd ai-helpdesk-agent
```

### 2. Create a virtual environment & install dependencies
```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements-dev.txt
```

### 3. Configure environment variables
```bash
# Windows (PowerShell):
Copy-Item .env.example .env
# macOS / Linux:
cp .env.example .env
```
Update `JWT_SECRET_KEY` in `.env` to a long random string (generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`).
Optionally add `ANTHROPIC_API_KEY` to enable Claude LLM synthesis (leave blank for free offline RAG mode).

### 4. (Optional) Seed sample demo tickets
```bash
python scripts/seed_demo_data.py
```

### 5. Run the application
```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Now visit:
- **Dashboard & 3D Bee Chatbot**: `http://127.0.0.1:8000/`
- **Sign In / Sign Up**: `http://127.0.0.1:8000/login` & `http://127.0.0.1:8000/signup`
- **Swagger API Docs**: `http://127.0.0.1:8000/docs`

---

## 🐳 Docker Deployment

A multi-stage, non-root `Dockerfile` and `docker-compose.yml` with persistent SQLite volume storage and automated healthchecks are included:

```bash
# Build and start in background
docker compose up --build -d

# Check container status & health
docker compose ps

# Follow logs
docker compose logs -f helpdesk-agent

# Stop container (data persists in Docker volume)
docker compose down
```

### One-Click Cloud Deployment (Render / Railway)

This repo includes [`render.yaml`](render.yaml), [`railway.json`](railway.json), and [`Procfile`](Procfile), and the `Dockerfile` automatically binds to the platform's `$PORT`:

- **Render (Free tier)**: Push this repo to GitHub → sign in at [render.com](https://render.com) → **New + → Blueprint** → select `ai-helpdesk-agent` → click **Apply**. Render automatically builds the Docker container, generates a secure `JWT_SECRET_KEY`, and gives you a live HTTPS URL.
- **Railway**: Push to GitHub → [railway.app](https://railway.app) → **New Project → Deploy from GitHub repo** → add `JWT_SECRET_KEY` in **Variables**.

> **Note on SQLite on Free Cloud Tiers:** Render's free tier uses ephemeral storage (tickets/users reset when the container sleeps/redeploys). For permanent cloud persistence, attach a persistent disk on `/app/data` or swap to PostgreSQL.

---

## 📡 API Reference

All REST endpoints are versioned under `/api/v1`.

### Health & Readiness
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service liveness check, version, and active LLM mode |
| `GET` | `/api/v1/ready` | Readiness probe verifying SQLite connection & RAG index counts |

### Authentication
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/auth/signup` | Register a new user (stores salted `scrypt` password hash) |
| `POST` | `/api/v1/auth/login` | Sign in with username or email; returns JWT token |
| `GET` | `/api/v1/auth/me` | Fetch current authenticated user (`Authorization: Bearer <token>`) |
| `POST` | `/api/v1/auth/logout` | Sign out endpoint |

### AI Support Agent & Chatbot
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/ask` | Single-turn RAG Q&A, explainable triage, & optional auto-ticket |
| `POST` | `/api/v1/chat/message` | Multi-turn chatbot (guidance menu, RAG Q&A, ticket lookup & creation) |
| `GET` | `/api/v1/chat/sessions` | List recent chat sessions |
| `GET` | `/api/v1/chat/sessions/{id}` | Retrieve full conversation history |
| `DELETE` | `/api/v1/chat/sessions/{id}` | Delete a chat session |

### Ticket Management
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/tickets` | List/filter/search tickets (`status`, `priority`, `category`, `is_escalated`, `search`) |
| `POST` | `/api/v1/tickets` | Create a ticket with automatic rule-based triage & SLA |
| `GET` | `/api/v1/tickets/{id}` | Get ticket detail, comments, and immutable audit timeline |
| `PATCH` | `/api/v1/tickets/{id}` | Update status, priority, category, assignee, or resolution notes |
| `POST` | `/api/v1/tickets/{id}/escalate` | Escalate a ticket to a specialist team with reason |
| `POST` | `/api/v1/tickets/{id}/comments` | Add user, agent, or AI comment |
| `DELETE` | `/api/v1/tickets/{id}` | Delete a ticket |
| `GET` | `/api/v1/tickets/stats/summary` | Dashboard KPIs & distributions (status, priority, category, overdue SLA) |

### Knowledge Base & RAG
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/kb` | List or filter knowledge base articles |
| `POST` | `/api/v1/kb` | Create article & live-reindex RAG |
| `GET` | `/api/v1/kb/{id}` | Fetch a single KB article |
| `PUT` | `/api/v1/kb/{id}` | Update article & live-reindex RAG |
| `DELETE` | `/api/v1/kb/{id}` | Delete article & live-reindex RAG |
| `POST` | `/api/v1/kb/search` | Inspect raw TF-IDF similarity scores & retrieved chunks |
| `POST` | `/api/v1/kb/reindex` | Force a manual RAG index rebuild |

---

## ⚙️ Configuration (`.env`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `DATABASE_PATH` | `./data/helpdesk.db` | SQLite database file path |
| `SEED_KB_ON_STARTUP` | `true` | Auto-seed 15 IT guides on first run |
| `RAG_TOP_K` | `4` | Max KB chunks retrieved per query |
| `RAG_CONFIDENCE_THRESHOLD` | `0.18` | Below this score triggers auto-ticket / low-confidence warning |
| `RAG_CHUNK_SIZE` | `1400` | Max characters per chunk (snaps cleanly on paragraph/word boundaries) |
| `ANTHROPIC_API_KEY` | `""` | Optional Claude API key (blank = free offline extractive RAG) |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-20250514` | Claude model used when API key is configured |
| `JWT_SECRET_KEY` | *(generate random)* | Secret key used to sign login JWT tokens |
| `JWT_EXPIRE_MINUTES` | `1440` | JWT token lifetime (default 24 hours) |
| `API_KEY` | `""` | Optional `X-API-Key` guard for headless/production APIs |

---

## ✅ Automated Testing

Run the full test suite against isolated temporary SQLite databases:

```bash
python -m pytest -v
```

**21 Automated Tests (all passing):**
- Health & readiness probes (DB + RAG index verification)
- TF-IDF RAG search relevance & live reindexing on KB CRUD
- Confident Q&A vs. low-confidence auto-ticketing vs. forced ticket creation
- Security phishing, MFA lockout, and production outage escalation rules
- Ticket full CRUD lifecycle, comments, manual escalation, filtering, analytics & audit trail
- Optional `X-API-Key` protection enforcement
- Graceful Anthropic Claude fallback on API failure
- Dashboard HTML serving & Buzzy chatbot multi-turn guidance, ticket creation from context, ticket lookup, session persistence & urgent auto-escalation
- User signup password hashing (`scrypt$...`, never plaintext), duplicate prevention, username/email login, JWT `/me` endpoint, and `/auth` `/login` `/signup` pages

---

## 📂 Project Structure

```text
ai-helpdesk-agent/
├── app/
│   ├── api/
│   │   ├── ask.py              # POST /api/v1/ask
│   │   ├── auth.py             # Signup, login, /me, logout
│   │   ├── chat.py             # Multi-turn chatbot endpoints
│   │   ├── deps.py             # Dependency injection & API key check
│   │   ├── health.py           # Liveness & readiness probes
│   │   ├── knowledge_base.py   # KB CRUD, search, live reindex
│   │   └── tickets.py          # Ticket CRUD, comments, escalation, stats
│   ├── data/
│   │   └── seed_kb.json        # 15 curated IT support knowledge base guides
│   ├── models/
│   │   └── schemas.py          # Strict Pydantic v2 schemas & enums
│   ├── repositories/
│   │   ├── chat_repo.py        # Chat sessions & message history
│   │   ├── kb_repo.py          # Knowledge base persistence
│   │   ├── ticket_repo.py      # Tickets, comments, events & analytics
│   │   └── user_repo.py        # Users & hashed password storage
│   ├── services/
│   │   ├── auth_service.py     # Salted scrypt hashing & JWT tokens
│   │   ├── chatbot_service.py  # Buzzy conversational guidance orchestrator
│   │   ├── llm_provider.py     # Anthropic Claude + offline extractive fallback
│   │   ├── rag_engine.py       # TF-IDF RAG engine & clean boundary chunker
│   │   ├── support_agent.py    # End-to-end RAG + triage + auto-ticketing
│   │   └── triage_service.py   # Rule-based category, P1-P4, SLA & escalation
│   ├── static/
│   │   ├── auth.html           # Sign In / Sign Up UI
│   │   └── index.html          # Operations Dashboard + 3D Flying Bee Chatbot
│   ├── config.py               # Environment-driven Pydantic Settings
│   ├── database.py             # SQLite WAL connection & schema bootstrap
│   └── main.py                 # FastAPI app factory & lifespan wiring
├── docs/
│   └── images/                 # README banner, architecture & product visuals
├── scripts/
│   └── seed_demo_data.py       # Optional sample ticket generator
├── tests/
│   ├── conftest.py             # Isolated temp DB fixtures
│   └── test_helpdesk.py        # 21 automated pytest tests
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile                  # Multi-stage non-root production build
├── docker-compose.yml          # Persistent SQLite volume & healthcheck
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

---

## 🗺 Future Roadmap

- [ ] **Role-Based Access Control (RBAC)** — Separate `user` (own tickets only) vs. `agent` / `admin` views & protected routes
- [ ] **Hybrid Vector Search** — Add dense embeddings (`pgvector` / `Qdrant` / `Chroma`) implementing `BaseRetriever`
- [ ] **PostgreSQL Migration** — SQLAlchemy + Alembic migrations for multi-replica horizontal scaling
- [ ] **Omnichannel Webhooks** — Direct Slack, Microsoft Teams, and inbound email-to-ticket ingestion
- [ ] **AI Feedback Loop** — Thumbs-up/down ratings on answers to track KB deflection rate and identify documentation gaps

---

## 📄 License

This project is open for educational, portfolio, and internal IT automation use. Add your preferred license (e.g., MIT) before publishing publicly.

<p align="center">
  <sub>Built with ❤️ using Python, FastAPI, Scikit-learn, SQLite, optional Anthropic Claude &amp; Docker.</sub>
</p>
