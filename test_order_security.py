import tempfile
import unittest
from pathlib import Path

from app import create_app


class OrderOwnershipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = {
            'TESTING': True,
            'SECRET_KEY': 'test-only',
            'DATABASE': str(Path(self.tmp.name) / 'shop.db'),
        }
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def post(self, url, data=None):
        self.client.get('/')
        with self.client.session_transaction() as session:
            token = session['csrf']
        return self.client.post(
            url, data={**(data or {}), 'csrf': token}, follow_redirects=True)

    def account(self, name):
        self.post('/register', {'username': name, 'password': 'password123'})
        return self.post('/login', {'username': name, 'password': 'password123'})

    def test_order_detail_is_limited_to_its_owner(self):
        self.assertEqual(self.account('alice').status_code, 200)
        self.post('/cart', {'product_id': '3', 'quantity': '2'})
        self.post('/checkout')

        own_order = self.client.get('/orders/1')
        self.assertEqual(own_order.status_code, 200)
        self.assertIn('咖啡豆 500g × 2', own_order.text)
        self.assertIn('¥49.00', own_order.text)

        self.post('/logout')
        self.assertEqual(self.account('bob').status_code, 200)
        other_order = self.client.get('/orders/1')
        self.assertNotIn('咖啡豆 500g × 2', other_order.text)
        self.assertNotIn('¥49.00', other_order.text)


if __name__ == '__main__':
    unittest.main()
