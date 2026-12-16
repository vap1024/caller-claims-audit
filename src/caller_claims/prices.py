"""Sorted offline price series and as-of lookups."""
from bisect import bisect_right
from .model import _number, _timestamp, _text

class PriceBook:
    def __init__(self, series):
        if not isinstance(series, dict): raise ValueError("prices: expected an object")
        self._series = {}
        for asset, points in series.items():
            _text(asset, "asset"); clean=[]; previous=-1
            if not isinstance(points, list): raise ValueError(f"{asset}: expected a list of price points")
            for i, point in enumerate(points):
                if not isinstance(point, (list, tuple)) or len(point) != 2: raise ValueError(f"{asset}[{i}]: expected [ts, price]")
                ts=_timestamp(point[0], f"{asset}[{i}].ts"); price=_number(point[1], f"{asset}[{i}].price", True)
                if ts <= previous: raise ValueError(f"{asset}[{i}].ts: timestamps must be strictly increasing")
                previous=ts; clean.append((ts, price))
            self._series[asset]=tuple(clean)
    def lookup(self, asset, ts):
        points=self._series.get(asset, ()); idx=bisect_right([p[0] for p in points], ts)-1
        if idx < 0: raise LookupError(f"no price for asset {asset!r} at or before {ts}")
        return points[idx][1]
    def last(self, asset):
        points=self._series.get(asset, ())
        return points[-1][1] if points else None
    @property
    def assets(self): return tuple(self._series)
