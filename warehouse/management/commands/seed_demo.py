import os
import random
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from warehouse.models import Location, Shuttle, Pallet, StockEvent, OccupancySnapshot


class Command(BaseCommand):
    help = 'Seed idempotent demo users, warehouse locations, pallets and history.'

    def handle(self, *args, **options):
        for column in 'ABCDE':
            for row in range(1, 6):
                code = f'{column}{row}'
                Location.objects.get_or_create(code=code, defaults={'column': column, 'row': row, 'is_transfer_point': code == 'A1'})

        Shuttle.objects.get_or_create(id=1, defaults={'identifier': 'SHUTTLE-01', 'status': 'IDLE', 'battery_percent': 87})

        User = get_user_model()
        specs = [
            ('ADMIN', 'demo_admin', 'admin'),
            ('AUDITOR', 'demo_auditor', 'auditor'),
            ('TECHNICIAN', 'demo_technician', 'technician'),
        ]
        for env_role, default_name, role in specs:
            username = os.getenv(f'EVAL_{env_role}_USERNAME') or default_name
            password = os.getenv(f'EVAL_{env_role}_PASSWORD')
            if not password:
                self.stdout.write(self.style.WARNING(f'{env_role} demo user skipped: password environment variable is missing.'))
                continue
            user, _ = User.objects.update_or_create(username=username, defaults={'role': role, 'is_active': True})
            user.set_password(password)
            user.save()

        if not Pallet.objects.exists() and not StockEvent.objects.exists():
            technician = User.objects.filter(role='technician', is_active=True).first()
            admin = User.objects.filter(role='admin', is_active=True).first()
            loader = technician or admin
            if loader:
                items = [
                    ('P-100', 'BC-10001', 'Industrial Bearings', 120),
                    ('P-101', 'BC-10002', 'Hydraulic Filters', 85),
                    ('P-102', 'BC-10003', 'Safety Gloves', 240),
                    ('P-103', 'BC-10004', 'Motor Oil', 60),
                    ('P-104', 'BC-10005', 'Fastener Kit', 300),
                    ('P-105', 'BC-10006', 'Conveyor Belts', 18),
                    ('P-106', 'BC-10007', 'Packaging Tape', 180),
                    ('P-107', 'BC-10008', 'Rubber Gaskets', 95),
                ]
                locations = ['B2', 'C3', 'D5', 'A2', 'E1', 'B4', 'C1', 'D3']
                for (pallet_number, barcode, item, quantity), code in zip(items, locations):
                    location = Location.objects.get(code=code)
                    pallet = Pallet.objects.create(pallet_number=pallet_number, barcode=barcode, item_name=item,
                                                   quantity=quantity, location=location, loaded_by=loader)
                    StockEvent.objects.create(event_type='LOAD', pallet=pallet, pallet_number=pallet_number,
                                              barcode=barcode, item_name=item, quantity=quantity,
                                              location_code=code, performed_by=loader)

        today = timezone.localdate()
        random.seed(2026)
        carried = 7
        for offset in range(6, 0, -1):
            day = today - timedelta(days=offset)
            if not OccupancySnapshot.objects.filter(date=day).exists():
                carried = max(4, min(20, carried + random.choice([-2, -1, 0, 1, 2])))
                OccupancySnapshot.objects.create(date=day, occupied_count=carried)
        OccupancySnapshot.objects.update_or_create(date=today, defaults={'occupied_count': Pallet.objects.filter(unloaded_at__isnull=True).count()})
        self.stdout.write(self.style.SUCCESS('Demo seed complete.'))
