from django.db import models

# Create your models here.
from django.conf import settings
from django.db import models
from django.db.models import Q


class Location(models.Model):
    code = models.CharField(max_length=2, unique=True)
    column = models.CharField(max_length=1)
    row = models.PositiveSmallIntegerField()
    is_transfer_point = models.BooleanField(default=False)

    def __str__(self):
        return self.code


class Pallet(models.Model):
    pallet_number = models.CharField(max_length=32)
    barcode = models.CharField(max_length=64)
    item_name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField()
    location = models.ForeignKey(Location, on_delete=models.PROTECT)
    loaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='loaded_pallets')
    loaded_at = models.DateTimeField(auto_now_add=True)
    unloaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='unloaded_pallets')
    unloaded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['location'], condition=Q(unloaded_at__isnull=True), name='one_active_pallet_per_location'),
            models.UniqueConstraint(fields=['pallet_number'], condition=Q(unloaded_at__isnull=True), name='one_active_pallet_number'),
            models.UniqueConstraint(fields=['barcode'], condition=Q(unloaded_at__isnull=True), name='one_active_barcode'),
        ]


class StockEvent(models.Model):
    event_type = models.CharField(max_length=6, choices=[('LOAD','Load'),('UNLOAD','Unload')])
    pallet = models.ForeignKey(Pallet, on_delete=models.PROTECT)
    pallet_number = models.CharField(max_length=32)
    barcode = models.CharField(max_length=64)
    item_name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField()
    location_code = models.CharField(max_length=2)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class Shuttle(models.Model):
    identifier = models.CharField(max_length=32)
    status = models.CharField(max_length=20, choices=[('IDLE','Idle'),('BUSY','Busy'),('CHARGING','Charging'),('FAULT','Fault')], default='IDLE')
    battery_percent = models.PositiveSmallIntegerField(default=87)
    updated_at = models.DateTimeField(auto_now=True)


class OccupancySnapshot(models.Model):
    date = models.DateField(unique=True)
    occupied_count = models.PositiveSmallIntegerField()
