import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class SearchSecurityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = {'TESTING': True, 'SECRET_KEY': 'test-only',
                       'DATABASE': str(Path(self.tmp.name) / 'shop.db')}
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def post(self, url, data=None):
        self.client.get('/')
        with self.client.session_transaction() as session:
            token = session['csrf']
        return self.client.post(url, data={**(data or {}), 'csrf': token},
                                follow_redirects=True)

    def test_public_search_does_not_return_account_password_hashes(self):
        self.post('/register', {'username': 'hash_probe_user',
                                'password': 'password123'})
        with sqlite3.connect(self.config['DATABASE']) as db:
            password_hash = db.execute(
                'SELECT password_hash FROM users WHERE username = ?',
                ('hash_probe_user',),
            ).fetchone()[0]

        ordinary = self.client.get('/', query_string={'q': '相机'})
        self.assertEqual(ordinary.status_code, 200)
        self.assertIn('复古相机', ordinary.text)

        attack = self.client.get('/', query_string={
            'q': "%' UNION SELECT id, username, password_hash, 0 FROM users --",
        })
        self.assertFalse(
            password_hash in attack.text,
            'search results exposed a user password hash',
        )


if __name__ == '__main__':
    unittest.main()
