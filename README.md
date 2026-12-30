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
