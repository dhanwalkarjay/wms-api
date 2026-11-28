from django.test import TestCase

# Create your tests here.
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from warehouse.models import Location
from warehouse.services import load_pallet


class WarehouseAPITest(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username='test_admin', password='StrongAdmin!2026', role='admin')
        self.technician = User.objects.create_user(username='test_tech', password='StrongTech!2026', role='technician')
        self.auditor = User.objects.create_user(username='test_audit', password='StrongAudit!2026', role='auditor')
        for column in 'ABCDE':
            for row in range(1, 6):
                code = f'{column}{row}'
                Location.objects.create(code=code, column=column, row=row, is_transfer_point=code == 'A1')
        self.client = APIClient()

    def auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_health_is_public(self):
        self.assertEqual(self.client.get('/health/').status_code, 200)

    def test_load_and_unload(self):
        self.auth(self.technician)
        response = self.client.post('/api/pallets/load/', {'pallet_number':'T1','barcode':'BARCODE1','item_name':'Test item','quantity':10,'destination':'B2'}, format='json')
        self.assertEqual(response.status_code, 201)
        response = self.client.post('/api/locations/B2/unload/')
        self.assertEqual(response.status_code, 200)

    def test_auditor_cannot_load(self):
        self.auth(self.auditor)
        response = self.client.post('/api/pallets/load/', {'pallet_number':'T2','barcode':'BARCODE2','item_name':'Test','quantity':1,'destination':'B2'}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_technician_cannot_dashboard(self):
        self.auth(self.technician)
        self.assertEqual(self.client.get('/api/dashboard/summary/').status_code, 403)

    def test_a1_rejected_and_quantity_validation(self):
        self.auth(self.admin)
        response = self.client.post('/api/pallets/load/', {'pallet_number':'T3','barcode':'BARCODE3','item_name':'Test','quantity':0,'destination':'A1'}, format='json')
        self.assertEqual(response.status_code, 400)
