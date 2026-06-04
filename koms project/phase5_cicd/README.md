# Phase 5 — Testing & CI/CD
**AgriMarket Recommendation Feature**
Author: AJEICHEK ABEL NISSI | CT23A010

## What this phase builds

The automation layer that takes code from a developer's machine to the
production server safely and repeatably. Every push to `main` triggers
a full test run, Docker build, and rolling deployment — with automatic
rollback if anything fails.

## File structure

```
phase5_cicd/
├── .github/
│   └── workflows/
│       └── ci-cd.yml               # GitHub Actions — 4 jobs: lint, test, build, deploy
├── Jenkinsfile                      # Jenkins — pull images, deploy, smoke test, rollback
├── docker-compose.yml               # All services: DB, tracker, API, nginx
├── nginx.conf                       # Reverse proxy config
├── .env.example                     # Template — copy to .env and fill in values
├── scripts/
│   └── deploy.sh                    # One-command manual deployment
└── tests/
    ├── integration/
    │   └── test_api_integration.py  # 22 live HTTP tests against running API
    └── uat/
        └── UAT_checklist.md         # 5-user acceptance testing script
```

## CI/CD pipeline overview

```
git push → GitHub Actions                Jenkins (on production server)
              ↓                               ↓
          [lint]                         Pull new Docker images
              ↓                               ↓
          [test]                         Rolling restart (zero downtime)
            ├─ Phase 1 unit tests             ↓
            ├─ Phase 2 model tests        Smoke test /health endpoints
            ├─ Phase 3 unit tests             ↓
            ├─ Phase 3 integration tests  Tag :stable on success
            └─ Phase 4 widget tests       Rollback to :stable on failure
              ↓
          [build Docker images]
              ↓
          [trigger Jenkins via webhook]
```

## Getting started

### Step 1: GitHub repository secrets

Add these in GitHub → Settings → Secrets → Actions:

| Secret | Description |
|--------|-------------|
| `DOCKER_USERNAME` | Docker Hub username |
| `DOCKER_PASSWORD` | Docker Hub password / token |
| `JENKINS_URL` | Your Jenkins server URL (e.g. `http://your-server:8080`) |
| `JENKINS_USER` | Jenkins username |
| `JENKINS_TOKEN` | Jenkins API token |
| `SLACK_WEBHOOK_URL` | Slack incoming webhook URL (optional) |

### Step 2: Jenkins setup

1. Install Jenkins on your server (or use an existing instance)
2. Install plugins: **Pipeline**, **Docker Pipeline**, **Git**
3. Create a new Pipeline job named `agrimarket-deploy`
4. Point it to this repository's `Jenkinsfile`
5. Add the Jenkins credentials listed in the Jenkinsfile comments
6. Enable "Build with Parameters" (TRACKER_TAG, API_TAG, GIT_SHA, DEPLOYER)

### Step 3: First deployment

```bash
# On your production server, copy and fill in the env file:
cp .env.example phase5_cicd/.env
nano phase5_cicd/.env

# Then deploy manually for the first time:
./phase5_cicd/scripts/deploy.sh

# Verify everything is running:
curl http://localhost:5001/health
curl http://localhost:5002/health
curl "http://localhost:5002/api/v1/recommendations?session_id=test&top_k=3"
```

After the first manual deploy, all subsequent deployments happen automatically on `git push`.

## Test strategy

### Test pyramid

```
          /\
         /  \   UAT (5 users, manual)
        /----\
       /      \  Integration (22 tests, live HTTP)
      /--------\
     /          \ Unit (60+ tests, mocked, fast)
    /____________\
```

| Layer | Tool | Count | Speed |
|-------|------|-------|-------|
| Unit — Phase 1 | pytest | 10 tests | ~2s |
| Unit — Phase 2 | pytest | 12 tests | ~3s |
| Unit — Phase 3 | pytest | 24 tests | ~2s |
| Unit — Phase 4 | Jest/Node | 27 tests | ~1s |
| Integration | pytest + requests | 22 tests | ~15s |
| UAT | Manual checklist | 28 checks | ~30 min |

### Running tests locally (all phases)

```bash
# Run all unit tests
cd phase1_tracking && pytest tests/ -v && cd ..
cd phase2_model    && pytest tests/ -v && cd ..
cd phase3_api      && pytest tests/ -v && cd ..
cd phase4_widget   && npm test         && cd ..

# Run integration tests (requires Phase 3 server to be running)
cd phase3_api && python app.py &
cd phase5_cicd && pytest tests/integration/ -v --api-url=http://localhost:5002
kill %1
```

## Rollback procedure

If a deployment breaks production:

```bash
# Automatic rollback (happens in Jenkins post{failure} block)
# Or manually:
cd phase5_cicd
TRACKER_TAG=stable API_TAG=stable docker-compose up -d

# Verify rollback:
curl http://localhost:5002/health
```

The `:stable` tag always points to the last known-good deployment.

## Docker services

| Service | Port | Image |
|---------|------|-------|
| MySQL database | 3306 (internal) | mysql:8.0 |
| Phase 1 tracker | 5001 | agrimarket-tracker:latest |
| Phase 3 API | 5002 | agrimarket-api:latest |
| Nginx reverse proxy | 80 | nginx:alpine |
