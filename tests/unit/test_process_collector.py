"""Unit tests for process collector."""

from pathlib import Path

from sysmon.collectors.process import collect_processes


def _make_stat_line(
    pid: int,
    comm: str,
    state: str,
    utime: int,
    stime: int,
    threads: int,
    starttime: int,
) -> str:
    # Fields after (comm): state(3), ppid(4)..utime(14), stime(15)..threads(20)..starttime(22)
    after = (
        [state]
        + ["0"] * 10
        + [str(utime), str(stime)]
        + ["0"] * 4
        + [str(threads), "0", str(starttime)]
    )
    return f"{pid} ({comm}) " + " ".join(after) + "\n"


def test_collect_processes_handles_parens_and_empty_cmdline(fake_proc: Path) -> None:
    p1 = fake_proc / "101"
    p1.mkdir()
    (p1 / "stat").write_text(
        _make_stat_line(101, "Web Content (1)", "R", 120, 30, 4, 5555),
        encoding="utf-8",
    )
    (p1 / "statm").write_text("1000 250 50 0 0 0 0\n", encoding="utf-8")
    (p1 / "cmdline").write_bytes(b"/usr/bin/firefox\x00--headless\x00")

    p2 = fake_proc / "2"
    p2.mkdir()
    (p2 / "stat").write_text(
        _make_stat_line(2, "kthreadd", "S", 0, 10, 1, 1),
        encoding="utf-8",
    )
    (p2 / "statm").write_text("0 0 0 0 0 0 0\n", encoding="utf-8")
    (p2 / "cmdline").write_bytes(b"")

    # Non-numeric directory should be ignored
    (fake_proc / "sys").mkdir()

    procs = {p.pid: p for p in collect_processes(fake_proc, page_size=4096)}
    assert set(procs.keys()) == {2, 101}
    assert procs[101].name == "Web Content (1)"
    assert procs[101].cmdline == "/usr/bin/firefox --headless"
    assert procs[101].rss_bytes == 250 * 4096
    assert procs[101].threads == 4
    assert procs[101].starttime == 5555

    assert procs[2].cmdline == "[kthreadd]"
