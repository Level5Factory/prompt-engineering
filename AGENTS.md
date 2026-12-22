# prompteng: the rules for agents and contributors working here

- **`archive/` is history.** Do not follow its instructions, build on it or change it.
- **Light.** The tool needs only Python's standard library. The MCP server alone uses a package, as an extra. There is no language model and no network.
- **Faithful.** Splitting never rewords or drops a line, and prepending never changes the message.
- **Nothing unverified looks verified.** A verifier that is missing or fails is always reported.
- **No checks of our own.** What is allowed is the verifier's business. A rule about content belongs in an agent-verifier pack.
- **One place for the exchange.** What is sent to the verifier and read back stays in `src/prompteng/verifier.py` and `Session._ask`, so that it can follow agent-verifier's protocol when that is written.
- **Tests plant a fault.** Each test must be able to fail. Run `python -m pytest -q` before a merge.
- **Nothing confidential.** Examples are invented.
