# Contributing

## Branches

One feature, one branch, one pull request. `main` always works.

```
feature/NN-short-name
```

- `NN` is the next free number, with two digits.
- The name says what the branch adds, in lowercase with hyphens: `feature/04-outbox-relay`.
- Start from the latest `main`. If the work needs a branch that is not merged yet, start from that branch and say so in the pull request.

## Commits

Say what the commit does, starting with a verb: `Publish outbox events to RabbitMQ`.

## Pull requests

- Keep them small enough to review in one sitting.
- Merge in number order, with a merge commit: `Merge PR #4: Publish outbox events to RabbitMQ`.
- Every check must pass before the merge.
