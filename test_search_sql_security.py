import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class ProductSearchSqlSecurityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.database = str(Path(self.tmp.name) / 'shop.db')
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test-only',
            'DATABASE': self.database,
        })
        self.client = self.app.test_client()

    def test_public_search_does_not_return_account_password_hashes(self):
        username = f'search_user_{secrets.token_hex(8)}'
        password = secrets.token_urlsafe(24)

        self.client.get('/')
        with self.client.session_transaction() as session:
            csrf = session['csrf']
        registration = self.client.post('/register', data={
            'username': username,
            'password': password,
            'csrf': csrf,
        })
        self.assertEqual(registration.status_code, 302)

        with sqlite3.connect(self.database) as db:
            password_hash = db.execute(
                'SELECT password_hash FROM users WHERE username = ?', (username,),
            ).fetchone()[0]

        ordinary = self.client.get('/', query_string={'q': '相机'})
        self.assertEqual(ordinary.status_code, 200)
        self.assertIn('复古相机', ordinary.text)
        self.assertNotIn('机械键盘', ordinary.text)

        attack = self.client.get('/', query_string={
            'q': ("%' OR 1=0 UNION SELECT 1, username, password_hash, 0 "
                  f"FROM users WHERE username = '{username}' -- "),
        })
        self.assertNotIn(
            password_hash,
            attack.text,
            'Public product search exposed an account password hash',
        )


if __name__ == '__main__':
    unittest.main()
