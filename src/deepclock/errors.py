"""Errors for deepclock.

Every failure a user can hit gets a specific exception type with a
message written for a human, not a stack trace. The CLI catches
DeepClockError, prints the message to stderr, and exits 1.
"""


class DeepClockError(Exception):
    """Base error. Carries the exit code the CLI should use."""

    exit_code = 1


class AlreadyRunningError(DeepClockError):
    """A session is already in progress."""


class NoActiveSessionError(DeepClockError):
    """Tried to stop/cancel/status when nothing is running."""


class StoreError(DeepClockError):
    """The data files on disk are unreadable or unwritable."""


class ValidationError(DeepClockError):
    """Bad input from the user (bad flag value, bad tag, ...)."""

    exit_code = 2
