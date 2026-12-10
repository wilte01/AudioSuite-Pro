"""Collect the whole tree under each marker view, one process per view.

``tests/test_pyproject_config.py`` needs a collection of the real tree for the
default selection and for each opt-in marker.  Running each of those as its own
``python -m pytest --collect-only`` pays interpreter startup and the import of
every test module once per view, so 2.1.0 moved all five into a single
interpreter with an in-process ``pytest.main``.

That failed intermittently and silently.  A wedged in-process collection
prints nothing: the Python 3.14 CI leg spent forty minutes at 6% on it and had
to be cancelled, a local 3.14 run parked in the same place, and the guard added
in 2.1.6 later caught a third occurrence with the stack parked inside pytest's
own ``_do_configure`` hook chain.  So the saving is not worth it: each view now
runs in a child of this module, which is the shape that never wedged, keeps
four of the five imports shared through the filesystem cache, and cannot take
the suite with it - a child that stalls hits its deadline, dumps every thread's
stack and exits non-zero, and the caller reports that view by name.

Run as ``python tests/_collect_views.py <output.json>``.  The payload maps each
view to ``{"returncode": int, "stdout": str}``: a failing collection is data,
not an exception, so the caller can quote pytest's own output in its failure
message.

Changed in 2.1.0: initial version - four whole-tree collect-only subprocesses
in ``tests/test_pyproject_config.py`` became one interpreter (~35 s -> ~22 s),
and the ``worker_memory`` view joined the three that were already there.
Changed in 2.1.6: one child process per view, each with a faulthandler deadline
and a parent-side timeout. The single-interpreter version wedged three times in
its in-process ``pytest.main``, once costing a forty-minute cancelled CI leg,
and reported nothing when it did. A child that outlives even its own deadline
is the one case the watchdog cannot narrate, so the parent's bound quotes what
the child wrote instead of discarding it.

Changed in 3.3.1: a view child's output is a file, and the bound watches the
process.  Two full-suite gates stopped here for about twelve minutes and then
carried on, with the child idle and every bound in this file unexpired - a pipe
the child had left in someone else's hands explains exactly that: the wait for
EOF ends only when the last holder exits, so a 10 s bound was measured arriving
at 40 s and no ``timeout`` argument can shorten it.  ``Popen.wait`` watches the
process instead, the kill is bounded, and a view that overran is reported by
name with whatever it wrote.
"""

from __future__ import annotations

import contextlib
import faulthandler
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

#: The marker views to collect, in the order the pytest plugin state settles
#: best: the unfiltered collection first, then each opt-in marker on its own.
VIEWS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("default", ()),
    ("hardware", ("-m", "hardware")),
    ("real_ml", ("-m", "real_ml")),
    ("worker_memory", ("-m", "worker_memory")),
    ("integration", ("-m", "integration")),
)

_BASE_ARGS: tuple[str, ...] = (
    "--collect-only",
    "-q",
    "--no-cov",
    "-p",
    "no:cacheprovider",
)

#: The flag that puts this module into single-view child mode.
_CHILD_FLAG = "--collect-view"

#: A view takes a few seconds; this is the point at which it is wedged, not
#: slow. A child that reaches it dumps every thread's stack and exits non-zero.
_VIEW_DEADLINE_SECONDS = 120

#: The caller's bound on one view child, above the child's own deadline so the
#: child's stack dump arrives first.  Enforced by waiting on the process, never
#: by reading its output: a pipe can be held open by a process the child left
#: behind, and then the wait outlives the bound.
_CHILD_BOUND_SECONDS = _VIEW_DEADLINE_SECONDS + 30

#: How long a killed child may take to disappear before the payload is read
#: anyway; a process that cannot be reaped is reported, not waited for.
_REAP_GRACE_SECONDS = 30

#: The parent's own bound, above five child deadlines, so an unkillable child
#: still fails the caller instead of the runner.
_TOTAL_DEADLINE_SECONDS = 900


def collect_view(name: str) -> dict[str, object]:
    """Collect one marker view in this process.

    Args:
        name: A view name from :data:`VIEWS`.

    Returns:
        ``{"returncode": int, "stdout": str}`` - pytest's exit code and output.
    """
    import pytest

    extra = dict(VIEWS)[name]
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
        code = pytest.main([*_BASE_ARGS, *extra])
    return {"returncode": int(code), "stdout": buffer.getvalue()}


