from contextvars import ContextVar

# Only the HTTP boundary enables these restrictions. Local CLI tools are trusted.
api_request = ContextVar("api_request", default=False)


class RestrictedTool(Exception):
    pass
