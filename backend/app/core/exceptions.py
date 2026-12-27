class DelliveryException(Exception):
    """Base exception for the Dellivery application."""


class TMSException(DelliveryException):
    """Base exception for TMS integration errors."""


class TMSAuthenticationError(TMSException):
    """TMS rejected the API credentials."""


class TMSRateLimitError(TMSException):
    """TMS request limit was exceeded."""


class TMSAPIError(TMSException):
    """TMS returned an unsuccessful response."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
    ):
        self.status_code = status_code
        super().__init__(message)


class TMSDataError(TMSException):
    """TMS response contained invalid or incomplete data."""