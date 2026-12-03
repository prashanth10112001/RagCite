class LLMError(Exception):
    def __init__(
        self,
        provider: str,
        message: str,
        status_code: int | None = None,
        retryable: bool = False,
        fallback_allowed: bool = True,
    ):
        super().__init__(message)

        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable
        self.fallback_allowed = fallback_allowed


class LLMUnavailableError(Exception):
    pass


class LLMStreamInterruptedError(Exception):
    pass
