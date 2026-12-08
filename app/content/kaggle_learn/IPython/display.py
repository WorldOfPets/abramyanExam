"""Just enough of IPython.display for learntools to check answers headlessly."""

from __future__ import annotations


class _Display:
    def __init__(self, data: object = "") -> None:
        self.data = data

    def __repr__(self) -> str:
        return str(self.data)

    def _repr_html_(self) -> str:
        return str(self.data)


class Javascript(_Display):
    pass


class HTML(_Display):
    pass


class Markdown(_Display):
    pass


def display(*objs: object, **kwargs: object) -> None:
    # The notebook runner replaces this function with a collector.
    return None
