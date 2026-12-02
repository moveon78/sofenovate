class KnowledgeError(Exception):
    """Stable base exception for the knowledge domain."""


class KnowledgeJobPaused(KnowledgeError):
    """Internal control signal for a durable user-input checkpoint."""


class KnowledgeConfigurationError(KnowledgeError):
    """Raised when a required provider capability is not configured."""


class XfyunAPIError(KnowledgeError):
    """Normalized provider failure that is safe to surface without secrets."""

    def __init__(self, message: str, *, code: str | int | None = None):
        super().__init__(message)
        self.code = code


class XfyunAuthorizationError(XfyunAPIError):
    """The configured Xfyun application is not authorized for the operation."""


class XfyunQuotaError(XfyunAPIError):
    """The account has exhausted or does not own the required capability."""


class XfyunTransientError(XfyunAPIError):
    """A timeout, rate limit, or provider server failure that may be retried."""
