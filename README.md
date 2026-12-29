# Faultline

Faultline answers engineering questions from a company's own documents: runbooks, postmortems, API specs and architecture notes. It finds the evidence, connects related incidents and services, and cites the source of every claim.

> "Our payment service returns HTTP 200, but saved-card payments are failing. Have we seen this before?"

The hard part is not calling a language model. It is loading thousands of documents for many companies while workers crash, messages arrive twice and the embedding model falls behind. Faultline is built to keep working through all of that, and to prove it with tests.

**Everything runs on one machine.** There is no cloud account, API key or paid service.

## Status

Faultline is under construction. This table shows what exists today.

| Step | What it adds | State |
|---|---|---|
| 1. Load documents | Upload, outbox, extract, chunk, embed, index | In progress |
| 2. Answer questions | Hybrid search, reranking, answers with citations | Planned |
| 3. Prove reliability | Crash, duplicate and load tests; fairness between tenants | Planned |
| 4. Connect the dots | Service and incident graph in Neo4j | Planned |
| 5. Investigate | LangGraph agent with saved state and human approval | Planned |

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```
docker compose up --detach --wait
uv sync
uv run alembic upgrade head
uv run faultline create-company "Acme"
uv run uvicorn faultline.main:create_app --factory --reload
```

`create-company` shows the company's API key once, so save it. Open http://localhost:8000/docs, choose **Authorize** and paste the key. RabbitMQ is at http://localhost:15672 (user and password: `faultline`).

The first command starts PostgreSQL, RabbitMQ and the object store. Add `--profile search` for Qdrant and Redis, `--profile graph` for Neo4j, or `--profile all` for everything: `docker compose --profile all up --detach --wait`.

Run the tests with `uv run pytest`.

## Who can get in

Every request needs a key: `Authorization: Bearer flt_...`. Only `/health` and the API docs are open.

| Key | Who holds it | What it allows | Who can revoke it |
|---|---|---|---|
| Company API key, one per company | The company's admin | Everything in that company, including adding engineers by email | Whoever runs Faultline: `faultline revoke-key` or `faultline replace-key` |
| Personal access key | One engineer | The company's data, but not its members | The company's admin: `DELETE /api/v1/organization/members/{id}` |

- A key is 256 random bits from the operating system's secure generator.
- It is shown once. The database keeps only its SHA-256 hash, and the API's own database role cannot read even that.
- A revoked key stops working on the next request, because no request trusts a saved copy.
- An email address alone never gives access. Faultline does not send email: the admin passes the key on.
- Keys travel in a header, so use HTTPS anywhere outside your own machine.

## Architecture

![Faultline architecture](docs/architecture.png)

This is the target design.

**Loading a document**
1. The API stores the file, then saves the document and an outbox event in one database transaction.
2. The relay publishes unsent events to RabbitMQ and takes turns between tenants.
3. Workers extract, chunk, embed and index. Messages carry references to files, never the text itself.
4. A new version goes live only after it is fully indexed. Until then, the old one keeps answering.

**Answering a question**
1. Search runs three ways: by meaning, by exact term and through the service graph.
2. The results are merged and reranked, and the best evidence goes to a local model.
3. The answer cites its sources, or says that the evidence is not there.

## Why each part is here

| Part | Job |
|---|---|
| PostgreSQL | Source of truth for tenants, documents and the outbox. Row-level security keeps tenants apart. |
| RabbitMQ | Hands work to any number of workers, with retries and dead-letter queues |
| SeaweedFS | Stores original files behind the S3 API |
| Qdrant | Dense and sparse vector search, filtered by tenant |
| Redis | Rate limits shared by all replicas, and a query cache |
| Neo4j | Multi-hop questions, such as "what breaks if the payment gateway fails?" |
| LangGraph | Investigations that can pause for approval and resume after a crash |
| Ollama | Runs the models locally |

## What can go wrong, and the answer to it

| Failure | Design |
|---|---|
| The broker is down when a file is uploaded | Transactional outbox |
| A message is delivered twice | Consumers that can safely repeat work, and deterministic chunk IDs |
| A worker dies halfway through a job | Acknowledge only after the work is saved |
| A document can never be processed | Limited retries, then a dead-letter queue |
| One tenant uploads 10,000 files | The relay takes turns, so small tenants do not wait |
| Four workers share one rate limit | The limit lives in Redis, not in each process |
| A user asks about another company's data | Tenant filter in every store |

## Working on it

See [CONTRIBUTING.md](CONTRIBUTING.md) for branches, commits and pull requests.

## License

[MIT](LICENSE)
