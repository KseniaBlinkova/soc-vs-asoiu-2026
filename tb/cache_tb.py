"""Block refill, replacement, reset and error checks for the Lab 7 cache."""
import cocotb
from cocotb.triggers import Timer


def word(address):
    return (0x123456 ^ (address * 0x101)) & 0xFFFFFF


async def tick(dut):
    dut.clk.value = 0
    await Timer(5, unit="ns")
    dut.clk.value = 1
    await Timer(5, unit="ns")


async def reset(dut):
    dut.reset.value = 1
    dut.request.value = 0
    dut.rom_ready.value = 0
    dut.rom_error.value = 0
    dut.rom_data.value = 0
    await tick(dut)
    dut.reset.value = 0


async def fetch(dut, address, *, miss, error_word=None):
    dut.address.value = address
    dut.request.value = 1
    transactions = []
    pending = None
    dut.rom_ready.value = 0
    dut.rom_error.value = 0
    for cycle in range(40):
        dut.clk.value = 0
        await Timer(5, unit="ns")
        response = bool(int(dut.ready.value))
        if response:
            assert bool(int(dut.error.value)) == (error_word is not None)
            if error_word is None:
                assert int(dut.data.value) == word(address)
        if int(dut.rom_request.value):
            assert pending is None, "overlapping ROM reads"
            rom_address = int(dut.rom_address.value)
            transactions.append(rom_address)
            pending = [rom_address, 3]
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.rom_ready.value = 0
        dut.rom_error.value = 0
        if pending:
            pending[1] -= 1
            if pending[1] == 0:
                dut.rom_data.value = word(pending[0])
                dut.rom_error.value = pending[0] == error_word
                dut.rom_ready.value = 1
                pending = None
        if response:
            dut.request.value = 0
            dut.rom_ready.value = 0
            expected = [] if not miss else [address & ~1, address | 1]
            if error_word == (address & ~1):
                expected = expected[:1]
            assert transactions == expected, (transactions, expected)
            return
    raise AssertionError("cache request timed out")


@cocotb.test()
async def fills_both_words_replaces_tags_and_rejects_errors(dut):
    await reset(dut)
    await fetch(dut, 1, miss=True)       # Odd requested word, aligned refill.
    await fetch(dut, 0, miss=False)      # Neighbour already cached.
    await fetch(dut, 1, miss=False)
    await fetch(dut, 0x20, miss=True)    # Same index, different tag.
    await fetch(dut, 0x21, miss=False)
    await fetch(dut, 0, miss=True)      # Replaced tag must miss.
    await reset(dut)
    await fetch(dut, 0, miss=True)      # Reset clears valid bits.
    await fetch(dut, 0x22, miss=True, error_word=0x23)
    await fetch(dut, 0x22, miss=True)   # Partial line must remain invalid.
    await fetch(dut, 0x24, miss=True, error_word=0x24)
    await fetch(dut, 0x24, miss=True)


@cocotb.test()
async def reset_cancels_inflight_refill(dut):
    await reset(dut)
    dut.address.value = 7
    dut.request.value = 1
    await tick(dut)
    assert int(dut.miss_pending.value)
    await reset(dut)
    assert not int(dut.miss_pending.value)
    await fetch(dut, 7, miss=True)
