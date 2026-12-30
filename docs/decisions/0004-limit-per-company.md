# 4. How many documents a company can have in progress

**Status:** accepted, December 2026

The relay takes turns between companies, but only among events that wait in the outbox. If a company uploads 10,000 files while nobody else is waiting, all of them reach RabbitMQ within seconds. A queue has no turns, so the next company waits behind them.

## Decisions

| Question | Choice | Why |
|---|---|---|
| Where is the limit applied? | In the relay's `claim` | It is the last place where the order can still be chosen |
| Who counts? | PostgreSQL, from the documents themselves | A counter in Redis would be wrong after the first crash |
| What may the relay read? | A view with one number per company | It counts documents without being able to see any |
| What is limited? | Only new uploads | If later steps were held back too, a company at its limit could never finish anything |
| How many? | 20, as a setting | See below |

## Why 20

With 4 workers and 2 seconds per document:

| Limit | One company alone | Wait behind one busy company |
|---|---|---|
| 1 | 3 of 4 workers are idle | 0.5 seconds |
| 20 | All workers are busy | About 10 seconds |
| 1,000 | All workers are busy | Over 8 minutes |

More workers need a higher limit.

## What this costs

- Two relays that count at the same moment can go over the limit by one batch. It is a guide, not a promise.
- A message that disappears, for example because someone deletes a queue, leaves its document `pending`. It then takes up a place until its event is sent again. A job that finds such documents is not built yet.
