"""Cross-platform task runner for FIRELINE (mirrors Makefile targets).

Usage:
    python scripts/tasks.py <target> [options]

Targets:
    setup     Install dependencies and editable package
    data      Run Lane B data audit, cleaning, alignment, and world export
    train     Run Lane B ignition / propagation ML training
    simulate  Run Lane A fire simulation smoke / scenario rollouts
    evaluate  Run Lane A evaluation, ablations, sensitivity, and figures
    copilot   Build Use B Copilot JSONL split, fallback briefings & metrics
    evidence  Inject results/*.json metrics into README.md and rebuild STATUS.md
    test      Run pytest test suite
    verify    Run submission self-audit (scripts/verify_submission.py)
    profile   Profile raw dataset directory (--path <dir>)
    all       Run end-to-end pipeline: data -> train -> simulate -> evaluate -> copilot -> evidence -> test
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def _env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = f"{src_str}{os.pathsep}{existing}"
    else:
        env["PYTHONPATH"] = src_str
    return env


def _run(cmd: list[str]) -> int:
    print(f"[tasks] running: {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, cwd=str(ROOT), env=_env())
    return proc.returncode


def _run_module_or_script(
    module: str | None = None,
    script: str | None = None,
    extra_args: list[str] | None = None,
    fallback_note: str = "",
) -> int:
    args = extra_args or []
    if script:
        script_path = ROOT / script
        if script_path.exists():
            return _run([sys.executable, str(script_path), *args])
    if module:
        mod_rel = Path("src", *module.split(".")).with_suffix(".py")
        if (ROOT / mod_rel).exists():
            return _run([sys.executable, "-m", module, *args])
    msg = fallback_note or f"Neither {script} nor {module} is implemented yet."
    print(f"[tasks] ERROR: {msg}", file=sys.stderr)
    return 1


def cmd_setup(_args: argparse.Namespace) -> int:
    rc = _run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    if rc != 0:
        return rc
    return _run([sys.executable, "-m", "pip", "install", "-e", ".", "--no-deps"])


def cmd_data(_args: argparse.Namespace) -> int:
    return _run_module_or_script(
        script="scripts/run_b2_pipeline.py",
        module="fireline.data.pipeline",
        fallback_note="Lane B data pipeline (scripts/run_b2_pipeline.py) not yet implemented.",
    )


def cmd_train(_args: argparse.Namespace) -> int:
    rc = _run_module_or_script(
        script="scripts/run_b3_ignition.py",
        module="fireline.ml.train",
        fallback_note="Lane B ignition training (scripts/run_b3_ignition.py) not yet implemented.",
    )
    if rc != 0:
        return rc
    prop_script = ROOT / "scripts" / "run_b5_propagation.py"
    if prop_script.exists():
        return _run([sys.executable, str(prop_script)])
    return 0


def cmd_simulate(_args: argparse.Namespace) -> int:
    return _run_module_or_script(
        module="fireline.sim.smoke",
        script="scripts/run_simulate.py",
        fallback_note="Lane A simulation runner (fireline.sim.smoke) not yet implemented.",
    )


def cmd_evaluate(_args: argparse.Namespace) -> int:
    if getattr(_args, "quick", False):
        return _run([sys.executable, "-m", "fireline.evaluation.run_eval", "--quick"])
    return _run_module_or_script(
        module="fireline.evaluation.run_eval",
        script="scripts/run_evaluate.py",
        fallback_note="Lane A evaluation runner (fireline.evaluation.run_eval) not yet implemented.",
    )


def cmd_copilot(_args: argparse.Namespace) -> int:
    return _run_module_or_script(
        script="scripts/run_b6_copilot.py",
        fallback_note="Use B Copilot script (scripts/run_b6_copilot.py) not yet implemented.",
    )


def cmd_evidence(_args: argparse.Namespace) -> int:
    return _run_module_or_script(
        script="scripts/build_evidence.py",
        fallback_note="Evidence builder (scripts/build_evidence.py) not yet implemented.",
    )


def cmd_test(args: argparse.Namespace) -> int:
    pytest_args = [sys.executable, "-m", "pytest"]
    if args.extra:
        pytest_args.extend(args.extra)
    return _run(pytest_args)


def cmd_verify(args: argparse.Namespace) -> int:
    return _run_module_or_script(
        script="scripts/verify_submission.py",
        extra_args=(["--final"] if args.final else []) + args.extra,
        fallback_note="Verification script (scripts/verify_submission.py) not yet implemented.",
    )


def cmd_profile(args: argparse.Namespace) -> int:
    target_path = args.path or "data/raw/core"
    return _run_module_or_script(
        module="fireline.data.audit",
        script="scripts/profile_data.py",
        extra_args=["--path", target_path],
        fallback_note="Data profiler (fireline.data.audit) not yet implemented.",
    )


def cmd_all(args: argparse.Namespace) -> int:
    steps = [
        ("data", cmd_data),
        ("train", cmd_train),
        ("simulate", cmd_simulate),
        ("evaluate", cmd_evaluate),
        ("copilot", cmd_copilot),
        ("replay", lambda _: _run([sys.executable, "-m", "fireline.viz.replay", "second_spot_fire", "2000"])),
        ("observations", lambda _: _run([sys.executable, "-m", "fireline.ml.observations"])),
        ("physics", lambda _: _run([sys.executable, "-m", "fireline.evaluation.ellipse"])),
        ("rehearse", lambda _: _run([sys.executable, "-m", "fireline.data.rehearsal"])),
        ("adapted", lambda _: _run([sys.executable, "scripts/run_b4_use_a.py", "--cached"])),
        ("evidence", cmd_evidence),
        ("test", cmd_test),
    ]
    for name, fn in steps:
        print(f"[tasks] === step: {name} ===", flush=True)
        rc = fn(args)
        if rc != 0:
            print(f"[tasks] step '{name}' failed with exit code {rc}", file=sys.stderr)
            return rc
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FIRELINE cross-platform task runner")
    sub = parser.add_subparsers(dest="target", required=True)

    for name in ("setup", "data", "train", "simulate", "evaluate", "copilot", "evidence", "all"):
        target = sub.add_parser(name)
        if name == "evaluate":
            target.add_argument("--quick", action="store_true")

    for name in ("rehearse", "physics", "observations", "visuals"):
        sub.add_parser(name)
    sub.add_parser("adapted")
    sub.add_parser("pilot")
    sub.add_parser("watch").add_argument("--polls", type=int, default=1)
    replay = sub.add_parser("replay")
    replay.add_argument("--scenario", default="second_spot_fire")
    replay.add_argument("--seed", type=int, default=2000)
    sub.add_parser("topic").add_argument("query")
    p_test = sub.add_parser("test")
    p_test.add_argument("extra", nargs=argparse.REMAINDER, help="Extra arguments passed to pytest")

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--final", action="store_true")
    p_ver.add_argument("extra", nargs=argparse.REMAINDER, help="Extra arguments passed to verify_submission.py")

    p_prof = sub.add_parser("profile")
    p_prof.add_argument("--path", default="data/raw/core", help="Directory to profile")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "extra"):
        args.extra = []
    modules = {"physics": "evaluation.ellipse", "rehearse": "data.rehearsal", "visuals": "viz.export_gif"}
    if args.target in modules:
        return _run([sys.executable, "-m", "fireline." + modules[args.target]])
    if args.target == "observations":
        return _run([sys.executable, "-m", "fireline.ml.observations"])
    if args.target == "adapted":
        return _run([sys.executable, "scripts/run_b4_use_a.py", "--cached"])
    if args.target == "pilot":
        return _run([sys.executable, "-m", "fireline.evaluation.pilot"])
    if args.target == "watch":
        return _run([sys.executable, "scripts/watch_adaption.py", "--polls", str(args.polls)])
    if args.target == "replay":
        from_env = [sys.executable, "-m", "fireline.viz.replay", args.scenario, str(args.seed)]
        return _run(from_env)
    if args.target == "topic":
        sys.path.insert(0, str(ROOT / "src"))
        from fireline.adaption.topics import route
        print("Simulation topic:", route([args.query])[0])
        return 0
    dispatch = {
        "setup": cmd_setup,
        "data": cmd_data,
        "train": cmd_train,
        "simulate": cmd_simulate,
        "evaluate": cmd_evaluate,
        "copilot": cmd_copilot,
        "evidence": cmd_evidence,
        "test": cmd_test,
        "verify": cmd_verify,
        "profile": cmd_profile,
        "all": cmd_all,
    }
    return dispatch[args.target](args)


if __name__ == "__main__":
    raise SystemExit(main())
