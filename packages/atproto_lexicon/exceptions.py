import typing as t

import typing_extensions as te
from atproto_core.exceptions import AtProtocolError


class LexiconParsingError(AtProtocolError):
    """The data or the file is not a valid lexicon."""


class LexiconCompilationError(AtProtocolError):
    """Lexicons can not be compiled, for example because a reference points to nothing."""


class LexiconNotFoundError(AtProtocolError):
    """No lexicon of the requested kind is known under the given NSID."""


class LexiconResolutionError(LexiconNotFoundError):
    """A lexicon, or one that it refers to, can not be obtained from the network."""


class LexiconNotPublishedError(LexiconResolutionError):
    """The network answered, and the answer is that the authority of the NSID publishes no such lexicon."""


class LexiconValidationError(AtProtocolError):
    """Data does not match its lexicon.

    The message never contains the rejected value.

    Attributes:
        reason: What is wrong with the value.
        path: Place of the value, such as ``record/embed/images[2]/alt``.
    """

    def __init__(self, reason: str, path: str = '') -> None:
        super().__init__(reason, path)
        self.reason = reason
        self.path = path

    def add_parent(self, name: t.Union[str, int]) -> None:
        """Put the path under a property name or an array index."""
        parent = f'[{name}]' if isinstance(name, int) else name
        separator = '/' if self.path and not self.path.startswith('[') else ''
        self.path = f'{parent}{separator}{self.path}'

    @te.override
    def __str__(self) -> str:
        return f'{self.path}: {self.reason}' if self.path else self.reason
