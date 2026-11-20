"""Search-demand nowcasting for short-term-rental check-ins.

The package forecasts, for every (city, check-in date), the total number of searches
``y = O + R`` where ``O`` is what has already been logged at the forecast origin and
``R`` is the remaining pickup. See ``docs/guide`` for a walkthrough.
"""

__version__ = "1.0.0"
