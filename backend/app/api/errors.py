import logging
from contextlib import contextmanager

import psycopg
from fastapi import HTTPException

log = logging.getLogger("campuscare")


@contextmanager
def mapped_db_errors():
    """Friendly 4xx instead of a raw database error. Never sends SQL text or values to the client."""
    try:
        yield
    except psycopg.Error as e:
        if e.sqlstate == "23505":  # unique violation
            raise HTTPException(409, "That staff code is already in use.") from None
        if e.sqlstate == "23503":  # foreign key (department)
            raise HTTPException(422, "Choose a valid department.") from None
        if e.sqlstate == "42501":  # RLS or trigger refusal
            raise HTTPException(403, "You are not allowed to do that.") from None
        log.error("unmapped database error sqlstate=%s", e.sqlstate)  # not the message: it may hold values
        raise HTTPException(500, "Something went wrong while saving. Please try again.") from None
