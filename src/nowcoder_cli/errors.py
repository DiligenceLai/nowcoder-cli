"""Exception hierarchy for nowcoder-cli.

All user-facing failures should be one of these types so the CLI layer can map
them to stable messages and exit codes.
"""

from __future__ import annotations


class NowcoderError(Exception):
    """Base exception for all expected nowcoder-cli errors."""

    exit_code = 1


class ArgumentError(NowcoderError):
    """Invalid command-line argument."""

    exit_code = 2


class ConfigError(NowcoderError):
    """Local configuration or dependency problem."""


class AuthMissingError(NowcoderError):
    """No credential is configured."""

    exit_code = 3


class AuthInvalidError(NowcoderError):
    """Configured credential is rejected by Nowcoder."""

    exit_code = 4


class ChallengeDetectedError(NowcoderError):
    """Upstream returned an anti-bot / WAF challenge page."""

    exit_code = 5


class RateLimitedError(NowcoderError):
    """Upstream rate-limited the request."""

    exit_code = 6


class UpstreamError(NowcoderError):
    """Unexpected upstream HTTP or API response."""

    exit_code = 7


class ParseError(NowcoderError):
    """Upstream payload shape changed or could not be parsed."""

    exit_code = 8


class UnsupportedEntityError(NowcoderError):
    """An ID or URL could not be mapped to a supported entity type."""

    exit_code = 9


class NotFoundError(NowcoderError):
    """Requested content does not exist."""

    exit_code = 10
