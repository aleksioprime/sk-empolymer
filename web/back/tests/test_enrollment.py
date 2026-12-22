from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock
from fastapi import HTTPException
from pydantic import ValidationError

from src.api.v1.enrollment import Request, submit, registrar


class RegistrationTests(IsolatedAsyncioTestCase):
    async def test_no_reuse_of_existing_login_or_wildcard(self):
        for name in ['station-01', 'station-+', 'station-'+'0'*16+'\n', 'demo-station']:
            with self.assertRaises(ValidationError):
                Request(name=name, verifier='$7$20000$'+'A'*86+'==$'+'A'*86+'==')

    async def test_disabled_registrar_and_revoked_admin(self):
        db = AsyncMock()
        db.scalar.return_value = None
        for call in (registrar(db, ''), submit(Mock(), Mock(), db)):
            with self.assertRaises(HTTPException) as error:
                await call
            self.assertEqual(error.exception.status_code, 403)
        db.execute.assert_not_called()
