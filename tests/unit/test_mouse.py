from duskit.sensors.mouse import (
    SM_SWAPBUTTON,
    VK_LBUTTON,
    VK_RBUTTON,
    primary_button_down,
)


class FakeUser32:
    def __init__(self, swapped: bool, held: set[int]) -> None:
        self.swapped = swapped
        self.held = held
        self.keys_read: list[int] = []

    def GetSystemMetrics(self, index: int) -> int:
        assert index == SM_SWAPBUTTON
        return int(self.swapped)

    def GetAsyncKeyState(self, key: int) -> int:
        self.keys_read.append(key)
        return -32768 if key in self.held else 0  # high bit set while down


def test_normal_buttons_read_the_left_button_only() -> None:
    api = FakeUser32(False, {VK_LBUTTON})
    assert primary_button_down(api)
    assert api.keys_read == [VK_LBUTTON]
    assert not primary_button_down(FakeUser32(False, {VK_RBUTTON}))
    assert not primary_button_down(FakeUser32(False, set()))


def test_swapped_buttons_read_the_right_physical_button_only() -> None:
    api = FakeUser32(True, {VK_RBUTTON})
    assert primary_button_down(api)
    assert api.keys_read == [VK_RBUTTON]
    assert not primary_button_down(FakeUser32(True, {VK_LBUTTON}))


def test_low_bit_alone_means_not_held() -> None:
    class Pressed(FakeUser32):
        def GetAsyncKeyState(self, key: int) -> int:
            return 1  # "pressed since last call", but not down now

    assert not primary_button_down(Pressed(False, set()))


def test_real_api_returns_a_bool() -> None:
    assert primary_button_down() in (True, False)
