from django.core.management.base import BaseCommand
from warehouse.services import upsert_today_snapshot


class Command(BaseCommand):
    def handle(self, *args, **options):
        snapshot = upsert_today_snapshot()
        self.stdout.write(self.style.SUCCESS(f'Snapshot for {snapshot.date}: {snapshot.occupied_count} occupied'))
