"""User service wrapper for API."""

from typing import List, Optional, Dict, Any
from datetime import date
from functools import wraps

from crm_core.services.users import UserService as CoreUserService, DuplicateEmailError
from crm_core.services.jobs import ClientReassignmentError
from crm_api.core.exceptions import CRMAPIException, ValidationError


def client_errors(method):
    @wraps(method)
    def wrapped(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except (DuplicateEmailError, ClientReassignmentError) as exc:
            raise CRMAPIException(str(exc), status_code=409) from exc
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
    return wrapped
from crm_core.db import get_db as core_get_db


class UserService:
    def __init__(self, db=None):
        if db is None:
            db = core_get_db()
        self.core = CoreUserService(db)

    def list_users(
        self,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
    ) -> tuple[List[Dict[str, Any]], int]:
        return self.core.list_users(page=page, page_size=page_size, search=search)

    def search_users(self, q: str, limit: int = 10) -> List[Dict[str, Any]]:
        return self.core.search_users(q, limit)

    @client_errors
    def create_user(
        self,
        name: str,
        city: Optional[str] = None,
        state: Optional[str] = None,
        country: str = "USA",
        address: Optional[str] = None,
        postal_code: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        contact: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.core.create_user(
            name=name, city=city, state=state, country=country,
            address=address, postal_code=postal_code, email=email,
            phone=phone, contact=contact,
        )

    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        return self.core.get_user(user_id)

    @client_errors
    def update_user(self, user_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        return self.core.update_user(user_id, **kwargs)