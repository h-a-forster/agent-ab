# Python API

Most users drive agent-ab through the CLI and an `experiment.toml`. Studies that need their own
task loop, grading or analysis can import three modules instead of copying agent-ab's code:

| Module | What it gives you |
| --- | --- |
| `agent_ab.claude` | Run one isolated `claude -p` trial and parse what it did. |
| `agent_ab.testing`, `agent_ab.pytest_plugin` | A fake `claude` CLI for offline tests. |
| `agent_ab.stats` | Paired, task-level interval estimates and tests. |

## Stability

The names in each module's `__all__` are public from 0.2.0, and changes to them follow semver:
removing or renaming a name, a parameter or a result field, or changing what a documented value
means, needs a major version. Adding optional parameters, result fields, scenario keys or
`failure` values is a minor change. Everything else in the package (adapters, runner, store,
names starting with `_`) is internal and may change in any release. While the version is 0.x,
pin agent-ab by tag or commit.

## `agent_ab.claude`

```python
from agent_ab import claude

result = claude.run(
    "Fix the failing test.",
    workspace="ws",
    artifacts="logs/t1",
    model="claude-haiku-5-5",
    max_budget_usd=1.0,
    timeout_s=900,
)
if result.failure in (None, "agent_error"):
    print(result.usage.cost_usd, result.usage.final_message)
```

`run(prompt, *, workspace=None, artifacts=None, model=None, effort=None, executable="claude",
timeout_s=1800.0, permission_mode="bypassPermissions", max_budget_usd=None, max_turns=None,
setting_sources=None, append_system_prompt=None, strict_mcp_config=True, bare=False,
safe_mode=False, isolation=True, pass_env=(), env=None, base_env=None, extra_args=(),
cancel=None) -> TrialResult`

It is the code path every `claude-code` trial of `agent-ab run` takes.

- `workspace` must exist; `None` runs the agent in a fresh empty directory outside the home
  directory, deleted afterwards.
- `artifacts` receives `agent.stdout` (the stream-json transcript), `agent.stderr` and
  `init.json`; `None` keeps them only until the result is parsed.
