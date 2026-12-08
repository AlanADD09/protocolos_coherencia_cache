import pytest

from coherencia_cache.cache import Cache, Config, State
from coherencia_cache.memory import Memory
from coherencia_cache.verifier import CoherenceError, Verifier


def checker():
    return Verifier([Cache(Config(2, 32, 8)) for _ in range(2)], Memory(8))


@pytest.mark.parametrize(
    "states,rule",
    [
        ((State.M, State.S), "un solo escritor"),
        ((State.O, State.O), "un solo dueño"),
    ],
)
def test_exclusivity_failure_has_context(states, rule):
    verifier = checker()
    for cache, state in zip(verifier.caches, states, strict=True):
        cache.lines[0].state = state
    with pytest.raises(CoherenceError, match=rule) as error:
        verifier.check(5, 0)
    assert "Acceso 5" in str(error.value)
    assert "P0:" in str(error.value) and "P1:" in str(error.value)


def test_stale_memory_allowed_only_with_owner():
    verifier = checker()
    verifier.reference[0] = 9
    line = verifier.caches[0].lines[0]
    line.state, line.data = State.O, [9, 0]
    verifier.check(1, 0)
    line.state = State.I
    with pytest.raises(CoherenceError, match="memoria al día"):
        verifier.check(2, 0)


def test_copies_and_read_use_independent_reference():
    verifier = checker()
    line = verifier.caches[0].lines[0]
    line.state, line.data = State.M, [0, 7]
    with pytest.raises(CoherenceError, match="copias al día"):
        verifier.check(1, 0)
    with pytest.raises(CoherenceError, match="lectura correcta"):
        verifier.check_read(1, 4, 7)
