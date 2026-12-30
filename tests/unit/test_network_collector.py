"""Unit tests for network interface collector."""

from pathlib import Path

from sysmon.collectors.network import collect_network


def test_collect_network_parses_interfaces_and_operstate(fake_proc: Path, fake_sys: Path) -> None:
    (fake_proc / "net" / "dev").write_text(
        "Inter-|   Receive                                                |  Transmit\n"
        " face |bytes    packets errs drop fifo frame compressed multicast"
        "|bytes    packets errs drop\n"
        "    lo: 1000      10    0    0    0     0          0         0     "
        "1000      10    0    0\n"
        " wlan0: 500000   400    1    0    0     0          0         0   "
        "120000     200    2    0\n",
        encoding="utf-8",
    )
    oper_dir = fake_sys / "class" / "net" / "wlan0"
    oper_dir.mkdir(parents=True)
    (oper_dir / "operstate").write_text("up\n", encoding="utf-8")

    ifaces = collect_network(fake_proc, fake_sys, include_loopback=False)
    assert len(ifaces) == 1
    assert ifaces[0].name == "wlan0"
    assert ifaces[0].rx_bytes == 500000
    assert ifaces[0].tx_bytes == 120000
    assert ifaces[0].rx_errors == 1
    assert ifaces[0].tx_errors == 2
    assert ifaces[0].operstate == "up"

    ifaces_with_lo = collect_network(fake_proc, fake_sys, include_loopback=True)
    assert len(ifaces_with_lo) == 2