- `executable` is a command name, a path, or an argv prefix such as `FakeClaude(...).argv`.
- `extra_args` are passed to the CLI unchanged.
- With `isolation` (the default) the agent gets an empty `CLAUDE_CONFIG_DIR` beside the
  workspace, the allow-listed part of `base_env` (default `os.environ`) plus `pass_env`, and a
  leak check of its init event ([adapters.md](adapters.md#isolation)). `env` is applied on top.
- Raises `SetupError` before starting anything when the options are invalid, the executable is
  missing, or (isolated) no credential is set or a parent of the workspace holds files Claude
  Code would load. It never raises for what happens after the start.

`TrialResult` fields: `exit_code`, `timed_out`, `duration_s`, `usage` (an `AgentUsage`: cost,
tokens, turns, final message, models, init summary, leak check), `start_error`, `transcript`,
`stderr`, `result_event` (the CLI's own final event, in Claude Code's schema). Its `failure`
property is `None` for a clean run, else one of `FAILURES`:

| `failure` | Whose | What to do |
| --- | --- | --- |
| `start_error` | machine | retry or exclude |
| `isolation_breach` | machine | retry or exclude |
| `infra_error` | account or provider (401, 429, 529, ...) | retry or exclude |
| `timeout` | agent | count it |
| `agent_error` | agent (out of turns or budget, any other CLI error) | count it |

Transcript helpers: `iter_events(path)`, `assistant_texts(events)`, `tool_uses(events)`,
`parse_output(stdout, stderr="", exit_code=0) -> AgentUsage`. Isolation helpers, for studies
that launch the CLI themselves: `isolated_env`, `instruction_files_above`, `find_init`,
`scrub_init`, `summarise_init`, `config_leaks`, `instruction_leaks`.

## `agent_ab.testing` and `agent_ab.pytest_plugin`

`FakeClaude(directory, **scenario)` writes a fake `claude` that runs offline, costs nothing and
logs each call. It imitates the shape of Claude Code's stream-json output, not its behaviour: a
passing test says nothing about a real agent.

- `fake.argv` is an argv prefix for `claude.run(executable=...)`; `fake.executable` is a
  single launcher path for places that take one string, such as `[agent.options].executable`.
- `fake.configure(**scenario)` replaces the scenario for later calls.
- `fake.calls()` returns one record per call: `argv`, `stdin`, `cwd`, `env_names`,
  `config_dir`, `config_dir_empty`.
- Scenario keys and defaults are in `SCENARIO_KEYS`: `result`, `cost_usd`, `turns`, token
  counts, `subtype`, `is_error`, `api_error_status`, `exit_code`, `stderr`, `delay_s`, `edits`
  (files written into the working directory), `tool_uses`, `memory_paths`,
  `instructions_loaded`, `init`,
  `skip_init`, `raw_stdout`, `version`, `model`, and `sequence` (per-call overrides, the last
  repeating). Unknown keys raise `TypeError`.

With pytest, `pytest_plugins = ["agent_ab.pytest_plugin"]` in a `conftest.py` provides a
`fake_claude` fixture: a factory, `fake_claude(**scenario) -> FakeClaude`, each in its own
temporary directory. pytest is not a runtime dependency of agent-ab.

```python
def test_answer(fake_claude, tmp_path):
    fake = fake_claude(result="42", edits={"answer.txt": "42\n"})
    r = claude.run(
        "What is 6 x 7?",
        workspace=tmp_path,
        executable=fake.argv,
        env={"ANTHROPIC_API_KEY": "test"},
    )
    assert r.failure is None and r.usage.final_message == "42"
```

## `agent_ab.stats`

Tasks are the unit of replication, so arms are compared over per-task values (see
[statistics.md](statistics.md)). Contracts shared by every function: inputs are finite numbers
(NaN or infinity raises `ValueError`); empty input gives a NaN p-value or an all-`None`
`Interval`; one paired unit gives the estimate with `None` bounds; `rng` is a `random.Random`,
an int or str seed, or `None` (seed 0), so results are reproducible.

| Name | What it computes |
| --- | --- |
| `pair_by_task(a, b) -> Paired` | Per-task means of two arms (`{task: [outcomes]}`) over the tasks both have; `only_a`, `only_b` list the rest. |
| `paired_summary(a, b, *, alpha=0.05, n_boot=10000, n_perm=20000, rng=None) -> PairedSummary` | The standard comparison of `b` against `a`: `n`, both means, `diff` (bootstrap CI of `mean(b - a)`), sign-flip `p_value`, and `better` / `worse` / `tied` task counts. |
| `paired_bootstrap_diff(a, b, ...) -> Interval` | Percentile bootstrap CI for `mean(b - a)`, resampling tasks. |
| `paired_ratio_ci(a, b, ...) -> Interval` | Percentile bootstrap CI for `mean(b) / mean(a)`, resampling tasks together. |
| `sign_flip_test(diffs, *, n_perm=20000, rng=None) -> float` | Two-sided paired permutation p-value for `mean(diffs) == 0`. |
| `paired_swap_test(a, b, statistic=None, *, null=0.0, n_perm=20000, rng=None) -> float` | Two-sided paired permutation p-value for any statistic of two paired samples. |
| `bootstrap_mean_ci(values, ...) -> Interval` | Percentile bootstrap CI for a mean. |
| `wilson_interval(k, n, z=None, *, alpha=None) -> (low, high)` | Wilson score interval for `k / n` (default: 95% CI, `z=1.959963984540054`; or pass `alpha`). |
| `holm(pvalues) -> list` | Holm step-down adjustment; `None` entries pass through. |

`Interval(estimate, low, high)` fields are `None` when undefined.

```python
from agent_ab import stats

p = stats.pair_by_task({"t1": [1, 0], "t2": [1, 1]}, {"t1": [1, 1], "t2": [0, 1]})
s = stats.paired_summary(p.a, p.b, rng=0)
print(s.diff.estimate, s.diff.low, s.diff.high, s.p_value)
```
