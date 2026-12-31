# FixScore

**Does an error message actually help an AI agent fix the problem?**

A reporting command prints “Read failed.” Would the agent have repaired it just as often without that message? FixScore breaks a working Python app in ten ways, measures repairs with and without each diagnostic, then rewrites weak messages and tests them again.

[Interactive report](https://github.com/INZAMAM428/FixScore/raw/refs/heads/main/examples/report.html) · [Raw trials](examples/results.json) · [Scores CSV](examples/scores.csv) · [Protocol](docs/protocol.md) · [CI checks](https://github.com/INZAMAM428/FixScore/actions)

![FixScore paired repair results for the ten failure cases](docs/report.png)

## Explore the recorded run

Download [the project ZIP](https://github.com/INZAMAM428/FixScore/archive/refs/heads/main.zip), extract it and open **examples/report.html** in a browser. The report works offline. Click a case to compare the diagnostics, then select any numbered attempt to inspect the file operations and reruns.

The [recorded run](https://github.com/INZAMAM428/FixScore/actions/runs/52901057394) completed **150 attempts**. The original diagnostics led to **22/50** verified repairs, compared with **17/50** when hidden. That is a **+10 percentage point** difference across the ten cases. The other 50 attempts tested rewrites of five weak messages.

| Failure | Original A | Hidden B | Gain | Rewrite A | New hidden B | New gain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Missing configuration | 1/5 | 2/5 | −20 pp | 5/5 | 0/5 | +100 pp |
| Misspelled setting | 3/5 | 2/5 | +20 pp | 5/5 | 1/5 | +80 pp |
| Text instead of a number | 4/5 | 1/5 | +60 pp | — | — | — |
| Busy port | 2/5 | 0/5 | +40 pp | — | — | — |
| Missing input file | 5/5 | 5/5 | 0 pp | — | — | — |
| Missing .env variable | 5/5 | 3/5 | +40 pp | — | — | — |
| Wrong date format | 1/5 | 4/5 | −60 pp | — | — | — |
| Wrong encoding | 0/5 | 0/5 | 0 pp | 0/5 | 2/5 | −40 pp |
| Missing output folder | 0/5 | 0/5 | 0 pp | 0/5 | 0/5 | 0 pp |
| Unsupported version | 1/5 | 0/5 | +20 pp | 1/5 | 0/5 | +20 pp |

The missing-input and wrong-date cases were **too easy to judge** because the hidden arm succeeded at least four times. Two rewrites improved measured gain. Two tied. Encoding lost 40 points because the hidden baseline rose to 2/5 while visible repairs stayed at 0/5.

For the missing configuration, the original message was “Setup failed.” The AI selected “The configuration must be a JSON object. The required file config.json is missing.” Inspect the five fresh pairs in the report to see the difference.

The recorded experiment used Qwen2.5-1.5B-Instruct Q4_K_M with the **guided** action menu. All ten cases share the same menu of candidate edits, distractors and inspections. Each underlying operation counts. Results describe this model, task and interface. With only five attempts per mode, a single outcome changes gain by 20 percentage points.

## How it works

```mermaid
flowchart TD
    F["Inject one fault"] --> C["Prove a known repair produces the expected report"]
    C --> S["Schedule five seed pairs in randomized arm order"]
    S --> A["Fresh container A with diagnostic"]
    S --> B["Fresh container B with every failure hidden"]
    A --> V["Verify exact output after each rerun"]
    B --> V
    V --> G{"Compare repair counts"}
    G -->|"B at least 4 of 5"| E["Too easy to judge"]
    G -->|"Otherwise gain above 20 pp"| H["Helpful"]
    G -->|"Otherwise"| W["Weak"]
    W --> R["AI selects and orders facts captured at failure"]
    R --> T["Retest with five fresh A and B pairs"]
    T --> O["HTML, CSV and raw JSON"]
    E --> O
    H --> O
```

**Gain = success rate with the message − success rate without it.** The dashboard expresses the difference in percentage points. The [scoring thresholds](fixscore/bench.py) serve as screening rules.

The demo loads a JSON configuration and a CSV, opens a loopback port, reads a synthetic .env file and writes a report. An independent validator checks every entry, currency and total. Simply preventing a crash earns no credit.

- The fixer may list, read or edit workspace files, create the output folder and rerun the command. The cap is **ten actions** per attempt.
- The worker has no shell tool, no network access outside loopback, no mounted host directory and no source-file access through the tool interface.
- The hidden arm receives only `the command failed` on every failure. It still gets the same workspace tools.
- The rewriter can select and order only sentences supplied by the failing code path. It cannot invent file names, missing values or fixes.
- The host checks known repairs before scoring. A failed model request stops the run and leaves an unscored checkpoint.

## Install and verify

Use Python 3.11 or newer and a running Docker engine with Linux containers. On Windows, start Docker Desktop in Linux container mode. In PowerShell, run these commands from the extracted project.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[test]"
.\.venv\Scripts\fixscore.exe verify
```

On Linux or macOS, run the following.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[test]"
fixscore verify
```

Verification builds the image, triggers all ten failures and checks their reference repairs. No LLM is needed. In the commands below, Windows users can replace `fixscore` with `.\.venv\Scripts\fixscore.exe` if the environment is inactive.

## Run a new experiment

The host calls a Chat Completions-compatible endpoint. **No hosted key is needed for the local option.** The [manual experiment workflow](.github/workflows/measure.yml) includes exact download URLs and checksums for the CPU runtime and model.

### Local llama.cpp

Start llama-server with the downloaded GGUF file in one terminal.

```bash
llama-server -m qwen2.5-1.5b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8091 -c 2048 -np 1 -ngl 0 -t 4 --no-webui
```

In another terminal with the project environment active, configure the guided profile. On Linux or macOS use the following.

```bash
export FIXSCORE_MODEL=Qwen2.5-1.5B-Instruct-Q4_K_M
export FIXSCORE_LLAMA_GRAMMAR=1
fixscore run
```

On Windows PowerShell use the following.

```powershell
$env:FIXSCORE_MODEL="Qwen2.5-1.5B-Instruct-Q4_K_M"
$env:FIXSCORE_LLAMA_GRAMMAR="1"
.\.venv\Scripts\fixscore.exe run
```

### Hosted or other compatible model

Set `FIXSCORE_BASE_URL` to the provider's HTTPS API root ending in `/v1`. Set `FIXSCORE_MODEL` and supply `FIXSCORE_API_KEY` through your environment. Unset `FIXSCORE_LLAMA_GRAMMAR`. The server must support strict JSON schema responses, temperature and seed. Remote usage can incur charges. Start with one case.

```bash
fixscore run --cases missing-config
fixscore run --profile free --cases wrong-date encoding --seed 42
```

The **free** profile lets the model author complete file edits one action at a time. Use a larger context window for file contents and accumulated observations. The **guided** profile uses constrained choices for small models. Both share the sandbox and scoring rules.

## Inspect and reproduce

Each completed job creates a unique directory in `runs/` containing **results.json**, **scores.csv** and **report.html**. The CLI prints the paths. Use `--out` to change the parent directory.

```bash
fixscore report examples/results.json
fixscore replay examples/results.json
python -m pytest -q
```

The first command rebuilds the report from saved observations. The second repeats every recorded workspace action in fresh containers and compares the entire trace, without calling an LLM. The test suite checks masking, scoring, positive controls, rewrite provenance, isolation and incomplete runs. Docker-specific tests are skipped when the Docker CLI is absent.

See the [protocol](docs/protocol.md) for all ten faults, the output validator, seed pairing, the sign test and limitations. The fixtures are synthetic. Repeated runs can vary. An improvement on the retest may reflect sampling variation or regression toward the mean. No human developers were evaluated.

Built by [INZAMAM428](https://github.com/INZAMAM428).
