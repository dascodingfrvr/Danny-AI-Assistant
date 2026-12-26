"""Shared application errors."""


class DuckyError(Exception):
    """Base class for errors raised by Ducky."""


class ConfigurationError(DuckyError):
    """The application configuration is missing or invalid."""


class InvalidDataError(DuckyError):
    """User-provided data failed validation."""


class ProfileNotFoundError(DuckyError):
    """The local user profile has not been created."""


class ConversationNotFoundError(DuckyError):
    """The requested conversation does not exist."""


class MessageNotFoundError(DuckyError):
    """The requested message does not exist."""


class MemoryNotFoundError(DuckyError):
    """The requested assistant memory does not exist."""
