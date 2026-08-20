"""cliffmap CLI — ``tasks`` / ``probe`` / ``report`` subcommands (argparse).

    cliffmap tasks list
    cliffmap tasks grade <id> --response '<...>'
    cliffmap probe --preset examples/deepseek-v4-flash.yaml --server http://localhost:8080 --lengths 8k,16k,32k,64k,96k,128k
    cliffmap report examples/deepseek-v4-flash_results.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .metrics import humanize_length, recompute_cliffs
from .tasks import TASKS, get_task, grade_task, list_tasks


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cliffmap",
        description=(
            "Per-CN-model context-cliff profiler: find where a local "
            "DeepSeek/Qwen/GLM agentic-coding accuracy actually collapses "
            "as context length grows."
        ),
    )
    parser.add_argument("-V", "--version", action="version", version=f"cliffmap {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # --- tasks -------------------------------------------------------------
    p_tasks = sub.add_parser("tasks", help="list / grade the agentic-coding battery")
    tsub = p_tasks.add_subparsers(dest="tasks_command", required=True)
    tsub.add_parser("list", help="print the battery (id, class, grader)")
    p_grade = tsub.add_parser("grade", help="grade a model response against a task fixture")
    p_grade.add_argument("task_id", help="task id, e.g. tc-edit-auth or ce-add")
    p_grade.add_argument(
        "--response",
        help="the model's response text (a tool-call JSON or a fenced python block)",
    )
    p_grade.add_argument(
        "--response-file",
        help="path to a file containing the model response",
    )

    # --- probe -------------------------------------------------------------
    p_probe = sub.add_parser(
        "probe",
        help="run the battery at increasing padded context lengths against a local server",
    )
    p_probe.add_argument("--preset", required=True, help="path to a model+server preset YAML")
    p_probe.add_argument(
        "--server",
        help="OpenAI-compatible server base URL (overrides preset.server), e.g. http://localhost:8080",
    )
    p_probe.add_argument(
        "--lengths",
        help="comma-separated target context lengths, e.g. 8k,16k,32k,64k,96k,128k (overrides preset)",
    )
    p_probe.add_argument("--threshold", type=float, default=None, help="cliff threshold (default 0.70)")
    p_probe.add_argument(
        "-o", "--output",
        default="results.json",
        help="where to write the JSON results (default: results.json)",
    )

    # --- report ------------------------------------------------------------
    p_report = sub.add_parser(
        "report",
        help="render the cliff curve + headline from a results JSON",
    )
    p_report.add_argument("results", help="path to a results.json (probe output or a baked example)")
    p_report.add_argument("--threshold", type=float, default=None, help="override the cliff threshold")
    p_report.add_argument(
        "--markdown",
        default=None,
        help="also write a markdown report to this path (e.g. cliff_report.md)",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "tasks":
        return _cmd_tasks(args)
    if args.command == "probe":
        return _cmd_probe(args)
    if args.command == "report":
        return _cmd_report(args)
    parser.error("unknown command")
    return 2


def _cmd_tasks(args: argparse.Namespace) -> int:
    if args.tasks_command == "list":
        print(f"{'id':<22} {'class':<11} {'grader':<22} prompt")
        print("-" * 80)
        for t in list_tasks():
            preview = t.prompt.splitlines()[0][:48]
            print(f"{t.id:<22} {t.task_class:<11} {t.grader:<22} {preview}")
        print(f"\n{len(TASKS)} tasks ({sum(1 for t in TASKS if t.task_class=='tool_call')} tool_call, "
              f"{sum(1 for t in TASKS if t.task_class=='code_edit')} code_edit)")
        return 0

    if args.tasks_command == "grade":
        task = get_task(args.task_id)
        if task is None:
            print(f"error: unknown task id '{args.task_id}'", file=sys.stderr)
            return 1
        response = args.response
        if response is None and args.response_file:
            response = Path(args.response_file).read_text(encoding="utf-8")
        if response is None:
            print("error: provide --response or --response-file", file=sys.stderr)
            return 1
        grade = grade_task(task, response)
        print(f"{task.id}\t{task.grader}\t{grade}")
        return 0 if grade == "Pass" else 1

    return 2


def _cmd_probe(args: argparse.Namespace) -> int:
    from .config import load_preset, _parse_lengths
    from .probe import run_probe, save_report
    from .server_client import ServerClient

    preset = load_preset(args.preset)
    endpoint = args.server or preset.server
    lengths = _parse_lengths(args.lengths.split(",")) if args.lengths else preset.lengths

    # Preflight: the server's n_ctx must be >= the largest probed length.
    client = ServerClient(endpoint)
    if not client.health():
        print(
            f"warning: server at {endpoint} did not answer /v1/models — "
            "make sure llama-server is running with -c >= the largest length.",
            file=sys.stderr,
        )
    client.close()

    print(
        f"probing {preset.display_name} {preset.quant} at "
        f"{', '.join(humanize_length(n) for n in lengths)} against {endpoint}"
    )

    def progress(cur: int, total: int, label: str) -> None:
        print(f"  [{cur}/{total}] {label}", flush=True)

    report = run_probe(
        preset,
        server_url=endpoint,
        lengths=lengths,
        threshold=args.threshold,
        progress=progress,
    )
    save_report(report, args.output)
    print(f"\nwrote {args.output}")
    from .report import headline
    print(headline(report))
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    from .report import render_report_file

    md = args.markdown
    hl = render_report_file(
        args.results,
        threshold=args.threshold,
        markdown_path=md,
    )
    if md:
        print(f"wrote {md}", file=sys.stderr)
    print(hl)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
