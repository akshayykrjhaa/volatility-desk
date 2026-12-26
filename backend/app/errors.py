"""Errors that carry a message that is safe to show to the user."""


class DeskError(Exception):
    status_code = 500
    code = "internal_error"


class SymbolNotFound(DeskError):
    status_code = 404
    code = "symbol_not_found"


class UnsupportedInstrument(DeskError):
    status_code = 422
    code = "unsupported_instrument"


class UnusableData(DeskError):
    """The history exists but cannot support an honest forecast."""

    status_code = 422
    code = "unusable_data"


class Busy(DeskError):
    status_code = 503
    code = "busy"


class DataSourceUnavailable(DeskError):
    status_code = 503
    code = "data_source_unavailable"
