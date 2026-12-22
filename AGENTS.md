# prompteng: the rules for agents and contributors working here

- **Light.** The tool needs only Python's standard library. The MCP server alone uses a package, as an extra. There is no language model and no network.
- **General.** The tool knows nothing about any one use. What a stage, a role or a kind of prompt is, each project says in its own settings and texts. Use cases go in `examples/`.
- **Few tokens.** What an agent reads is as short as it can be: only what applies, and only once.
- **Faithful.** Splitting never rewords or drops a line, and prepending never changes the message.
- **Nothing unverified looks verified.** A verifier that is missing or fails is always reported.
- **No checks of our own.** What is allowed is the verifier's business. A rule about content belongs in an agent-verifier pack.
- **One place for the exchange.** What is sent to the verifier and read back stays in `src/prompteng/verifier.py` and in `session.py`: `_entry`, `Session._ask` and the four methods that call it, so that it can follow agent-verifier's protocol when that is written.
- **Tests plant a fault.** Each test must be able to fail. Run `python -m pytest -q` before a merge.
- **For any repository.** Nothing has to be installed or changed here to use the tool elsewhere. What a new user must know goes in `docs/adopting.md`.
- **Nothing confidential.** Examples are invented. Nothing from another repository that uses the tool appears here.
