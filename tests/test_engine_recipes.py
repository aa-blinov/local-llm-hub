"""What an engine installs, and what removing it is allowed to take with it.

An engine is installed into the panel's own Python, next to the panel's own code, so a recipe is a
package manager command running in an environment that the person did not build for that program.
Two rules keep it from becoming somebody else's problem: a program is installed from where its own
project publishes it (a name on PyPI, or a repository pinned to a full commit, never a tag), and
removing an engine removes what that engine installed and nothing else.
"""
import json
import re
from pathlib import Path

REGISTRY = Path(__file__).resolve().parent.parent / "config" / "registry.json"
ENGINES = json.loads(REGISTRY.read_text(encoding="utf-8"))["engines"]

PINNED = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*==[^\s]+$")
COMMIT = re.compile(r"^git\+[^\s@]+@[0-9a-f]{40}$")


def pip_recipes():
    for key, engine in ENGINES.items():
        install = engine.get("install") or {}
        if install.get("kind") == "pip":
            yield key, install


def test_a_pip_spec_is_an_exact_version_or_a_pinned_commit():
    for key, install in pip_recipes():
        spec = install.get("spec") or ""
        assert PINNED.match(spec) or COMMIT.match(spec), f"{key}: {spec} is not pinned"


def test_every_source_recipe_is_pinned_to_a_full_commit():
    for key, engine in ENGINES.items():
        install = engine.get("install") or {}
        if install.get("kind") == "source":
            assert re.fullmatch(r"[0-9a-f]{40}", install.get("commit", "")), key


def test_removing_an_engine_takes_only_what_it_installed():
    for key, install in pip_recipes():
        spec = install.get("spec") or ""
        installed = set(install.get("packages") or [])
        installed.add(re.split(r"[\[<>=!~ ]", spec, maxsplit=1)[0])
        removed = set((ENGINES[key].get("uninstall") or {}).get("packages") or [])
        assert removed <= installed, f"{key}: removes {sorted(removed - installed)}, which it never installed"


def test_the_mlx_engine_is_not_a_fork_of_its_own():
    # The record names what its project publishes: a fork pinned to a tag was installed here once, and
    # it dragged torch and torchvision into the panel's interpreter with it.
    install = ENGINES["mlx"]["install"]
    assert install["kind"] == "pip"
    assert not install.get("spec", "").startswith("git+")
    assert not install.get("packages")
