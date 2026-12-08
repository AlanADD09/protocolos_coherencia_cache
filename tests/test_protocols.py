from pathlib import Path

import pytest

from coherencia_cache.cache import Config, State
from coherencia_cache.simulator import Simulator
from coherencia_cache.trace import Access, Operation, read_trace
from coherencia_cache.verifier import CoherenceError

TRACES = Path(__file__).parent / "traces"
FIELDS = [
    "aciertos",
    "fallos",
    "busrd",
    "busrdx",
    "busupgr",
    "intervenciones",
    "invalidaciones",
    "act_memoria",
    "writebacks",
    "trafico_bytes",
]
EXPECTED = [
    ("t1", "MSI", (2, 6, 4, 2, 1, 3, 4, 3, 0, 220)),
    ("t2", "MSI", (3, 1, 1, 0, 1, 0, 0, 0, 0, 40)),
    ("t3a", "MSI", (0, 8, 0, 8, 0, 7, 7, 7, 0, 288)),
    ("t3b", "MSI", (6, 2, 0, 2, 0, 0, 0, 0, 0, 72)),
    ("t4", "MSI", (1, 6, 5, 1, 1, 1, 0, 1, 1, 256)),
    ("t1", "MESI", (2, 6, 4, 2, 1, 3, 4, 3, 0, 220)),
    ("t2", "MESI", (3, 1, 1, 0, 0, 0, 0, 0, 0, 36)),
    ("t3a", "MESI", (0, 8, 0, 8, 0, 7, 7, 7, 0, 288)),
    ("t3b", "MESI", (6, 2, 0, 2, 0, 0, 0, 0, 0, 72)),
    ("t4", "MESI", (1, 6, 5, 1, 0, 1, 0, 1, 1, 252)),
    ("t1", "MOESI", (2, 6, 4, 2, 1, 4, 4, 0, 0, 220)),
    ("t2", "MOESI", (3, 1, 1, 0, 0, 0, 0, 0, 0, 36)),
    ("t3a", "MOESI", (0, 8, 0, 8, 0, 7, 7, 0, 0, 288)),
    ("t3b", "MOESI", (6, 2, 0, 2, 0, 0, 0, 0, 0, 72)),
    ("t4", "MOESI", (1, 6, 5, 1, 0, 1, 0, 0, 2, 288)),
]


@pytest.mark.parametrize("trace,protocol,expected", EXPECTED)
def test_reference_counts(trace, protocol, expected):
    simulator = Simulator(Config(3, 1024, 32), protocol)
    simulator.run(read_trace(TRACES / f"{trace}.txt", 3))
    totals = simulator.metrics.totals()
    assert tuple(totals[key] for key in FIELDS) == expected


def test_t1_values_sources_and_no_data_alias():
    simulator = Simulator(Config(3, 1024, 32), "MSI")
    steps = simulator.run(read_trace(TRACES / "t1.txt", 3), capture=True)
    assert [step.value for step in steps if step.access.operation == "R"] == [0, 0, 10, 20, 30]
    assert steps[4].source == "memoria"
    assert steps[0].after == (State.S, State.I, State.I)
    p0, p2 = simulator.caches[0].find(0x40), simulator.caches[2].find(0x40)
    assert p0 is not None and p2 is not None
    assert p0.data is not p2.data


def test_t4_eviction_addresses_and_values():
    simulator = Simulator(Config(3, 1024, 32), "MSI")
    steps = simulator.run(read_trace(TRACES / "t4.txt", 3), capture=True)
    assert steps[2].evicted_base == 0x40
    assert steps[5].evicted_base == 0x440 and steps[5].writeback
    assert steps[3].value == 5 and steps[3].source == "memoria"
    assert steps[6].value == 9 and steps[6].source == "memoria"


@pytest.mark.parametrize("protocol", ["MSI", "MESI", "MOESI"])
def test_missing_invalidation_detected_at_t1_step_five(monkeypatch, protocol):
    simulator = Simulator(Config(3, 1024, 32), protocol)
    original = type(simulator.protocol).snoop

    def defective(self, state, message):
        if message == "BusRdX" and state == State.S:
            return state
        return original(self, state, message)

    monkeypatch.setattr(type(simulator.protocol), "snoop", defective)
    with pytest.raises(CoherenceError, match="Acceso 5.*un solo escritor"):
        simulator.run(read_trace(TRACES / "t1.txt", 3))


def test_moesi_owner_transfers_and_upgrades_without_memory_update():
    simulator = Simulator(Config(3, 1024, 32), "MOESI")
    steps = simulator.run(
        [
            Access(0, Operation.WRITE, 0x40, 8),
            Access(1, Operation.READ, 0x40),
            Access(2, Operation.READ, 0x40),
            Access(0, Operation.WRITE, 0x40, 9),
        ],
        capture=True,
    )
    assert steps[1].after == (State.O, State.S, State.I)
    assert steps[2].source == "caché P0" and steps[2].value == 8
    assert steps[3].message == "BusUpgr" and steps[3].hit
    assert steps[3].after == (State.M, State.I, State.I)
    assert simulator.memory.read(0x40) == 0
    assert simulator.metrics.interventions == 2
    assert simulator.metrics.memory_updates == 0


def test_moesi_shared_writer_invalidates_owner_without_transferring_data():
    simulator = Simulator(Config(3, 1024, 32), "MOESI")
    simulator.run(
        [
            Access(0, Operation.WRITE, 0x40, 8),
            Access(1, Operation.READ, 0x40),
        ]
    )
    step = simulator.step(Access(1, Operation.WRITE, 0x40, 9))
    assert step is not None and step.after == (State.I, State.M, State.I)
    assert step.source == "local" and step.invalidations == 1
    assert simulator.metrics.interventions == 1


def test_moesi_t1_and_t4_providers():
    simulator = Simulator(Config(3, 1024, 32), "MOESI")
    steps = simulator.run(read_trace(TRACES / "t1.txt", 3), capture=True)
    assert steps[4].source == "caché P0" and steps[4].transferred == 10
    assert steps[7].after == (State.S, State.I, State.O)
    simulator = Simulator(Config(3, 1024, 32), "MOESI")
    steps = simulator.run(read_trace(TRACES / "t4.txt", 3), capture=True)
    assert steps[2].writeback and steps[2].evicted_base == 0x40
    assert steps[3].source == "memoria" and steps[3].value == 5
    assert steps[6].source == "memoria" and steps[6].value == 9


def test_lost_writeback_detected_on_outgoing_block(monkeypatch):
    simulator = Simulator(Config(3, 1024, 32), "MOESI")
    simulator.step(Access(0, Operation.WRITE, 0x40, 8))
    monkeypatch.setattr(simulator.memory, "write_block", lambda base, data: None)
    with pytest.raises(CoherenceError, match="bloque 0x0040.*memoria al día"):
        simulator.step(Access(0, Operation.READ, 0x440))
