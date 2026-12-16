"""Use the thesis text fonts at final print size on a 150 mm wide canvas."""
from pathlib import Path

import matplotlib as mpl
from matplotlib import font_manager


def _family(filename: str, system_name: str) -> str:
    font = Path(__file__).resolve().parents[1] / filename
    if font.exists():
        font_manager.fontManager.addfont(str(font))
        return font_manager.FontProperties(fname=font).get_name()
    font_manager.findfont(system_name, fallback_to_default=False)
    return system_name


def use_thesis_fonts() -> None:
    latin = _family("times.ttf", "Times New Roman")
    chinese = _family("fzsong.ttf", "SimSun")
    italic = _family("timesi.ttf", "Times New Roman")
    mpl.rcParams.update({
        "font.family": [latin, chinese],
        "font.size": 10.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 10.5,
        "xtick.labelsize": 10.5,
        "ytick.labelsize": 10.5,
        "legend.fontsize": 10.5,
        "mathtext.fontset": "custom",
        "mathtext.rm": latin,
        "mathtext.it": italic + ":italic",
        "mathtext.bf": latin + ":bold",
        "mathtext.cal": latin,
        "axes.unicode_minus": False,
        "axes.axisbelow": True,
        "pdf.fonttype": 42,
    })
