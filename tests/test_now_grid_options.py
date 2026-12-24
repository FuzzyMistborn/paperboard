"""now_grid text-size options and the bundled larger-text example layout."""

import shutil
from pathlib import Path

import custom_components.paperboard.widget_registry  # noqa: F401
from custom_components.paperboard.compose import render_spec
from custom_components.paperboard.fonts import load_fonts
from custom_components.paperboard.layout_file import load_all
from custom_components.paperboard.style import Theme
from custom_components.paperboard.text import Measurer
from tests.test_layout_tidslinjen import owner_snapshot

EXAMPLE = Path(__file__).parent.parent / "docs/examples/almanac_large.yaml"


def _svg(spec) -> str:
    notes: list[str] = []
    out = render_spec(spec, owner_snapshot(), Measurer(load_fonts()), Theme(), notes)
    assert notes == []
    return str(out)


def test_example_layout_loads_and_renders(tmp_path: Path) -> None:
    shutil.copy(EXAMPLE, tmp_path / "almanac_large.yaml")
    result = load_all(tmp_path)
    assert "almanac_large" in result.layouts
    large = _svg(result.layouts["almanac_large"])
    default = _svg(result.layouts["almanackan"])
    assert large != default
    # the grid's captions are drawn at 16 px instead of 12 px
    assert 'font-size="16"' in large

