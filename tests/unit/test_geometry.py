from duskit.core.geometry import (
    Placement,
    Rect,
    ScreenInfo,
    clamp,
    clamp_x,
    distance_to,
    ground_y,
    nearest_screen,
    place_on_ground,
)

MAIN = ScreenInfo(Rect(0, 0, 1920, 1080), Rect(0, 0, 1920, 1040))
LEFT = ScreenInfo(Rect(-1280, 0, 1280, 1024), Rect(-1280, 0, 1280, 984))


def test_rect_edges_are_exclusive() -> None:
    r = Rect(-10, 5, 20, 30)
    assert (r.right, r.bottom) == (10, 35)


def test_ground_is_first_row_below_work_area() -> None:
    assert ground_y(MAIN.available) == 1040


def test_clamp_and_empty_range() -> None:
    assert clamp(5, 0, 10) == 5
    assert clamp(-5, 0, 10) == 0
    assert clamp(50, 0, 10) == 10
    assert clamp(5, 3, 1) == 3


def test_clamp_x_negative_and_wider_than_area() -> None:
    assert clamp_x(-5000, 100, LEFT.available) == -1280
    assert clamp_x(5000, 100, LEFT.available) == -100
    assert clamp_x(7, 3000, MAIN.available) == 0


def test_distance_inside_beside_and_diagonal() -> None:
    r = Rect(0, 0, 10, 10)
    assert distance_to(5, 5, r) == 0
    assert distance_to(13, 5, r) == 3
    assert distance_to(13, 14, r) == 5


def test_nearest_screen() -> None:
    assert nearest_screen(10, 10, []) is None
    assert nearest_screen(-100, 500, [MAIN, LEFT]) == 1
    assert nearest_screen(100, 500, [MAIN, LEFT]) == 0
    assert nearest_screen(-3000, 0, [MAIN, LEFT]) == 1  # unplugged: closest wins


def test_place_stands_on_ground_with_inset() -> None:
    p = place_on_ground(300, 0, 112, 112, 2, [MAIN])
    assert p == Placement(300, 1040 + 2 - 112, 0)


def test_place_work_area_change_keeps_x_clamped() -> None:
    shrunk = ScreenInfo(MAIN.geometry, Rect(0, 0, 1000, 1080))
    p = place_on_ground(1500, 900, 112, 112, 2, [shrunk])
    assert p is not None and p.x == 1000 - 112


def test_place_moves_to_remaining_screen_when_one_unplugged() -> None:
    p = place_on_ground(-600, 800, 112, 112, 2, [MAIN])
    assert p == Placement(0, 1040 + 2 - 112, 0)


def test_place_without_screens_is_none() -> None:
    assert place_on_ground(0, 0, 10, 10, 2, []) is None


def test_place_on_negative_screen() -> None:
    p = place_on_ground(-700, 0, 100, 100, 0, [MAIN, LEFT])
    assert p == Placement(-700, 984 - 100, 1)
