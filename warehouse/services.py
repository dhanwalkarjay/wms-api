import re
from django.db import transaction, IntegrityError
from django.utils import timezone
from .exceptions import APIError
from .models import Location, Pallet, StockEvent, OccupancySnapshot


def live_occupied_count():
    return Pallet.objects.filter(unloaded_at__isnull=True).count()


def upsert_today_snapshot():
    today = timezone.localdate()
    snapshot, _ = OccupancySnapshot.objects.update_or_create(date=today, defaults={'occupied_count': live_occupied_count()})
    return snapshot


def validate_load(data):
    fields = {}
    pallet_number = str(data.get('pallet_number', '')).strip()
    barcode = str(data.get('barcode', '')).strip()
    item_name = str(data.get('item_name', '')).strip()
    quantity = data.get('quantity')
    destination = str(data.get('destination', '')).strip().upper()

    if not re.fullmatch(r'[A-Za-z0-9._-]{1,32}', pallet_number):
        fields.setdefault('pallet_number', []).append('Use 1-32 letters, numbers, dots, underscores or hyphens.')
    if not re.fullmatch(r'[A-Za-z0-9._-]{4,64}', barcode):
        fields.setdefault('barcode', []).append('Use 4-64 letters, numbers, dots, underscores or hyphens.')
    if not (1 <= len(item_name) <= 120):
        fields.setdefault('item_name', []).append('Item name must be 1-120 characters.')
    if isinstance(quantity, bool) or not isinstance(quantity, int) or not (1 <= quantity <= 100000):
        fields.setdefault('quantity', []).append('Quantity must be an integer from 1 to 100000.')
    if not re.fullmatch(r'[A-E][1-5]', destination):
        fields.setdefault('destination', []).append('Destination must be a location from A1 to E5.')
    if fields:
        raise APIError('VALIDATION_ERROR', 'Please correct the highlighted fields.', 400, fields)
    return pallet_number, barcode, item_name, quantity, destination


@transaction.atomic
def load_pallet(*, user, pallet_number, barcode, item_name, quantity, destination_code):
    pallet_number, barcode, item_name, quantity, destination_code = validate_load({
        'pallet_number': pallet_number, 'barcode': barcode, 'item_name': item_name,
        'quantity': quantity, 'destination': destination_code,
    })
    try:
        location = Location.objects.select_for_update().get(code=destination_code)
    except Location.DoesNotExist:
        raise APIError('INVALID_LOCATION', f'Location {destination_code} does not exist.', 400)
    if location.is_transfer_point:
        raise APIError('INVALID_LOCATION', 'A1 is the transfer point and cannot store pallets.', 400)
    active_at_location = Pallet.objects.filter(location=location, unloaded_at__isnull=True).select_for_update().first()
    if active_at_location:
        raise APIError('LOCATION_OCCUPIED', f'Location {destination_code} is already occupied by pallet {active_at_location.pallet_number}.', 409,
                       {'destination': [f'Location {destination_code} is already occupied.']})
    if Pallet.objects.filter(pallet_number__iexact=pallet_number, unloaded_at__isnull=True).exists():
        raise APIError('PALLET_NUMBER_IN_USE', f'Pallet number {pallet_number} is already in use.', 409,
                       {'pallet_number': [f'Pallet number {pallet_number} is already active.']})
    if Pallet.objects.filter(barcode__iexact=barcode, unloaded_at__isnull=True).exists():
        raise APIError('BARCODE_IN_USE', f'Barcode {barcode} is already in use.', 409,
                       {'barcode': [f'Barcode {barcode} is already active.']})
    try:
        pallet = Pallet.objects.create(pallet_number=pallet_number, barcode=barcode, item_name=item_name, quantity=quantity,
                                       location=location, loaded_by=user)
        StockEvent.objects.create(event_type='LOAD', pallet=pallet, pallet_number=pallet_number, barcode=barcode,
                                  item_name=item_name, quantity=quantity, location_code=location.code, performed_by=user)
    except IntegrityError:
        raise APIError('LOCATION_OCCUPIED', f'Location {destination_code} could not be reserved.', 409,
                       {'destination': [f'Location {destination_code} is already occupied or one of the identifiers is in use.']})
    upsert_today_snapshot()
    return pallet


@transaction.atomic
def unload_pallet(*, user, location_code):
    location_code = str(location_code).strip().upper()
    try:
        location = Location.objects.select_for_update().get(code=location_code)
    except Location.DoesNotExist:
        raise APIError('INVALID_LOCATION', f'Location {location_code} does not exist.', 400)
    if location.is_transfer_point:
        raise APIError('INVALID_LOCATION', 'A1 is the transfer point and cannot be unloaded.', 400)
    pallet = Pallet.objects.select_for_update().filter(location=location, unloaded_at__isnull=True).first()
    if not pallet:
        raise APIError('LOCATION_EMPTY', f'Location {location_code} is already free.', 409)
    pallet.unloaded_at = timezone.now()
    pallet.unloaded_by = user
    pallet.save(update_fields=['unloaded_at', 'unloaded_by'])
    StockEvent.objects.create(event_type='UNLOAD', pallet=pallet, pallet_number=pallet.pallet_number,
                              barcode=pallet.barcode, item_name=pallet.item_name, quantity=pallet.quantity,
                              location_code=location.code, performed_by=user)
    upsert_today_snapshot()
    return pallet
