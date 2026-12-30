# Architecture

Faultline answers engineering questions from a company's own documents and cites its sources. This page explains how it is built, from the outside in.

In every diagram, **orange works today** and **purple is planned**. Each one has an editable `.drawio` file and an SVG in [diagrams](diagrams).

| If you want to know | Look at |
|---|---|
| What it is, and who uses it | [1. Context](#1-context) |
| What runs, and how the parts talk | [2. Containers](#2-containers) |
| What is inside each program | [3. Components](#3-components) |
| What happens, step by step | [4. Sequences](#4-sequences) |
| What is stored | [5. Data](#5-data) |
| Who can see what | [6. Security](#6-security) |
| Why it is built this way | [Decisions](decisions) |

## 1. Context

![Context: a company's admin and engineers, the platform operator, and Faultline on one machine](diagrams/c1-context.png)

Many companies share one Faultline, and none of them can see that the others exist. The models will run on the same machine, so no document is sent to an outside service.

## 2. Containers

![Containers: the API, relay, workers and stores](diagrams/c2-containers.png)

There are two sides, because they have different needs:

- **Loading documents** can take minutes, and nobody waits. It has to survive crashes and be fair, so its programs talk through queues.
- **Answering questions** has an engineer waiting, so it has to be fast. This side is planned.

PostgreSQL is the source of truth. If RabbitMQ lost a message, the document would still be there, marked as unfinished.

## 3. Components

### The API

![Components of the API: middleware, controllers, services, repositories](diagrams/c3-api.png)

A request goes from left to right through the layers. The company comes from the access key and never from the request itself, so a caller cannot ask for another company's data.

### The outbox relay

![Components of the outbox relay](diagrams/c3-relay.png)

The relay moves events from the database to RabbitMQ. It is the last place where the order can still be chosen, so this is where companies take turns.

Reasons: [how events reach RabbitMQ](decisions/0002-outbox-relay.md), [the limit per company](decisions/0004-limit-per-company.md)

### The extraction worker

![Components of the extraction worker](diagrams/c3-extraction-worker.png)

The files come from strangers, so each one is read in a process of its own that can be stopped. The worker's main job is to decide what a failure means.

Reasons: [how a worker handles a file](decisions/0003-extraction-worker.md)

## 4. Sequences

### From an upload to its text

![Sequence: upload, delivery and extraction](diagrams/seq-1-upload-to-text.png)

The engineer gets an answer as soon as the file is safe. The document and its event are saved in one transaction, so there is never one without the other.

### One company uploads 100 files, another uploads 3

![Sequence: two companies share the workers fairly](diagrams/seq-2-fair-turns.png)

### When something fails

![Sequence: RabbitMQ is down, a worker dies, a file crashes the reader](diagrams/seq-3-when-things-fail.png)

### Access keys

![Sequence: creating, using and revoking keys](diagrams/seq-4-access-keys.png)

## 5. Data

![Data model and the life of a document](diagrams/data-model.png)

| Store | Holds | If it is lost |
|---|---|---|
| PostgreSQL | Companies, members, documents, events | Nothing can replace it. Back it up. |
| SeaweedFS | Original files and their text | The text can be made again, the originals cannot. Back it up. |
| RabbitMQ | Work that is on its way | Documents stay `pending` until their events are sent again |
| Qdrant, Neo4j, Redis (planned) | Vectors, relations, limits and a cache | All of it can be rebuilt |

Every column and index is in [`models/tables.py`](../src/faultline/models/tables.py).

## 6. Security

Each program has its own PostgreSQL login, which can do only what that program needs:

| Login | Can | Cannot |
|---|---|---|
| `faultline_app`, the API | Work with members, documents and new events, for one company at a time | Read any key hash |
| `faultline_relay` | Read events and mark them as sent. See how many uploads are in progress. | See documents, members or keys |
| `faultline_worker` | Read a document and change its status, and add events, for one company at a time | See members or keys |
| `faultline`, the owner | Everything. Used only by migrations and the command line. | |

PostgreSQL itself keeps companies apart, with row-level security. If a query forgets to filter by company, it still finds only the rows of the current one.

## Not solved yet

- The relay stops if PostgreSQL goes down, and has to be started again. No event is lost.
- If a message disappears from RabbitMQ, its document stays `pending` until someone sends the event again.
- Scanned PDFs have no text to extract. Reading them needs OCR.
