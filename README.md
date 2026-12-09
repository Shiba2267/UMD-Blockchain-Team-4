# UMD Blockchain Team 4

Research on Polymarket's weekly music-chart markets: can public stream data predict "#1 song on Spotify" better
than the market price does?

**Result: no tradeable edge found; the recommendation is not to trade.** The full write-up is
[`strategy/report/REPORT.md`](strategy/report/REPORT.md).

## Folders

| Folder | What it is | Start with |
|---|---|---|
| [`strategy/`](strategy/) | The research: data audit, repaired datasets, backtest harness, three probability models, adversarial review, frozen rule, sealed holdout, final report | [`strategy/README.md`](strategy/README.md) |
| [`polymarket-history/`](polymarket-history/) | First pull of Polymarket price history for the weekly #1/#2 song markets, and the team's hypotheses (`Hypothesis`) | its `README.md` |
| [`YoutubeSpotify-data/`](YoutubeSpotify-data/) | Daily Spotify stream and YouTube view history for top songs | its `README.md` |
| [`liveFetcher/`](liveFetcher/) | First version of a live chart collector | `liveFetcher/charts/README.md` |

## Reading order

1. [`strategy/report/REPORT.md`](strategy/report/REPORT.md) - what was tested and the answer (section 1 is the summary).
2. [`strategy/audit/00_data_audit_summary.md`](strategy/audit/00_data_audit_summary.md) - what the data can and cannot support.
3. [`strategy/README.md`](strategy/README.md) - map of the code and the commands to re-run each stage.
