"""Canonical internal identifiers, without allocation, state or I/O."""
from dataclasses import dataclass
from datetime import date
from enum import Enum
import re
from typing import Optional


class WorkKind(str, Enum):
    Q = 'Q'
    P = 'P'
    F = 'F'


class IdentifierKind(str, Enum):
    ACCOUNT = 'account'
    SESSION = 'session'
    WORK = 'work'
    EXECUTION = 'execution'
    REQUEST = 'request'
    ATTEMPT = 'attempt'


@dataclass(frozen=True)
class IdentifierParts:
    kind: IdentifierKind
    account_code: str
    prefix: str
    account_no: int
    work_date: Optional[date] = None
    work_kind: Optional[WorkKind] = None
    work_no: Optional[int] = None
    execution_no: Optional[int] = None
    request_no: Optional[int] = None
    attempt_no: Optional[int] = None


_PATTERN = re.compile(
    r'(?P<account>(?P<prefix>[A-Z]{2})(?P<account_no>[0-9]+))'
    r'(?:-(?P<day>[0-9]{8})'
    r'(?:-(?P<work_kind>[QPF])(?P<work_no>[0-9]+)'
    r'(?:-E(?P<execution_no>[0-9]+)'
    r'(?:-REQ(?P<request_no>[0-9]+)'
    r'(?:-A(?P<attempt_no>[0-9]+))?)?)?)?)?'
)


def _number(value: int, width: int) -> str:
    if type(value) is not int or value <= 0:
        raise ValueError('INVALID_SEQUENCE_NUMBER')
    try:
        return f'{value:0{width}d}'
    except ValueError:
        raise ValueError('INVALID_SEQUENCE_NUMBER') from None


def _parse_number(text: Optional[str], width: int) -> Optional[int]:
    if text is None:
        return None
    try:
        value = int(text)
        if _number(value, width) != text:
            raise ValueError
        return value
    except ValueError:
        raise ValueError('INVALID_IDENTIFIER') from None


def parse_identifier(code: str) -> IdentifierParts:
    """Parse exactly one canonical identifier; never normalize user input."""
    if type(code) is not str:
        raise ValueError('INVALID_IDENTIFIER')
    match = _PATTERN.fullmatch(code)
    if match is None:
        raise ValueError('INVALID_IDENTIFIER')
    fields = match.groupdict()
    day = fields['day']
    work_date = None
    if day is not None:
        try:
            work_date = date(int(day[:4]), int(day[4:6]), int(day[6:]))
        except ValueError:
            raise ValueError('INVALID_IDENTIFIER') from None
    account_no = _parse_number(fields['account_no'], 2)
    work_no = _parse_number(fields['work_no'], 2)
    execution_no = _parse_number(fields['execution_no'], 2)
    request_no = _parse_number(fields['request_no'], 3)
    attempt_no = _parse_number(fields['attempt_no'], 2)
    kind = IdentifierKind.ACCOUNT
    for value, level in ((work_date, IdentifierKind.SESSION),
                         (work_no, IdentifierKind.WORK),
                         (execution_no, IdentifierKind.EXECUTION),
                         (request_no, IdentifierKind.REQUEST),
                         (attempt_no, IdentifierKind.ATTEMPT)):
        if value is not None:
            kind = level
    return IdentifierParts(kind, fields['account'], fields['prefix'], account_no,
                           work_date, WorkKind(fields['work_kind']) if work_no is not None else None,
                           work_no, execution_no, request_no, attempt_no)


def _parent(code: str, expected: IdentifierKind) -> None:
    if parse_identifier(code).kind is not expected:
        raise ValueError('INVALID_PARENT_KIND')


def make_account_code(prefix: str, account_no: int) -> str:
    if type(prefix) is not str or re.fullmatch(r'[A-Z]{2}', prefix) is None:
        raise ValueError('INVALID_CHANNEL_PREFIX')
    return prefix + _number(account_no, 2)


def make_session_code(account_code: str, work_date: date) -> str:
    _parent(account_code, IdentifierKind.ACCOUNT)
    if type(work_date) is not date:
        raise ValueError('INVALID_WORK_DATE')
    return f'{account_code}-{work_date.year:04d}{work_date.month:02d}{work_date.day:02d}'


def make_work_code(session_code: str, kind: WorkKind, number: int) -> str:
    _parent(session_code, IdentifierKind.SESSION)
    if not isinstance(kind, WorkKind):
        raise ValueError('INVALID_WORK_KIND')
    return f'{session_code}-{kind.value}{_number(number, 2)}'


def make_execution_code(work_code: str, number: int) -> str:
    _parent(work_code, IdentifierKind.WORK)
    return f'{work_code}-E{_number(number, 2)}'


def make_request_code(execution_code: str, number: int) -> str:
    _parent(execution_code, IdentifierKind.EXECUTION)
    return f'{execution_code}-REQ{_number(number, 3)}'


def make_attempt_code(request_code: str, number: int) -> str:
    _parent(request_code, IdentifierKind.REQUEST)
    return f'{request_code}-A{_number(number, 2)}'
