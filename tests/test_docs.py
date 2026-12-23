"""The documentation must name things that exist.

The README carried six references to expected_collisions() after 1.0.0
removed it, including a runnable `from compactref import expected_collisions`
that would have raised ImportError for anyone who copied it. Prose drifts
away from code silently; this makes it fail loudly.

An earlier version of this file could not have caught that. It skipped any
name it did not already recognise -- which is precisely every name that
would be stale -- and then asserted that what remained existed, which was
true by construction. A test that cannot fail is worse than no test: it
reads as coverage.

So these check four things that can genuinely fail:

1. Every name the README imports from compactref exists. This is the bug
   above: a copied snippet must not raise ImportError.
2. Every method the README calls on a scheme exists.
3. No removed name is recommended, outside the sentence saying it is gone.
4. Every Python block runs, top to bottom, as a reader would paste it. The
   SQLAlchemy example named only things that exist and still raised on the
   line that declared its table.

The first three do not try to prove that every call is one of ours. The
examples call SQLAlchemy, zoneinfo and the caller's own code, and an
allowlist of everything foreign would need updating whenever an example
grew a line -- brittle in the direction of noise, which teaches people to
ignore the test.
"""

from __future__ import annotations

import pathlib
import re
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import compactref
from compactref import CompactRef


README = pathlib.Path(__file__).parent.parent / "README.md"

# Named in the README only to say they are gone. They must NOT exist.
REMOVED = {"expected_collisions", "verify_reference"}


def readme() -> str:
    return README.read_text(encoding="utf-8")


# Blocks that are fragments by design, each named by a line only it has.
NOT_RUNNABLE = {
    "reference: Mapped[str] = mapped_column(\n    String(orders": (
        "one column, out of the class that holds it"
    ),
    "raise ImproperlyConfigured(error)": "Django settings and a view's body",
    "# before (0.4.0, 0.5.0)": "shows the call that 1.0.0 removed",
}


def run_the_readme() -> dict[str, Any]:
    """Run every Python block in order, sharing one namespace.

    Shared, because later blocks use names that earlier ones define, as a
    reader going top to bottom would.
    """
    text = readme()
    namespace: dict[str, Any] = {"__name__": "readme"}
    skipped = set()

    for match in re.finditer(r"^```python\n(.*?)^```", text, re.M | re.S):
        block = match.group(1)
        fragment = [marker for marker in NOT_RUNNABLE if marker in block]
        if fragment:
            skipped.update(fragment)
            continue

        # Padded so a traceback points at the README's own line number.
        # dont_inherit, or this file's __future__ import would apply.
        line = text.count("\n", 0, match.start(1))
        code = compile(
            "\n" * line + block, str(README), "exec", dont_inherit=True
        )
        exec(code, namespace)

    assert skipped == set(NOT_RUNNABLE), "a skipped block is gone; drop it"

    return namespace


def imported_from_compactref() -> set[str]:
    """Every name the README imports from the package.

    Two spellings, and the second must not be allowed to run past its
    closing bracket into the next statement:

        from compactref import CompactRef
        from compactref import (
            CompactRef,
            generate_reference,
        )
    """
    text = readme()
    names: set[str] = set()

    # from compactref import a, b, c
    for match in re.finditer(r"from compactref import ([^(\n]+)$", text, re.M):
        names |= {n.strip() for n in match.group(1).split(",") if n.strip()}

    # from compactref import (\n a,\n b,\n )
    for match in re.finditer(r"from compactref import \(([^)]*)\)", text):
        names |= {n.strip() for n in match.group(1).split(",") if n.strip()}

    return names


def methods_called_on_a_scheme() -> set[str]:
    """Every method the README calls on something built from CompactRef.

    Finds the variables assigned a CompactRef, then what is called on them.
    """
    text = readme()

    schemes = set(re.findall(r"^(\w+)\s*=\s*CompactRef\(", text, re.MULTILINE))
    schemes |= set(
        re.findall(r"^(\w+)\s*=\s*CompactRef\($", text, re.MULTILINE)
    )

    called: set[str] = set()
    for scheme in schemes:
        called |= set(re.findall(rf"\b{scheme}\.(\w+)", text))

    return called


def test_the_readme_imports_only_names_that_exist() -> None:
    """A copied snippet must not raise ImportError.

    This is the check that would have caught expected_collisions(): the
    README imported it in a runnable block after 1.0.0 removed it.
    """
    public = set(compactref.__all__)
    imported = imported_from_compactref()

    assert imported, "the README imports nothing from compactref?"

    for name in sorted(imported):
        assert name in public, (
            f"README has `from compactref import {name}`, which is not "
            f"exported. Anyone copying that block gets an ImportError."
        )
        assert hasattr(compactref, name), (
            f"{name} is in __all__ but not importable"
        )


def test_the_readme_calls_only_methods_a_scheme_has() -> None:
    """`orders.verifyy(...)` should fail the build, not the reader."""
    attributes = {name for name in dir(CompactRef) if not name.startswith("_")}
    called = methods_called_on_a_scheme()

    assert called, "the README calls nothing on a scheme?"

    for name in sorted(called):
        assert name in attributes, (
            f"README calls scheme.{name}(), which CompactRef does not have"
        )


def test_the_readme_recommends_no_function_that_was_removed() -> None:
    """Except where it is telling you they were removed."""
    lines = readme().splitlines()

    for name in REMOVED:
        assert not hasattr(compactref, name), f"{name} is back?"

        for index, line in enumerate(lines):
            if name not in line:
                continue

            # Allowed only where the surrounding lines say it is gone — the
            # sentence announcing the removal, or the `# before` half of a
            # migration snippet, whose marker sits on the line above.
            context = " ".join(lines[max(0, index - 2) : index + 2]).lower()
            explains_removal = any(
                word in context
                for word in ("removed", "gone", "before", "deprecated")
            )

            assert explains_removal, (
                f"README line still uses the removed {name}(): {line.strip()}"
            )


@pytest.mark.parametrize(
    "name",
    [
        "collision_probability",
        "expected_colliding_pairs",
        "expected_rejected_inserts",
        "max_references",
        "suffix_length_for",
    ],
)
def test_the_sizing_table_names_the_real_functions(name: str) -> None:
    # The table in "Choosing a suffix length" is the answer to "which of
    # these do I want". If it names something that does not exist, it is
    # worse than no table.
    assert hasattr(compactref, name)
    assert f"`{name}()`" in readme()


def test_every_python_block_in_the_readme_runs() -> None:
    assert "create_order" in run_the_readme()


def test_the_readme_order_example_works_against_a_database() -> None:
    """Defining create_order() proves little. Call it."""
    example = run_the_readme()
    order_class = example["Order"]
    scheme = example["ORDERS"]

    engine = create_engine("sqlite://")
    order_class.metadata.create_all(engine)

    with Session(engine) as session:
        order = example["create_order"](session, "a")
        session.commit()

        # The row alone is enough to derive the reference again.
        assert order.reference == scheme.generate(
            order.id, generated_at=order.created_at, attempt=order.attempt
        )

        # A duplicate id is reported as one, not as an exhausted suffix.
        session.expunge_all()
        with pytest.raises(IntegrityError):
            example["create_order"](session, "a")

    engine.dispose()
