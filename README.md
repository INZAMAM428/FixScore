# FixScore

A paired benchmark of how much error messages help an AI agent repair a Python reporting command. Each attempt runs in a fresh Docker container without network access. The harness checks the generated report against an independent expected output.

Run `python -m pip install ".[test]"` and `fixscore verify` to validate all ten faults and their known repairs. Run `python -m pytest` for the test suite. The optional model experiment uses a loopback model server and needs no hosted credentials.
