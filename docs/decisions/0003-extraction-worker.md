# 3. How a worker handles an uploaded file

**Status:** accepted, December 2026

The relay can send an event twice, a worker can crash at any moment, and the files come from strangers.

## Decisions

| Question | Choice | Why |
|---|---|---|
| How is a repeated event recognised? | By the document's status, and the text always has the same key | Doing it twice is rare and harmless, so it needs no lease |
| What if two workers finish together? | Only the one that changes `pending` adds the next event | The database decides who was first |
| When is the message acknowledged? | Last, after the status and the next event are saved | A crash before that only means starting again |
| How many messages does a worker hold? | One | Waiting messages stay free for other workers |
| How does the text travel? | By reference. The text itself goes to the object store. | Messages stay small |
| Where is the file read? | In a process of its own, for at most 2 minutes | A file that never ends, or uses up the memory, can be stopped |

## Three kinds of failure

| Kind | Example | Reaction |
|---|---|---|
| The file is the problem | Damaged, needs a password, a scan | Status `failed` with a reason for whoever uploaded it. No retry. |
| We are down | Object store, database | Wait with growing pauses, for as long as it takes. The file is not blamed. |
| Nobody knows | The reader crashes | 3 attempts, then status `failed` and the dead-letter queue |

## What this costs

- Two workers can read the same file at the same moment. Embedding is slow and expensive, so it will get a lease and skip chunks that it already knows.
- Starting a process for each file takes a few tenths of a second.
- The memory limit does not exist on Windows. The time limit does.
- Scans have no text. Reading them needs OCR, which is not built.
