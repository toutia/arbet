from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Iterable as _Iterable, Optional as _Optional

DESCRIPTOR: _descriptor.FileDescriptor

class Command(_message.Message):
    __slots__ = ("plateform", "link", "matches", "sport")
    PLATEFORM_FIELD_NUMBER: _ClassVar[int]
    LINK_FIELD_NUMBER: _ClassVar[int]
    MATCHES_FIELD_NUMBER: _ClassVar[int]
    SPORT_FIELD_NUMBER: _ClassVar[int]
    plateform: str
    link: str
    matches: _containers.RepeatedScalarFieldContainer[str]
    sport: str
    def __init__(self, plateform: _Optional[str] = ..., link: _Optional[str] = ..., matches: _Optional[_Iterable[str]] = ..., sport: _Optional[str] = ...) -> None: ...

class Opportunity(_message.Message):
    __slots__ = ("opponents", "bet_name")
    OPPONENTS_FIELD_NUMBER: _ClassVar[int]
    BET_NAME_FIELD_NUMBER: _ClassVar[int]
    opponents: str
    bet_name: str
    def __init__(self, opponents: _Optional[str] = ..., bet_name: _Optional[str] = ...) -> None: ...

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
