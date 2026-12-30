# 2. How events get from the outbox to RabbitMQ

**Status:** accepted, December 2026

An upload saves a document and an event in one transaction. Something then has to publish that event to RabbitMQ without losing it, and without letting one company hold up the others.

## Decisions

| Question | Choice | Why |
|---|---|---|
| Where does it run? | A program of its own | It fails, restarts and scales separately from the API |
| How does it notice new events? | It asks the database every second | The order can still be chosen, so companies can take turns |
| Who goes first? | Round robin: one event per company, in turns | 5 documents do not wait behind another company's 10,000 |
| What if two relays run? | `FOR UPDATE SKIP LOCKED` | Each takes different events. A crash releases the lock. |
| Publish first, or mark first? | Publish first | A crash then causes a duplicate instead of a lost document |
| What if RabbitMQ is down? | Wait, with growing pauses, and never give up | The events are fine, so setting them aside would be wrong |
| What if RabbitMQ refuses one event? | Skip it, and set it aside after 5 attempts | One bad event must not block the rest |
| Which database login? | Its own, for the outbox only | If it is broken into, documents and keys stay out of reach |
| How do events reach the workers? | A topic exchange | A new consumer, such as analytics, adds a queue without changing the relay |

## What this costs

- An event can arrive more than once. Its ID stays the same, and every worker must recognise it.
- Publishing can start up to a second after the upload. Processing takes far longer than that.
- Events can overtake each other. A worker has to check the document's current state in the database.
- Round robin only orders what is still in the outbox. Limiting how many documents a company has in progress comes with the workers.

## Considered: Debezium

Debezium reads the database's change log, so it reacts faster and handles far more events. It was not chosen because it delivers in commit order. Taking turns would then need a second place to store waiting events, and a second relay.

Asking every second was measured with a million sent events in the table and nothing waiting. One check took about 0.16 ms of CPU, or about 14 seconds a day.

**Look at this again** if the outbox receives thousands of events per second, or if other systems need to follow every change.