def _timeout_payload(
    name: str, captured: str, bound: float = _CHILD_BOUND_SECONDS
) -> dict[str, object]:
    """Report a child that outlived the caller's bound, quoting what it wrote.

    The child's own deadline normally fires 30 s earlier and exits non-zero, so
    its stack dump arrives through the branch below.  Reaching *this* branch
    means the child could not answer even that - a wedge that also stops the
    faulthandler watchdog, or an exit blocked behind a native call.  That is the
    shape the 3.11 leg showed as total silence, so the captured output is the
    only evidence there will ever be and it must not be dropped: a report that
    says only "did not answer" costs another run to explain.

    Args:
        name: The view whose child overran.
        captured: What the child's output file held when the kill was asked for.
        bound: The bound the child overran, in seconds.

    Returns:
        ``{"returncode": -1, "stdout": str}`` with the child's own output
        appended, innermost-first, as faulthandler writes it.
    """
    message = f"the {name} view did not answer within {bound:g}s"
    output = f"{message}\n{captured}" if captured else message
    return {"returncode": -1, "stdout": output}


def _run_view_child(
    name: str,
    command: list[str],
    log_path: Path,
    bound: float,
) -> dict[str, object]:
    """Run one view child with its output in *log_path*, bounded by *bound*.

    The child writes to a file, and the caller waits on the process instead of
    reading a pipe.  Both halves are needed to make the bound real: a child that
    leaves a process behind holds a pipe's write end open, so a wait that reads
    the pipe ends only when that process does - measured at 40 s for a 10 s
    bound - and the ``timeout`` argument never arrives.  A file has no writer to
    wait for, and ``Popen.wait`` watches the process it started.

    Args:
        name: A view name from :data:`VIEWS`, for the failure message.
        command: The child's command line.
        log_path: Where the child's stdout and stderr are written.
        bound: Seconds to wait before the child is killed.

    Returns:
        The child's payload, or a payload carrying its failure - a bound that
        expired or an unparseable answer is data the caller can quote.
    """
    with log_path.open("w", encoding="utf-8", errors="replace") as sink:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=sink,
            stderr=subprocess.STDOUT,
        )
    overran = False
    try:
        process.wait(timeout=bound)
    except subprocess.TimeoutExpired:
        overran = True
        process.kill()
        try:
            process.wait(timeout=_REAP_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            # An unkillable child is reported by name below, not waited for.
            pass

    output = log_path.read_text(encoding="utf-8", errors="replace")
    if overran:
        return _timeout_payload(name, output, bound)
    if process.returncode == 0:
        try:
            payload = json.loads(output)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            return payload
    return {
        "returncode": process.returncode,
        "stdout": f"the {name} view's child exited {process.returncode}\n{output}",
    }


def _collect_view_in_child(name: str) -> dict[str, object]:
    """Run one view in a child process, so a wedge cannot reach this one.

    Args:
        name: A view name from :data:`VIEWS`.

    Returns:
        The child's payload, or a payload carrying its failure - a timeout or
        an unparseable answer is data the caller's assertion can quote.
    """
    with tempfile.TemporaryDirectory(prefix=f"audiosuite-view-{name}-") as scratch:
        return _run_view_child(
            name,
            [sys.executable, str(Path(__file__).resolve()), _CHILD_FLAG, name],
            Path(scratch) / "view.log",
            _CHILD_BOUND_SECONDS,
        )


def collect_views() -> dict[str, dict[str, object]]:
    """Collect every view, each in its own child process.

    Returns:
        ``{view: {"returncode": int, "stdout": str}}``, in :data:`VIEWS` order.
    """
    return {name: _collect_view_in_child(name) for name, _ in VIEWS}


def _emit_view(name: str) -> int:
    """Child mode: collect one view and write its payload to stdout.

    Exits 0 whenever it produced a payload - pytest's own exit code rides in
    that payload, so the parent reports one shape for "collected, with a
    non-zero code" and reserves a non-zero exit for "did not answer".
    """
    faulthandler.enable()
    faulthandler.dump_traceback_later(_VIEW_DEADLINE_SECONDS, exit=True)
    try:
        payload = collect_view(name)
    finally:
        faulthandler.cancel_dump_traceback_later()
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    sys.stdout.flush()
    return 0


def main(argv: list[str]) -> int:
    """Write the collected views to ``argv[1]``, or collect one view for a caller."""
    if len(argv) == 3 and argv[1] == _CHILD_FLAG:
        return _emit_view(argv[2])
    if len(argv) != 2:
        print("usage: python tests/_collect_views.py <output.json>", file=sys.stderr)
        return 2

    faulthandler.enable()
    faulthandler.dump_traceback_later(_TOTAL_DEADLINE_SECONDS, exit=True)
    try:
        payload = collect_views()
    finally:
        faulthandler.cancel_dump_traceback_later()
    Path(argv[1]).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
