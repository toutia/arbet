from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Iterable as _Iterable, Mapping as _Mapping, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class MatchesFilter(_message.Message):
    __slots__ = ("platform", "link", "matches", "sport")
    PLATFORM_FIELD_NUMBER: _ClassVar[int]
    LINK_FIELD_NUMBER: _ClassVar[int]
    MATCHES_FIELD_NUMBER: _ClassVar[int]
    SPORT_FIELD_NUMBER: _ClassVar[int]
    platform: str
    link: str
    matches: _containers.RepeatedScalarFieldContainer[str]
    sport: str
    def __init__(self, platform: _Optional[str] = ..., link: _Optional[str] = ..., matches: _Optional[_Iterable[str]] = ..., sport: _Optional[str] = ...) -> None: ...

class PlatformsFilter(_message.Message):
    __slots__ = ("platforms",)
    PLATFORMS_FIELD_NUMBER: _ClassVar[int]
    platforms: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, platforms: _Optional[_Iterable[str]] = ...) -> None: ...

class Command(_message.Message):
    __slots__ = ("filters", "execute_arbitrage", "execute_bets")
    FILTERS_FIELD_NUMBER: _ClassVar[int]
    EXECUTE_ARBITRAGE_FIELD_NUMBER: _ClassVar[int]
    EXECUTE_BETS_FIELD_NUMBER: _ClassVar[int]
    filters: _containers.RepeatedCompositeFieldContainer[MatchesFilter]
    execute_arbitrage: bool
    execute_bets: bool
    def __init__(self, filters: _Optional[_Iterable[_Union[MatchesFilter, _Mapping]]] = ..., execute_arbitrage: bool = ..., execute_bets: bool = ...) -> None: ...

class Response(_message.Message):
    __slots__ = ("status", "message")
    STATUS_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    status: str
    message: str
    def __init__(self, status: _Optional[str] = ..., message: _Optional[str] = ...) -> None: ...

class Empty(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...
