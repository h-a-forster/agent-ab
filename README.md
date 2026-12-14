# agent-ab

[![CI](https://github.com/h-a-forster/agent-ab/actions/workflows/ci.yml/badge.svg)](https://github.com/h-a-forster/agent-ab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

Controlled A/B experiments for coding-agent setups: instruction files, skills, models, effort levels and prompts.

Changes to a coding-agent setup are usually judged from a handful of ad hoc runs, and single runs
are noisy: the same agent can pass a task once and fail it the next time. agent-ab runs the same
task suite under each configuration, isolates every trial in a fresh workspace, and grades every
trial in a clean copy with hidden checks the agent never sees. It pairs configurations task by
task (treating tasks, not trials, as the unit of replication) and reports pass-rate differences,
cost and time ratios, 95% task-bootstrap confidence intervals, and Holm-adjusted paired sign-flip
p-values. When the data cannot separate the configurations, it says "no detectable difference".

- **Zero runtime dependencies.** Python 3.11+, standard library only; Linux, macOS and Windows.
- **Built-in adapters.** `claude-code`, `codex`, `command` (any CLI), and an offline `mock`
  adapter for zero-cost testing.
- **Resumable & audited.** Append-only `trials.jsonl`, config fingerprinting, budget caps,
  clean-copy diff grading, and built-in power analysis (`agent-ab power`).

## Findings

From the [example results](docs/results.md). All runs used Claude Code on Python tasks before
default trial isolation existed.

### Uncontaminated cloud runs (pre-clean-copy grader)

These two experiments ran in a cloud environment without a user-level `CLAUDE.md`, but predate
the clean-copy grader and the fixed `feature-uri-resolve` oracle
([limitations](docs/results.md#limitations-of-the-new-runs)). Both also hit ceiling or power
limits (95.3% baseline on the 50-task no-tests run; 1 repeat on the model run).

| Experiment | Design | Pass-rate diff (95% CI) | p | Cost ratio (95% CI) | Time ratio (95% CI) | Verdict / caveat |
|---|---|---:|---:|---:|---:|---|
| [No-tests vs control](docs/results.md#powered-experiment-no-tests-on-claude-haiku-55) (Haiku 5.5) | 50 tasks × 3 | -2.7 pts [-7.3, +1.3] | 0.40 | ×0.50 [0.40, 0.70] | ×0.64 [0.53, 0.74] | No detectable diff (ceiling: 95.3% baseline) |
| [Sonnet 5.5 vs Haiku 5.5](docs/results.md#model-as-the-arm-haiku-55-vs-sonnet-55) | 50 tasks × 1 | +2.0 pts [-4.0, +10.0] | 1.00 | ×3.58 [2.35, 5.55] | ×0.49 [0.39, 0.61] | No detectable diff (underpowered: 1 repeat) |

![Task-paired effects of the published Claude Code A/B experiments: pass-rate difference, cost ratio, and time ratio with 95% task-bootstrap confidence intervals](docs/figures/experiments_summary.png)

- **No detectable effect of skipping tests on pass rate.** On Claude Haiku 5.5, 50 tasks × 3 repeats:
  95.3% with tests, 92.7% without, a difference of -2.7 pts [-7.3, +1.3]. A drop larger than
  about 7 points is unlikely; a small one is not ruled out. Ceiling effects limit this.
  [Details](docs/results.md#powered-experiment-no-tests-on-claude-haiku-55).
- **Skipping tests cut the cost by about half.** Cost per trial fell to ×0.50 [0.40, 0.70]
  and time to ×0.64 [0.53, 0.74]. The instruction worked: the control wrote tests in 127/150
  trials, the `no-tests` arm in 3/150.
  [Details](docs/results.md#manipulation-check).
- **Sonnet 5.5 cost 3.6 times as much as Haiku 5.5 per trial for no detectable gain.**
  Pass rate was 96.0% vs 94.0% (+2.0 pts [-4.0, +10.0]), cost ×3.58 [2.35, 5.55], with one
  repeat per task, so this comparison is underpowered: it cannot rule out a gain of up to 10
  points for Sonnet. Sonnet took about half the time (×0.49 [0.39, 0.61]).
  [Details](docs/results.md#model-as-the-arm-haiku-55-vs-sonnet-55).
- **Separate runs misled us about cost per pass.** The ten-task pilot suggested Sonnet
  was cheaper per pass, but it compared different model generations in separate runs. The
  paired model experiment reversed this ($0.0410 vs $0.144 per pass).
  [Details](docs/results.md#model-as-the-arm-haiku-55-vs-sonnet-55).
- **Hard tasks with clear prompts are hard to write.** Haiku 5.5 passed 26/30 on the pilot
  that included 20 deliberately harder tasks, and three of the four failures were unclear
  prompts. The baseline stayed above the 40-80% target.
  [Details](docs/results.md#task-calibration-pilots-on-claude-haiku-55).

### Confounded pre-isolation runs

Both runs below ran on a local machine before trial isolation existed, where workspaces sat under
the home directory and Claude Code loaded the machine owner's user-level `CLAUDE.md` even with
`setting_sources = "project"`. Neither is a clean comparison:

- **Contaminated control in the no-tests re-run:** transcripts confirm both arms loaded that
  user-level `CLAUDE.md` (which asks for a failing test per fix), so the control was not "task
  prompt only" and its tests-written (149/150 vs 3/150), cost and time figures are confounded.
- **Unverified and underpowered 10-task pilot:** ran on the same pre-isolation machine without
  kept transcripts (so user-level `CLAUDE.md` contamination is unknown), and 10 tasks leave a
  very wide confidence interval.

| Experiment (confounded) | Design | Pass-rate diff (95% CI) | p | Cost ratio (95% CI) | Time ratio (95% CI) | Confound / caveat |
|---|---|---:|---:|---:|---:|---|
| [No-tests re-run](docs/results.md#re-run-with-the-current-grader) (Haiku 5.5) | 50 tasks × 3 | -2.7 pts [-6.7, +1.3] | 0.36 | ×0.58 [0.50, 0.65] | ×0.60 [0.53, 0.67] | Contaminated control (user `CLAUDE.md`); clean-copy grader + fixed oracle |
| [No-tests pilot](docs/results.md#pilot-claude-code-with-and-without-tests) (Haiku 4.5) | 10 tasks × 3 | 0.0 pts [-26.7, +23.3] | 1.00 | ×0.56 [0.42, 0.74] | ×0.58 [0.41, 0.86] | Underpowered (wide CI); same pre-isolation machine (contamination unknown) |

With the current clean-copy grader and fixed `feature-uri-resolve` oracle, the contaminated
re-run gave 96.7% vs 94.0% (-2.7 pts [-6.7, +1.3]), cost ×0.58 [0.50, 0.65] and time ×0.60
[0.53, 0.67] ([re-run details](docs/results.md#re-run-with-the-current-grader)).

## Install

Not on PyPI yet. Install from GitHub:

```sh
uv tool install git+https://github.com/h-a-forster/agent-ab
# or
pipx install git+https://github.com/h-a-forster/agent-ab
# or
pip install git+https://github.com/h-a-forster/agent-ab
```

## Quick start

The demo uses the built-in `mock` adapter: no API key, no network, no cost. It runs 16 trials
and takes 10-20 seconds.

```sh
agent-ab init demo
cd demo
agent-ab run experiment.toml
```

Progress goes to stderr. The report goes to stdout:

```text
agent-ab report: demo
baseline control | 4 tasks | 16/16 trials completed | 0 errors | total cost $0.456 | alpha 0.05

Pass-rate difference vs control (95% CI, paired over tasks)
  with-guide vs control: +25.0 pts [0.0, +50.0], p=0.50 (Holm 0.50) -> no detectable difference;
      cost x1.32 [1.16, 1.43]; time x1.09 [0.87, 1.24]
      4 paired tasks: 2 better, 0 worse, 2 tied

Arms (* = baseline)
  arm         pass rate        95% CI  tasks  trials  errors  cost/trial  cost/pass  time
  ---------------------------------------------------------------------------------------
  control *       50.0%   12.5%-87.5%      4       8       0     $0.0245    $0.0491  0.6s
  with-guide      75.0%  50.0%-100.0%      4       8       0     $0.0325    $0.0433  0.6s

Flaky tasks (3; outcome varied across repeats)
  merge-intervals, parse-duration, roman-numerals

Notes
  - with-guide vs control: only 4 paired tasks. Intervals from few tasks tend to be too narrow;
    verdicts rely on the paired permutation test. With 4 paired tasks no result can reach p < 0.05
    (the smallest possible p is 0.125).
```

The run directory under `runs/` also gets `report.html`, `report.md` and `analysis.json`.

## How it works

1. Each trial is one (task, arm, repeat). An arm is one agent configuration.
2. For each trial, agent-ab creates a temporary workspace, copies in the task's `repo/`,
   applies the arm's `remove` and `overlay`, and snapshots it with git.
3. It runs the task's `setup` command, then the agent with the prompt and a timeout.
4. It records cost, tokens, turns and the agent's diff, and kills any processes the agent
   left behind.
5. It grades in a clean copy: a fresh workspace built from the pristine task (with the arm's
   files and the task's `setup`), the agent's recorded diff applied, and the hidden `checks/`
   copied on top. Exit code 0 is a pass; `{python} -m unittest` checks must also record a
   clean run out of band, so agent code that merely forces the exit status does not pass. This
   is a speed bump, not isolation: code written against agent-ab can still forge the report
   (see [Grading integrity](docs/safety.md#grading-integrity)).
6. It appends the record to `trials.jsonl`, deletes the workspace, and, after the last
   trial, compares each arm with the baseline over paired tasks.

## Running a real experiment

Install and sign in to the agent CLI (`claude` or `codex`) first. Read [Safety](#safety).

A minimal `experiment.toml` that tests an instruction file with Claude Code:

```toml
name = "tdd-instructions"
tasks = ["tasks/*"]          # each match is a directory with a task.toml
repeats = 3
jobs = 2
budget_usd = 25.0
timeout_s = 1200

[agent]
adapter = "claude-code"
model = "sonnet"

[agent.options]
permission_mode = "bypassPermissions"
setting_sources = "project"  # project settings only
max_turns = 60

[[arms]]
name = "control"

[[arms]]
name = "tdd"
overlay = "arms/tdd"         # contains a CLAUDE.md that asks for a failing test first
```

Each trial runs isolated from your own Claude Code configuration: an empty config directory,
an allow-listed environment and a workspace outside your home directory, and the run refuses to
start if a parent of that workspace holds instruction files, skills, agents or commands
([details](docs/adapters.md#isolation)). The agent therefore needs a credential in the environment: `ANTHROPIC_API_KEY`, or the `CLAUDE_CODE_OAUTH_TOKEN`
that `claude setup-token` prints. Isolation has run in authenticated trials only on Windows with Claude Code 2.1.308 (two Haiku trials, 2026-11-09, no leaks),
so start a real experiment with one trial and a small budget; repeated breaches stop the run.

Check the config, then check that every task fails without its solution and passes with it:

```sh
agent-ab validate experiment.toml
agent-ab validate experiment.toml --tasks
```

See the plan, then run:

```sh
agent-ab run experiment.toml --dry-run
agent-ab run experiment.toml
```

If the run stops (Ctrl-C, crash, budget), continue it:

```sh
agent-ab run experiment.toml --resume runs/tdd-instructions-20260101-120000
```

`agent-ab init` also writes `experiment.claude-code.toml`, a commented template. Task
format: [docs/tasks.md](docs/tasks.md). Codex and other agents:
[docs/adapters.md](docs/adapters.md). Python API (one isolated `claude -p` trial, a
fake CLI for tests, paired statistics): [docs/api.md](docs/api.md).

## Reading results

- **Pass rate** is the mean over tasks of each task's pass fraction. Every task weighs the
  same.
- **Diff** is the arm's pass rate minus the baseline's, in percentage points, over tasks
  both arms completed. The 95% CI comes from resampling tasks.
- **p** is from a paired sign-flip permutation test over tasks. **Holm** adjusts it for
  comparing several arms with the baseline.
- The verdict is `better` or `worse` only when the Holm-adjusted p is below `alpha` and the
  CI excludes 0. Otherwise it is `no detectable difference`.
- "No detectable difference" does not mean "no difference". Read the CI: it is the range of
  effects the data is compatible with.
- Small effects need many tasks: a 10-point difference typically needs around 100 tasks
  with 3 repeats (89% simulated power under a homogeneous logit-shift model). Repeats help
  when the effect is similar across tasks; more tasks help when it varies. Run `agent-ab power`
  to estimate what you need before spending money. See [docs/power.md](docs/power.md).

![Statistical power by task count and repeats simulated by agent-ab power for +20 pts and +10 pts pass-rate effects](docs/figures/power_curves.png)

Details: [docs/statistics.md](docs/statistics.md). Figures are reproduced from committed data via
[`docs/figures/generate.py`](docs/figures/generate.py).

## Open questions

- **Does no-tests lose on specific tasks?** `data-interval-sets` fell from 3/3 to 1/3, but
  tied at 2/3 in the re-run, where `config-validation-errors` fell instead. Start from
  `trials.jsonl` and `manipulation.jsonl` (made by `docs/results/manipulation.py`) in
  `docs/results/haiku-5-5-no-tests` and `docs/results/haiku-5-5-no-tests-rerun`.
- **How do we keep headroom for Haiku 5.5 without underspecified prompts?** Start from
  `docs/results/pilot2-haiku-5-5` and `examples/tasks/bughunt-*`.
- **Do heterogeneous effects break the power model?** It assumes one effect across tasks.
  Start from `docs/power.md` and the power code, `src/agent_ab/power.py`.
- **Does Sonnet's speed advantage survive other concurrency settings?** Time ratios came from
  6 and 4 trials at a time. Start from the `concurrency` field in `trials.jsonl`.
- **Do environment-provided skills and plugins change results?** Every trial saw 3 plugins
  and 21 skills. Start from the `agent_init` field in `trials.jsonl`; a new run also
  saves each trial's full `init.json`.

## Safety

> [!CAUTION]
> agent-ab runs coding agents unattended, with full permissions by default.

- The built-in adapters default to modes that never ask for approval (for example
  `bypassPermissions` for Claude Code).
- The workspace is a temporary directory, not a sandbox. The agent can read and write
  anything your user account can, use your credentials, use the network, and read the
  hidden checks.
- Run experiments in a container or a disposable VM that holds only the API key the agent
  needs. [docs/safety.md](docs/safety.md) has a Dockerfile.
- Set `budget_usd` and per-trial limits (`max_budget_usd`, `max_turns`, `timeout_s`).
  Running trials finish after the budget is reached, so spend can exceed it by up to `jobs`
  trials.

## CLI

| Command | Purpose |
|---|---|
| `agent-ab init [DIR] [--force]` | Write the offline demo and a Claude Code template. |
| `agent-ab validate CONFIG [--tasks] [--jobs N] [--arms A,B] [--only GLOB]` | Check a config. `--tasks` checks each task fails before and passes after its solution. |
| `agent-ab run CONFIG [--out DIR \| --resume DIR] [--jobs N] [--repeats N] [--budget USD] [--arms A,B] [--only GLOB] [--dry-run] [--keep-workspaces] [--force] [--retry-errors] [--quiet]` | Run or resume an experiment and write the reports. |
| `agent-ab report RUN_DIR [--format text\|md\|json\|html] [--out FILE] [--baseline ARM] [--alpha A] [--seed S]` | Re-analyse a run. |
| `agent-ab status RUN_DIR` | Progress, errors and spend of a run. |
| `agent-ab show RUN_DIR TRIAL_ID` | One trial's record and artifact paths. |
| `agent-ab power [RUN_DIR] [--effect PTS,..] [--tasks N,..] [--repeats R,..] [--alpha A] [--sims N] [--seed S] [--format text\|md\|json]` | Estimate how many tasks you need before spending money. |

Exit codes: `0` success, `1` runtime failure or validation problems, `2` usage or
configuration error, `130` interrupted. Set `AGENT_AB_DEBUG=1` for tracebacks.

## Documentation

- [Python API](docs/api.md)
- [Configuration](docs/configuration.md)
- [Tasks](docs/tasks.md)
- [Adapters](docs/adapters.md)
- [Statistics](docs/statistics.md)
- [Power analysis](docs/power.md)
- [Example results](docs/results.md)
- [Run directory](docs/run-directory.md)
- [Safety](docs/safety.md)
- [Examples](examples/README.md)
- [Changelog](CHANGELOG.md), [Contributing](CONTRIBUTING.md), [Security](SECURITY.md)

## License

MIT. See [LICENSE](LICENSE).
