import pytest

from coherencia_cache.cache import Cache, Config, State
from coherencia_cache.memory import Memory


@pytest.mark.parametrize(
    "address,expected",
    [
        (0x40, (2, 2, 0, 0, 0, 0x40)),
        (0x44, (2, 2, 0, 4, 1, 0x40)),
        (0x104, (8, 8, 0, 4, 1, 0x100)),
        (0x120, (9, 9, 0, 0, 0, 0x120)),
        (0x440, (34, 2, 1, 0, 0, 0x440)),
    ],
)
def test_address_mapping_and_outgoing_base(address, expected):
    cache = Cache(Config(3, 1024, 32))
    location = cache.locate(address)
    assert (
        location.block,
        location.index,
        location.tag,
        location.offset,
        location.word,
        location.base,
    ) == expected
    cache.lines[location.index].tag = location.tag
    assert cache.base(location.index) == expected[-1]


@pytest.mark.parametrize(
    "args", [(1, 1024, 32), (17, 1024, 32), (2, 16, 32), (2, 1000, 32), (2, 1024, 0), (2, 1024, 6)]
)
def test_invalid_configuration(args):
    with pytest.raises(ValueError):
        Config(*args)


def test_invalid_state_is_not_present_and_non_power_of_two_sizes_work():
    cache = Cache(Config(2, 120, 12))
    line = cache.lines[2]
    line.tag = 0
    assert cache.find(24) is None
    line.state = State.S
    assert cache.find(24) is line


def test_memory_blocks_do_not_alias():
    memory = Memory(8)
    values = [5, 9]
    memory.write_block(0, values)
    values[0] = 0
    copy = memory.block(0)
    copy[1] = 0
    assert memory.block(0) == [5, 9]
