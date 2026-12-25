import typing as t
from dataclasses import dataclass
from types import MappingProxyType

T = t.TypeVar('T')
P = t.TypeVar('P')
D = t.TypeVar('D')
O = t.TypeVar('O')  # noqa: E741
M = t.TypeVar('M')


@dataclass(frozen=True)
class Lazy(t.Generic[T]):
    """Type that is imported on first use, because it belongs to another lexicon.

    Attributes:
        load: Function that returns the type.
    """

    load: t.Callable[[], t.Type[T]]


TypeRef = t.Union[t.Type[T], Lazy[T]]


def _resolve(ref: TypeRef[T]) -> t.Type[T]:
    return ref.load() if isinstance(ref, Lazy) else ref


@dataclass(frozen=True, eq=False)
class Query(t.Generic[P, O]):
    """Query, as its lexicon declares it. :obj:`None` marks a part that the lexicon does not declare.

    Attributes:
        nsid: NSID of the method.
        params: Model of the parameters, with the defaults of the lexicon applied.
        output_ref: Type of the output, possibly lazy. Read it through :attr:`output`.
        output_encoding: MIME type of the output.
        errors: Names of the declared errors.
    """

    nsid: str
    params: t.Optional[t.Type[P]] = None
    output_ref: t.Optional[TypeRef[O]] = None
    output_encoding: t.Optional[str] = None
    errors: t.Tuple[str, ...] = ()

    @property
    def output(self) -> t.Optional[t.Type[O]]:
        """Model of the output, or :obj:`bytes` if it has no schema."""
        return None if self.output_ref is None else _resolve(self.output_ref)


@dataclass(frozen=True, eq=False)
class Procedure(t.Generic[P, D, O]):
    """Procedure, as its lexicon declares it. :obj:`None` marks a part that the lexicon does not declare.

    Attributes:
        nsid: NSID of the method.
        params: Model of the parameters, with the defaults of the lexicon applied.
        input_ref: Type of the input, possibly lazy. Read it through :attr:`input`.
        input_encoding: MIME type of the input.
        output_ref: Type of the output, possibly lazy. Read it through :attr:`output`.
        output_encoding: MIME type of the output.
        errors: Names of the declared errors.
    """

    nsid: str
    params: t.Optional[t.Type[P]] = None
    input_ref: t.Optional[TypeRef[D]] = None
    input_encoding: t.Optional[str] = None
    output_ref: t.Optional[TypeRef[O]] = None
    output_encoding: t.Optional[str] = None
    errors: t.Tuple[str, ...] = ()

    @property
    def input(self) -> t.Optional[t.Type[D]]:
        """Model of the input, or :obj:`bytes` if it has no schema."""
        return None if self.input_ref is None else _resolve(self.input_ref)

    @property
    def output(self) -> t.Optional[t.Type[O]]:
        """Model of the output, or :obj:`bytes` if it has no schema."""
        return None if self.output_ref is None else _resolve(self.output_ref)


@dataclass(frozen=True, eq=False)
class Subscription(t.Generic[P, M]):
    """Subscription, as its lexicon declares it.

    Attributes:
        nsid: NSID of the method.
        params: Model of the parameters, with the defaults of the lexicon applied. :obj:`None` if there are none.
        message_refs: Types of the messages, possibly lazy. Read them through :attr:`messages`.
        errors: Names of the declared errors.
        infos: Names of the declared info messages.
        subprotocol: WebSocket subprotocol. :obj:`None` for the standard framing.
            ``xrpc.v1.json`` follows a draft proposal (0015) and is experimental, so it may change.
    """

    nsid: str
    params: t.Optional[t.Type[P]] = None
    message_refs: t.Mapping[str, TypeRef[M]] = MappingProxyType({})
    errors: t.Tuple[str, ...] = ()
    infos: t.Tuple[str, ...] = ()
    subprotocol: t.Optional[str] = None

    @property
    def messages(self) -> t.Dict[str, t.Type[M]]:
        """Models of the messages by type, as a frame header carries it: ``#name``, or an NSID of another lexicon."""
        return {message_type: _resolve(ref) for message_type, ref in self.message_refs.items()}


class QueryModule(t.Protocol[P, O]):
    """Generated module of a query."""

    @property
    def Main(self) -> Query[P, O]:
        """The query, as its lexicon declares it."""
        ...


class ProcedureModule(t.Protocol[P, D, O]):
    """Generated module of a procedure."""

    @property
    def Main(self) -> Procedure[P, D, O]:
        """The procedure, as its lexicon declares it."""
        ...


class SubscriptionModule(t.Protocol[P, M]):
    """Generated module of a subscription."""

    @property
    def Main(self) -> Subscription[P, M]:
        """The subscription, as its lexicon declares it."""
        ...
