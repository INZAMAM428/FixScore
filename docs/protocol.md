# Experimental protocol

## What counts as a fix?

The demo is a Python command that reads a JSON configuration, opens a loopback socket, loads a synthetic currency setting and a CSV, then writes a sales report. It removes any previous report before execution. The host expects the original ordered entries, ISO dates, item names including the accent in Café, integer cents, USD currency and a total of 1,625 cents. A blank CSV can generate valid JSON and still earn zero credit.

The [reference output and known repairs](../fixscore/oracle.py) stay on the host. The model receives no fault identifier, answer key, source code, execution logs, host environment or previous attempt history. Verification gives the fixer a success signal only when the report is correct. An incorrect report with no diagnostic yields the same generic failure in both arms.

## Trial schedule

1. Build a Linux image with the demo, synthetic fixtures and a small file-operation worker. Each positive control starts a new container, injects the fault, checks for a diagnostic, applies a known repair and verifies the output. All controls must pass before inference begins.
2. For every case, schedule five pairs of attempts. Randomize which arm goes first in each pair. Match the model seed within each pair and use a new container for each arm. The initial command failure sets the task and does not spend an action.
3. **A** receives the diagnostic. **B** receives the literal text `the command failed` on the first failure and on all failed reruns. File reads are intentionally informative in both arms. A permitted inspection may reveal the defect.
4. Each action lists the directory, reads or writes a file, creates the output directory, or reruns the command. Refused operations consume a slot. Stop on a verified repair, exhaustion of the ten-action budget or lack of an affordable next move. No hidden final rerun is added.
5. Compute the original A and B counts. If B fixes at least four out of five, label the case **too easy to judge**. Otherwise an advantage of at most one repair, including a tie or a negative gain, is **weak**. Larger advantages are **helpful**. These are screening thresholds.
6. For each weak case the model chooses and orders two sentences from the facts emitted at that exact failure. Only distinct valid IDs are accepted. The model cannot insert new assertions. The replacement applies again when the same failure recurs. A different fault gets its own original message. B remains masked throughout.
7. Retest with five new pairs, including a new hidden baseline. Save original and retest counts separately. A rewritten message can perform worse. A retest does not trigger recursive rewriting.

An infrastructure error or malformed model response ends the run as incomplete. Completed attempts are checkpointed after each container closes. An incomplete run cannot produce a scored report.

## Cases

| Fixture | Change applied inside the container | Verified repair |
| --- | --- | --- |
| missing-config | Omit config.json | Restore a valid configuration |
| typo | Rename port to prot | Correct the spelling |
| text-number | Store port as a string | Use an integer |
| busy-port | Hold a second real socket on port 8460 throughout the attempt | Select port 8461 |
| missing-input | Point input at an absent input.csv | Select the existing sales.csv |
| missing-env | Leave CURRENCY out of .env | Restore CURRENCY=USD |
| wrong-date | Configure day/month/year for ISO dates | Set the ISO date format |
| encoding | Write the source CSV as Latin-1 | Select the matching decoder |
| missing-output | Omit out | Create out |
| version | Request schema version 2 | Use version 1 |

## What is the model allowed to do?

The default **guided** profile is a constrained repair task. All cases start with the same [18 choices](../fixscore/agent.py), including inspections, candidate repairs and distractors. A choice expands into ordinary counted actions. For example, changing the configured port takes a read, a write and a rerun. An edit does not grant unlimited file access. The model sees its choices and outcomes, and sees file contents when it chooses inspection. The recorded low-level trace includes internal operations used to apply a chosen edit. The action menu can make certain cases easy, so report this profile separately.

The **free** profile asks for a structured operation, path and file contents on each turn. It can write an entire file without a menu. It uses the same workspace boundary and action limit. The server must implement JSON-schema constrained responses and support a long enough context for the accumulated file observations.

## Isolation

- The model client runs on the host. The demo container uses a fresh 1 MiB temporary filesystem, a read-only root, a non-root user, no extra capabilities, no host mounts, and Docker network mode `none`. The port exercise uses the container's own loopback interface.
- The [worker](../fixscore/demo/worker.py) accepts exact filenames only. It permits config.json, config.example.json, .env, sales.csv and input.csv. The only directory operation creates out. Writes are full UTF-8 replacements capped at 4,096 bytes. There is no shell action, script execution or way to write out/report.json.
- The host never copies your working directory or credentials into the trial workspace. The .env file inside each trial is synthetic. The directory of the packaged demo is the Docker build context. The Dockerfile copies only the four required Python modules.
- Use these fixed synthetic fixtures. If you adapt them, remember that a remote model receives diagnostics and selected file contents. Trial records contain edits and observations. Inspect them before sharing.
- Docker and the model server are trusted infrastructure. This setup is for controlled experiments with one fixed program. Do not use it to execute untrusted repositories.

## Interpreting the numbers

For a case with 4 successes in A and 1 in B, the calculation is (4/5 − 1/5) × 100 = **+60 percentage points**. This is an arithmetic example. The downloadable run contains the observations.

The report also counts discordant pairs where only A or only B fixed the program. With a and b discordant wins, the exact two-sided sign test doubles the smaller binomial tail under probability 0.5 across a+b pairs, capped at 1. With five pairs, even a 5–0 split yields p = 0.0625. No individual case can reach a 5% significance threshold. The descriptive labels do not establish statistical significance.

Repeated prompts need not be independent. Seeds are best-effort and CPU kernels, server versions or decoding choices can change outcomes. Retests are selected for weak original performance and use fresh samples. Regression toward the mean is possible. Compare A and B within a phase, and avoid attributing every change between phases to wording. One model on ten synthetic tasks cannot predict how much a human or another model would benefit.

## Recorded run provenance

The [successful evaluation](https://github.com/INZAMAM428/FixScore/actions/runs/52901057394) used [commit 47424a1](https://github.com/INZAMAM428/FixScore/tree/47424a1053b41fdcf31d66d041b74fe647e6f5b7), seed 42 and the guided profile. The host ran llama.cpp CPU build 13813, one slot, four threads, a 2,048-token context, temperature 0.6 and the Q4_K_M quantization of Qwen2.5-1.5B-Instruct. The [workflow](../.github/workflows/measure.yml) pins the model revision, runtime and both SHA-256 checksums. It can be run manually from Actions.

An earlier attempt stopped during a malformed JSON response. No trial from that attempt entered this dataset. The successful experiment started from scratch using a grammar that restricts each response to a permitted choice code. The free editing profile was not used for these measurements.

The original results.json SHA-256 is `ff33d359a2b3bc4ef8793118d6a7a00ef3c4d0f197618d2bd06c4ba2e794f2a4`. The CSV and HTML files are generated from that JSON. The 150 scored trials contain 1,241 operations. The positive controls do not count toward the repair rates.
