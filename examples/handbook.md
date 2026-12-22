# Working on the booking service

An invented instruction file, of the kind that grows until no agent follows all of it.

## Rules that always apply

- Never invent a result. Say what you ran and what it printed.
- Ask before any step that cannot be undone.

## Git

**Branches.** Work on a branch named after the issue. Never push to `main`, and never force-push a branch that someone else has pulled.

**Commits.** One change per commit. The first line says what the change does, in the imperative and under 70 characters. Name the issue it closes in the last line.

**Pull requests.** Keep a pull request under 400 changed lines. Describe how you tested it. Ask one person for a review, and answer every comment before merging.

## Database

**Migrations.** Every schema change is a migration with a way back. Run it against a copy of the data first:

```sh
# not a heading: a comment in a code block
make migrate-copy
make migrate-back
```

**Deleting data.** Never delete or truncate rows in production. Mark them as removed, and let the nightly job archive them after 30 days.

**Queries.** A query on `bookings` must use an index. Paste the plan from `EXPLAIN` in the pull request when a query touches more than 10,000 rows.

## Tests

Run the tests of the package you changed before you say that it works:

1. `make test PKG=name` for one package.
2. `make test` for everything, before a pull request.

A flaky test is a bug. Fix it or open an issue, and never mark it as skipped.

## Replying to customers

**Refunds.** A refund above 200 euros needs a manager's approval. Quote the booking number, the amount and the date it will arrive.

**Tone.** Write in the customer's language. Open with the answer. Do not promise a date that another team controls.

**Personal data.** Never quote another customer's name, address or booking. Leave card numbers out, even when the customer sends them.

## Incidents

**When the service is down.** Post in the incident channel first, then look for the cause. Roll back before you try a fix forward.

**Afterwards.** Write what happened, in order, with times in UTC. Name causes and not people.
