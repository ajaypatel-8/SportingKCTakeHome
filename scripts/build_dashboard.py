"""Package the league overview as a standalone, offline HTML file."""

from base64 import b64encode

import pandas as pd

from team_strength import paths
from team_strength.visualization.dashboard import league_table


def main():
    folder = paths.OUTPUTS / "ratings"
    market = paths.OUTPUTS / "benchmarks" / "clubs.csv"
    clubs = league_table(
        pd.read_csv(folder / "ratings.csv"),
        pd.read_csv(folder / "history.csv"),
        pd.read_csv(market) if market.exists() else None,
    )
    assets = paths.ROOT / "presentation" / "dashboard"
    clubs["crest"] = [
        "data:image/png;base64," + b64encode(
            (assets / "crests" / f"{team_id}.png").read_bytes()
        ).decode("ascii")
        for team_id in clubs.team_id
    ]
    page = (assets / "index.html").read_text(encoding="utf-8")
    page = page.replace("/* CSS */", (assets / "styles.css").read_text(encoding="utf-8"))
    page = page.replace("/* JS */", (assets / "dashboard.js").read_text(encoding="utf-8"))
    data = clubs.to_json(orient="records", double_precision=6).replace("<", r"\u003c")
    output = paths.OUTPUTS / "SportingKC.html"
    output.write_text(page.replace("<!-- DATA -->", data), encoding="utf-8")
    print(f"{len(clubs)} clubs · {output}")


if __name__ == "__main__":
    main()
