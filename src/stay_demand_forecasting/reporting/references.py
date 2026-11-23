"""Scientific and industry sources cited by the technical report.

Every entry was checked against its DOI record on Crossref or against the page itself. The report cites them with
``cite("key", …)``; a source gets its number the first time it is cited, so numbers read in order down the report,
and the list at the end holds only what was cited. An unknown key raises ``KeyError`` while the report renders.
"""

from __future__ import annotations

from dataclasses import dataclass

from markupsafe import Markup, escape


@dataclass(frozen=True)
class Reference:
    key: str
    text: str  # authors (year). title. venue.
    url: str


REFERENCES: tuple[Reference, ...] = (
    # problem framing: pickup, nowcasting, search as a leading signal
    Reference(
        "weatherford2003",
        "Weatherford, L. R., & Kimes, S. E. (2003). A comparison of forecasting methods for hotel revenue management. "
        "International Journal of Forecasting, 19(3), 401–415.",
        "https://doi.org/10.1016/S0169-2070(02)00011-0",
    ),
    Reference(
        "talluri2004",
        "Talluri, K. T., & van Ryzin, G. J. (2004). The Theory and Practice of Revenue Management. Springer.",
        "https://doi.org/10.1007/b139000",
    ),
    Reference(
        "pereira2016",
        "Pereira, L. N. (2016). An introduction to helpful forecasting methods for hotel revenue management. "
        "International Journal of Hospitality Management, 58, 13–23.",
        "https://doi.org/10.1016/j.ijhm.2016.07.003",
    ),
    Reference(
        "mack1993",
        "Mack, T. (1993). Distribution-free calculation of the standard error of chain ladder reserve estimates. "
        "ASTIN Bulletin, 23(2), 213–225.",
        "https://doi.org/10.2143/AST.23.2.2005092",
    ),
    Reference(
        "hohle2014",
        "Höhle, M., & an der Heiden, M. (2014). Bayesian nowcasting during the STEC O104:H4 outbreak in Germany, 2011. "
        "Biometrics, 70(4), 993–1002.",
        "https://doi.org/10.1111/biom.12194",
    ),
    Reference(
        "choi2012",
        "Choi, H., & Varian, H. (2012). Predicting the present with Google Trends. Economic Record, 88(s1), 2–9.",
        "https://doi.org/10.1111/j.1475-4932.2012.00809.x",
    ),
    Reference(
        "pan2012",
        "Pan, B., Wu, D. C., & Song, H. (2012). Forecasting hotel room demand using search engine data. "
        "Journal of Hospitality and Tourism Technology, 3(3), 196–210.",
        "https://doi.org/10.1108/17579881211264486",
    ),
    # data and tools
    Reference(
        "runfola2020",
        "Runfola, D., et al. (2020). geoBoundaries: A global database of political administrative boundaries. "
        "PLOS ONE, 15(4), e0231866.",
        "https://doi.org/10.1371/journal.pone.0231866",
    ),
    Reference(
        "holidays",
        "vacanza/holidays: Open World Holidays Framework (python-holidays), country IR.",
        "https://github.com/vacanza/holidays",
    ),
    Reference(
        "harris2020",
        "Harris, C. R., et al. (2020). Array programming with NumPy. Nature, 585, 357–362.",
        "https://doi.org/10.1038/s41586-020-2649-2",
    ),
    Reference("polars", "Polars user guide (DataFrame library in Rust with a Python API).", "https://docs.pola.rs/"),
    # leakage
    Reference(
        "kaufman2012",
        "Kaufman, S., Rosset, S., Perlich, C., & Stitelman, O. (2012). Leakage in data mining: Formulation, detection, "
        "and avoidance. ACM Transactions on Knowledge Discovery from Data, 6(4), 15:1–15:21.",
        "https://doi.org/10.1145/2382577.2382579",
    ),
    Reference(
        "kapoor2023",
        "Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. "
        "Patterns, 4(9), 100804.",
        "https://doi.org/10.1016/j.patter.2023.100804",
    ),
    # features and sharing across cities
    Reference(
        "airbnb_geo",
        "Airbnb Engineering & Data Science (2026). When history fails you, borrow from geography.",
        "https://airbnb.tech/data/when-history-fails-you-borrow-from-geography/",
    ),
    Reference(
        "ke2017",
        "Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A highly "
        "efficient gradient boosting decision tree. Advances in Neural Information Processing Systems 30.",
        "https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html",
    ),
    Reference(
        "fisher1958",
        "Fisher, W. D. (1958). On grouping for maximum homogeneity. Journal of the American Statistical Association, "
        "53(284), 789–798.",
        "https://doi.org/10.1080/01621459.1958.10501479",
    ),
    Reference(
        "lgbm_categorical",
        "LightGBM documentation: Optimal split for categorical features.",
        "https://lightgbm.readthedocs.io/en/latest/Features.html#optimal-split-for-categorical-features",
    ),
    Reference(
        "prokhorenkova2018",
        "Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., & Gulin, A. (2018). CatBoost: unbiased boosting "
        "with categorical features. Advances in Neural Information Processing Systems 31.",
        "https://arxiv.org/abs/1706.09516",
    ),
    # models and loss
    Reference(
        "montero2021",
        "Montero-Manso, P., & Hyndman, R. J. (2021). Principles and algorithms for forecasting groups of time series: "
        "Locality and globality. International Journal of Forecasting, 37(4), 1632–1653.",
        "https://doi.org/10.1016/j.ijforecast.2021.03.004",
    ),
    Reference(
        "makridakis2022",
        "Makridakis, S., Spiliotis, E., & Assimakopoulos, V. (2022). M5 accuracy competition: Results, findings, and "
        "conclusions. International Journal of Forecasting, 38(4), 1346–1364.",
        "https://doi.org/10.1016/j.ijforecast.2021.11.013",
    ),
    Reference(
        "bojer2021",
        "Bojer, C. S., & Meldgaard, J. P. (2021). Kaggle forecasting competitions: An overlooked learning opportunity. "
        "International Journal of Forecasting, 37(2), 587–603.",
        "https://doi.org/10.1016/j.ijforecast.2020.07.007",
    ),
    Reference(
        "recruit",
        "Kaggle (2018). Recruit Restaurant Visitor Forecasting (competition and winning solutions).",
        "https://www.kaggle.com/c/recruit-restaurant-visitor-forecasting",
    ),
    Reference(
        "gneiting2011",
        "Gneiting, T. (2011). Making and evaluating point forecasts. Journal of the American Statistical Association, "
        "106(494), 746–762.",
        "https://doi.org/10.1198/jasa.2011.r10138",
    ),
    Reference(
        "hyndman2025",
        "Hyndman, R. J. (2025, August 8). WAPE: Weighted absolute percentage error. Hyndsight blog.",
        "https://robjhyndman.com/hyndsight/wape.html",
    ),
    Reference(
        "hyndman2006",
        "Hyndman, R. J., & Koehler, A. B. (2006). Another look at measures of forecast accuracy. International Journal "
        "of Forecasting, 22(4), 679–688.",
        "https://doi.org/10.1016/j.ijforecast.2006.03.001",
    ),
    Reference(
        "jorgensen1987",
        "Jørgensen, B. (1987). Exponential dispersion models. Journal of the Royal Statistical Society: Series B, "
        "49(2), 127–145.",
        "https://doi.org/10.1111/j.2517-6161.1987.tb01685.x",
    ),
    Reference(
        "zhou2022",
        "Zhou, H., Qian, W., & Yang, Y. (2022). Tweedie gradient boosting for extremely unbalanced zero-inflated data. "
        "Communications in Statistics – Simulation and Computation, 51, 5507–5529.",
        "https://doi.org/10.1080/03610918.2020.1772302",
    ),
    Reference(
        "viverit2023",
        "Viverit, L., Heo, C. Y., Pereira, L. N., & Tiana, G. (2023). Application of machine learning to cluster hotel "
        "booking curves for hotel demand forecasting. International Journal of Hospitality Management, 111, 103455.",
        "https://doi.org/10.1016/j.ijhm.2023.103455",
    ),
    Reference(
        "vovk2005",
        "Vovk, V., Gammerman, A., & Shafer, G. (2005). Algorithmic Learning in a Random World. Springer.",
        "https://doi.org/10.1007/b106715",
    ),
    Reference(
        "lei2018",
        "Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R. J., & Wasserman, L. (2018). Distribution-free predictive "
        "inference for regression. Journal of the American Statistical Association, 113(523), 1094–1111.",
        "https://doi.org/10.1080/01621459.2017.1307116",
    ),
    # validation
    Reference(
        "tashman2000",
        "Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: an analysis and review. International "
        "Journal of Forecasting, 16(4), 437–450.",
        "https://doi.org/10.1016/S0169-2070(00)00065-0",
    ),
    Reference(
        "bergmeir2012",
        "Bergmeir, C., & Benítez, J. M. (2012). On the use of cross-validation for time series predictor evaluation. "
        "Information Sciences, 191, 192–213.",
        "https://doi.org/10.1016/j.ins.2011.12.028",
    ),
    Reference(
        "lundberg2017",
        "Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. Advances in "
        "Neural Information Processing Systems 30.",
        "https://arxiv.org/abs/1705.07874",
    ),
    Reference(
        "lundberg2020",
        "Lundberg, S. M., et al. (2020). From local explanations to global understanding with explainable AI for "
        "trees. Nature Machine Intelligence, 2, 56–67.",
        "https://doi.org/10.1038/s42256-019-0138-9",
    ),
    # forecast and next steps
    Reference(
        "katz2025",
        "Katz, H., Savage, E., & Coles, P. (2025). Lead times in flux: Analyzing Airbnb booking dynamics during "
        "global upheavals (2018–2022). arXiv:2501.10535.",
        "https://arxiv.org/abs/2501.10535",
    ),
    Reference(
        "haensel2011",
        "Haensel, A., & Koole, G. (2011). Booking horizon forecasting with dynamic updating: A case study of hotel "
        "reservation data. International Journal of Forecasting, 27(3), 942–960.",
        "https://doi.org/10.1016/j.ijforecast.2010.10.004",
    ),
)

BY_KEY = {r.key: r for r in REFERENCES}
if len(BY_KEY) != len(REFERENCES):
    raise ValueError("duplicate reference key")


class CitationIndex:
    """Numbers sources in order of first citation during one render of the report."""

    def __init__(self) -> None:
        self._order: list[str] = []

    def cite(self, *keys: str) -> Markup:
        """``[3، 7]``, each number linking to its entry in the list; isolated from the surrounding Persian text."""
        for k in keys:
            if k not in BY_KEY:
                raise KeyError(f"unknown reference {k!r}")
            if k not in self._order:
                self._order.append(k)
        links = "، ".join(f'<a href="#ref-{escape(k)}">{self._order.index(k) + 1}</a>' for k in keys)
        return Markup(f'<bdi class="cite">[{links}]</bdi>')

    def entries(self) -> list[tuple[int, Reference]]:
        """Cited sources in citation order (call after the text that cites them has rendered)."""
        return [(i, BY_KEY[k]) for i, k in enumerate(self._order, start=1)]

    def uncited(self) -> list[str]:
        return [r.key for r in REFERENCES if r.key not in self._order]
