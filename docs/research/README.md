# Research reviews

Four deep-research rounds run before and during the project. Each round has the request that was sent
(`*-prompt.md`) and the report that came back (`*-report.md`). The reports are kept as written, as background: the
decisions the project actually took, and the experiments behind them, are in `docs/process/DECISIONS.md` and
`docs/process/EXPERIMENTS.md`. The requests are lightly edited for reading, and dataset rows are left out
since the data may not be shared.

| # | Topic | Language | Used in |
|---|---|---|---|
| 01 | [First survey](01-first-survey-report.md): framing, EDA, features, models, leakage ([request](01-first-survey-prompt.md)) | Persian | Stage 1 of `PROGRESS.md` |
| 02 | [Framing and prior work](02-framing-and-prior-work-report.md): pickup models, nowcasting, Kaggle and industry work, Iran calendar ([request](02-framing-and-prior-work-prompt.md)) | Persian | Stage 1, Stage 10 (E8, D-014) |
| 03 | [Pickup nowcasting blueprint](03-pickup-nowcasting-blueprint-report.md): as-of snapshots, pipeline, leakage checklist ([request](03-pickup-nowcasting-blueprint-prompt.md)) | English | Stage 1, Stage 10 (E8, D-014) |
| 04 | [Business metrics](04-business-metrics-report.md): which business-oriented evaluation metrics to keep ([request](04-business-metrics-prompt.md)) | Persian | Stage 14, `evaluation.py` |

Claims in the reports are the reports' own; numbers about the data in them were checked against the data
before being used, and several suggestions were tried and rejected (see E8 and D-014).
