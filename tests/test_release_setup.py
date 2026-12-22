"""Ensure the public setup command retains a reproducible dependency set."""

import tomllib
from packaging.requirements import Requirement

from fireline.blackout.data import ROOT


def test_requirements_pinned_and_consistent():
    pins = {}
    for name in ("requirements.txt", "requirements-a.txt", "requirements-b.txt"):
        for line in (ROOT / name).read_text(encoding="utf8").splitlines():
            if not line or line.startswith(("#", "-r ")):
                continue
            package = Requirement(line)
            (spec,) = package.specifier
            assert spec.operator == "==" and "*" not in spec.version
            assert package.name not in pins
            pins[package.name] = spec.version
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]
    for line in project["dependencies"] + project["optional-dependencies"]["dev"]:
        package = Requirement(line)
        assert str(package.specifier) == "==" + pins[package.name]
