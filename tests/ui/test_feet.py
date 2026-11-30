import pytest
from pytestqt.qtbot import QtBot

from duskit.core.animation import BREATH_AMPLITUDE as A
from duskit.core.animation import Pose
from duskit.ui.creature_window import CREATURE_SIZE, FEET_BELOW, CreatureWindow

from .feet import painted_bottom

POSES = [Pose(), Pose(1 - A, 1 + A), Pose(1 + A, 1 - A)]


@pytest.mark.parametrize("dpr", [1.0, 1.25, 1.5, 2.0])
@pytest.mark.parametrize("pose", POSES)
def test_feet_end_feet_below_px_above_window_bottom(
    qtbot: QtBot, dpr: float, pose: Pose
) -> None:
    window = CreatureWindow()
    qtbot.addWidget(window)
    window.set_pose(pose)
    tolerance = 0.0 if dpr == 1.0 else 1.0 / dpr  # one device pixel when scaled
    expected = CREATURE_SIZE - FEET_BELOW
    assert abs(painted_bottom(window, dpr) - expected) <= tolerance


def test_mask_ends_where_painting_ends(qtbot: QtBot) -> None:
    window = CreatureWindow()
    qtbot.addWidget(window)
    assert window.mask().boundingRect().bottom() + 1 == CREATURE_SIZE - FEET_BELOW
