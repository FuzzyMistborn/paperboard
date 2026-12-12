"""Type scale and fills per bit depth, plus a golden style sheet."""

from custom_components.paperboard.fonts import FONT_DIR
from custom_components.paperboard.pipeline import PanelProfile, render
from custom_components.paperboard.style import SCALE, Theme
from custom_components.paperboard.svg import Svg
from tests.golden_util import assert_golden


def test_pixel_fonts_stay_native() -> None:
    assert Theme().text("s").size == 16
    big = Theme(scale_factor=1.8)
    assert big.text("xs").family == "TRMNL21"  # 12*1.8=21.6 -> nearest native 21
    assert big.text("hero").size == 133


def test_fills_by_depth() -> None:
    assert Theme(bit_depth=1).tint == "dots"
    assert Theme(bit_depth=2).tint.startswith("#")


def _sheet(theme: Theme) -> str:
    svg = Svg(800, 480)
    y = 30
    for name in SCALE:
        style = theme.text(name, bold=True)
        svg.text(16, y, f"{name} {style.family} {style.size}px Söndag 3,1°", style)
        y += style.size + 10
    for i, fill in enumerate((theme.tint, theme.past, theme.estimate, theme.ink)):
        svg.rect(500 + i * 70, 40, 60, 120, fill, stroke="#000", stroke_width=1)
    return str(svg)


def test_style_sheet_golden() -> None:
    assert_golden("style_sheet_1bit", render(_sheet(Theme()), PanelProfile(), FONT_DIR).png)
    assert_golden("style_sheet_2bit",
                  render(_sheet(Theme(bit_depth=2)), PanelProfile(bit_depth=2), FONT_DIR).png)


def test_pixel_fonts_scale_by_whole_multiples():
    """layout-schema.md: pixel fonts never scale fractionally (live render matrix 2026-11-30:
    on a 3.1x panel every pixel label stayed at 21 px, 45 % of its intended size)."""
    from custom_components.paperboard.style import pixel_size

    assert pixel_size(12) == (12, 1) and pixel_size(21) == (21, 1)
    assert pixel_size(16 * 1.8) == (16, 2)  # 28.8 -> 32 (TRMNL16 x2), not 21
    assert pixel_size(12 * 3.1) == (12, 3)  # 37.2 -> 36
    t = Theme(scale_factor=3.1).text("xs")
    assert (t.family, t.size) == ("TRMNL12", 36)
    assert Theme().text("s").size == 16  # the OG is unchanged


def test_semibold_offset_is_one_font_pixel():
    from custom_components.paperboard.fonts import pixel_unit
    from custom_components.paperboard.svg import Svg

    assert pixel_unit("TRMNL16", 16) == 1 and pixel_unit("TRMNL16", 48) == 3
    svg = Svg(100, 100)
    svg.text(10, 10, "x", Theme(scale_factor=3).text("s"))
    assert 'x="10"' in str(svg) and 'x="13"' in str(svg)


def test_small_text_switches_to_inter_below_the_smallest_pixel_font():
    """B-136: on a 400x240 panel (scale 0.5) pixel text cannot shrink, so it is Inter."""
    small = Theme(scale_factor=0.5)
    assert small.text("xs").family == "Inter" and small.text("xs").size == 8  # floor
    assert small.text("m").family == "Inter" and small.text("m").size == 10
    assert small.text("s", bold=True).weight == 700
    # 792x528 (scale 0.99) is within 10 % of 12 px: it keeps the pixel font.
    assert Theme(scale_factor=0.99).text("xs").family == "TRMNL12"
    assert Theme().text("xs").family == "TRMNL12"
