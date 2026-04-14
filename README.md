# Multi-Agent Comedy Club Sandbox

Headless backend implementation of the Multi-Agent Comedy Club paper sandbox. The project runs the paired `discussion` and `baseline` conditions without a frontend.

## What It Implements

- Fixed N=35 roster: 5 performers, 3 critics, 26 audience members, and 1 host.
- Fixed persona text is bundled in `data/personas.json` and injected into every prompt at startup.
- Fixed performer order: `Emma`, `Max`, `Alice`, `Leo`, `Richard`.
- Fixed topic list is bundled in `data/fixed_topics.json` and reused across both experimental conditions.
- One monologue per performer per round, with no within-round revision.
- `baseline` condition: topic release plus performer monologues only.
- `discussion` condition: topic release, performer monologues, critic reviews, audience posts, free dialogue, and social-memory writeback.
- Free-dialogue stopping rule: 150 admitted dialogue events or 15 consecutive silent steps.
- Paper-style event log fields including `type`, `round`, `timestamp`, `author`, `content`, `mentions`, `replyTo`, `replyToThreadId`, `thread_id`, and `parent_id`.
- Appendix-style thread assignment: explicit `replyToThreadId`, then latest event from `replyTo`, then a new UUID.
- Bounded context with role anchors, short-term thread/global buffer, and retrieved cross-round memory.
- Social memory uses an embedding-backed SQLite vector store ranked by similarity, importance, and recency.

## Requirements

```bash
pip install -r requirements.txt
```

Set these environment variables for real model runs:

```bash
AZURE_OPENAI_ENDPOINT=...
AZURE_OPENAI_KEY=...
AZURE_OPENAI_DEPLOYMENT=...
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=...
```

Optional:

```bash
TOTAL_ROUNDS=50
SIMULATION_CONDITION=discussion
ENABLE_SQLITE_HISTORY=0
FIXED_PERSONA_PATH=data/personas.json
FIXED_TOPIC_LIST_PATH=data/fixed_topics.json
COMMUNITY_MEMORY_DB_PATH=data/community_memory.sqlite
```

SQLite history is disabled by default. The active community memory is stored in the configured SQLite vector store and cleared at the start of each run.

Discussion runs require embeddings. The code does not fall back to lexical similarity when the embedding deployment is missing.

## Run The API

```bash
python app.py
```

The server starts at:

```text
http://localhost:5000
```

The root route returns API metadata. There is no frontend.

## Start A Simulation

```bash
curl -X POST http://localhost:5000/api/simulation/start ^
  -H "Content-Type: application/json" ^
  -d "{\"condition\":\"discussion\",\"total_rounds\":1}"
```

Useful endpoints:

- `GET /api/simulation/status`
- `GET /api/events`
- `GET /api/rounds`
- `GET /api/stats`
- `GET /api/stream`

## Run The Paired Paper Experiment

```bash
python scripts/run_paper_experiment.py --rounds 50 --output-dir data/exports/paper_run
```

The script writes:

- `discussion.json`
- `baseline.json`
- `paired_outputs.json`
- `manifest.json`

## Audit Discussion Failures

```bash
python scripts/audit_discussion_failures.py data/exports/paper_run/discussion.json --output data/exports/paper_run/audit.json
```
