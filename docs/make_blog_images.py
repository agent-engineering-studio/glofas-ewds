"""Draw the figures of the article on glofas-ewds, in Italian and in English.

    uv run --group examples python docs/make_blog_images.py

Offline: everything comes from ``benchmarks/floods.json``, the data of the
flood benchmark (GloFAS 4 reanalysis from Open-Meteo, thresholds from ECMWF).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt

ROOT = Path(__file__).parent.parent
OUT = Path(__file__).parent / "images" / "blog"
LEVELS = {"2": "#f0b429", "5": "#e8590c", "20": "#c92a2a"}
BLUE, ORANGE, GREY = "#1c7ed6", "#e8590c", "#495057"

WORDS = {
    "it": {
        "years": "piena da {} anni",
        "ylabel": "m³/s (media del giorno, modello)",
        "lamone": "Lamone a Faenza, maggio 2023: giorni di pioggia",
        "misa": "Misa a Senigallia, settembre 2022: poche ore di temporale",
        "flood": "i giorni dell'alluvione",
        "long": "piogge di più giorni",
        "flash": "temporali di poche ore",
        "line": "la piena da 2 anni della cella",
        "x": "taglia del fiume: piena da 2 anni della cella, m³/s",
        "y": "picco dell'alluvione nel modello / piena da 2 anni",
        "title": "41 alluvioni note: che cosa ne tiene il modello",
        "senigallia": "Senigallia 2022",
        "faenza": "Faenza, 16 maggio 2023",
    },
    "en": {
        "years": "{}-year flow",
        "ylabel": "m³/s (daily mean, model)",
        "lamone": "Lamone at Faenza, May 2023: days of rain",
        "misa": "Misa at Senigallia, September 2022: a few hours of storm",
        "flood": "the days of the flood",
        "long": "days of wide rain",
        "flash": "a few hours of storm",
        "line": "the 2-year flow of the cell",
        "x": "size of the river: 2-year flow of the cell, m³/s",
        "y": "peak of the flood in the model / 2-year flow",
        "title": "41 known floods: what the model holds of each",
        "senigallia": "Senigallia 2022",
        "faenza": "Faenza, 16 May 2023",
    },
}


def style() -> None:
    plt.rcParams.update(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "font.size": 10,
            "savefig.dpi": 160,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
        }
    )


def panel(ax: Any, flood: dict[str, Any], title: str, w: dict[str, str]) -> None:
    days = [date.fromisoformat(d) for d in flood["days"]]
    values = list(flood["days"].values())
    ax.plot(days, values, color=BLUE, marker="o", ms=3)
    ax.axvspan(
        date.fromisoformat(flood["start"]),
        date.fromisoformat(flood["end"]),
        color="#868e96",
        alpha=0.18,
        label=w["flood"],
    )
    top = max(max(values), flood["thresholds_m3s"]["2"])
    for years, value in flood["thresholds_m3s"].items():
        if value <= top * 1.15:
            ax.axhline(value, color=LEVELS[years], lw=1, ls="--")
            ax.annotate(
                w["years"].format(years),
                (0.99, value),
                xycoords=("axes fraction", "data"),
                ha="right",
                va="bottom",
                fontsize=8,
                color=LEVELS[years],
            )
    ax.set_title(title, fontsize=10)
    ax.set_ylabel(w["ylabel"])
    ax.legend(frameon=False, loc="upper left", fontsize=8)


def two_floods(floods: dict[str, Any], lang: str) -> None:
    w = WORDS[lang]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 3.9))
    panel(axes[0], floods["lamone-2023-05-16"], w["lamone"], w)
    panel(axes[1], floods["misa-2022"], w["misa"], w)
    fig.autofmt_xdate()
    fig.savefig(OUT / f"two-floods-{lang}.png")
    plt.close(fig)


def all_floods(floods: dict[str, Any], lang: str) -> None:
    w = WORDS[lang]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    points: dict[str, tuple[float, float]] = {}
    for kind, colour, marker in (("long", BLUE, "o"), ("flash", ORANGE, "s")):
        xs, ys = [], []
        for flood in floods.values():
            if flood["kind"] != kind:
                continue
            two = flood["thresholds_m3s"]["2"]
            inside = [v for d, v in flood["days"].items() if flood["start"] <= d <= flood["end"]]
            xs.append(two)
            ys.append(max(inside) / two)
            points[flood["id"]] = (two, max(inside) / two)
        ax.scatter(xs, ys, color=colour, marker=marker, label=w[kind], zorder=3)
    ax.axhline(1, color=GREY, lw=1)
    ax.annotate(
        w["line"],
        (0.99, 1),
        xycoords=("axes fraction", "data"),
        ha="right",
        va="bottom",
        fontsize=8,
    )
    for key, flood_id, dx in (
        ("senigallia", "misa-2022", 1.25),
        ("faenza", "lamone-2023-05-16", 1.25),
    ):
        x, y = points[flood_id]
        ax.annotate(w[key], (x, y), xytext=(x * dx, y), va="center", fontsize=8, color=GREY)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(w["x"])
    ax.set_ylabel(w["y"])
    ax.set_title(w["title"])
    ax.legend(frameon=False, loc="lower right")
    fig.savefig(OUT / f"floods-{lang}.png")
    plt.close(fig)


def main() -> None:
    style()
    OUT.mkdir(parents=True, exist_ok=True)
    recorded = json.loads((ROOT / "benchmarks" / "floods.json").read_text())["floods"]
    floods = {f["id"]: f for f in recorded}
    for lang in WORDS:
        two_floods(floods, lang)
        all_floods(floods, lang)
    print(sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
