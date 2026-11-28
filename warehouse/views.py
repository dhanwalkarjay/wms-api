from django.shortcuts import render

# Create your views here.
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.utils import timezone
from datetime import timedelta
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authtoken.models import Token
from .exceptions import APIError
from .models import Location, Pallet, Shuttle, StockEvent, OccupancySnapshot
from .permissions import IsAdminRole, IsTechnicianOrAdmin, IsAuditorOrAdmin
from .services import load_pallet, unload_pallet, live_occupied_count


def pallet_map_item(pallet):
    if not pallet:
        return None
    return {'id': pallet.id, 'pallet_number': pallet.pallet_number, 'item_name': pallet.item_name, 'quantity': pallet.quantity}


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    Location.objects.only('id').first()
    return Response({'status': 'ok'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def map_view(request):
    active = {p.location_id: p for p in Pallet.objects.filter(unloaded_at__isnull=True).select_related('location')}
    locations = []
    for location in Location.objects.all().order_by('row', 'column'):
        pallet = active.get(location.id)
        locations.append({'code': location.code, 'column': location.column, 'row': location.row,
                          'is_transfer_point': location.is_transfer_point, 'occupied': bool(pallet),
                          'pallet': pallet_map_item(pallet)})
    occupied = len(active)
    return Response({'locations': locations, 'counts': {'occupied': occupied, 'free': 24 - occupied, 'total_storage': 24},
                     'server_time': timezone.now().isoformat()})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def pallet_list(request):
    search = request.query_params.get('search', '').strip()
    include_unloaded = request.query_params.get('include_unloaded') == 'true'
    qs = Pallet.objects.select_related('location', 'loaded_by')
    if not include_unloaded or request.user.role not in ('auditor', 'admin'):
        qs = qs.filter(unloaded_at__isnull=True)
    if search:
        qs = qs.filter(Q(pallet_number__icontains=search) | Q(barcode__icontains=search) | Q(item_name__icontains=search))
    return Response([pallet_summary(p) for p in qs.order_by('-loaded_at')])


def pallet_summary(p):
    return {'id': p.id, 'pallet_number': p.pallet_number, 'barcode': p.barcode, 'item_name': p.item_name,
            'quantity': p.quantity, 'location': p.location.code, 'loaded_at': p.loaded_at, 'unloaded_at': p.unloaded_at}


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def pallet_detail(request, pallet_id):
    try:
        p = Pallet.objects.select_related('location', 'loaded_by', 'unloaded_by').get(id=pallet_id)
    except Pallet.DoesNotExist:
        raise APIError('VALIDATION_ERROR', 'Pallet not found.', 404)
    age_seconds = int((timezone.now() - p.loaded_at).total_seconds())
    return Response({'id': p.id, 'pallet_number': p.pallet_number, 'barcode': p.barcode, 'item_name': p.item_name,
                     'quantity': p.quantity, 'location': p.location.code, 'loaded_by': p.loaded_by.username,
                     'loaded_at': p.loaded_at, 'unloaded_by': p.unloaded_by.username if p.unloaded_by else None,
                     'unloaded_at': p.unloaded_at, 'age': age_seconds})


@api_view(['POST'])
@permission_classes([IsTechnicianOrAdmin])
def load_view(request):
    p = load_pallet(user=request.user, pallet_number=request.data.get('pallet_number'),
                    barcode=request.data.get('barcode'), item_name=request.data.get('item_name'),
                    quantity=request.data.get('quantity'), destination_code=request.data.get('destination'))
    occupied = live_occupied_count()
    return Response({'pallet': pallet_detail_data(p), 'counts': {'occupied': occupied, 'free': 24 - occupied, 'total_storage': 24}}, status=201)


def pallet_detail_data(p):
    return {'id': p.id, 'pallet_number': p.pallet_number, 'barcode': p.barcode, 'item_name': p.item_name,
            'quantity': p.quantity, 'location': p.location.code}


@api_view(['POST'])
@permission_classes([IsTechnicianOrAdmin])
def unload_view(request, location_code):
    p = unload_pallet(user=request.user, location_code=location_code)
    occupied = live_occupied_count()
    return Response({'pallet': pallet_detail_data(p), 'counts': {'occupied': occupied, 'free': 24 - occupied, 'total_storage': 24}})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def shuttle_view(request):
    shuttle, _ = Shuttle.objects.get_or_create(id=1, defaults={'identifier': 'SHUTTLE-01', 'status': 'IDLE', 'battery_percent': 87})
    return Response({'identifier': shuttle.identifier, 'status': shuttle.status,
                     'battery_percent': shuttle.battery_percent, 'updated_at': shuttle.updated_at})


@api_view(['GET'])
@permission_classes([IsAuditorOrAdmin])
def dashboard_summary(request):
    active = Pallet.objects.filter(unloaded_at__isnull=True)
    occupied = active.count()
    today = timezone.localdate()
    today_events = StockEvent.objects.filter(created_at__date=today)
    oldest = active.order_by('loaded_at').first()
    return Response({'occupied': occupied, 'free': 24 - occupied, 'utilisation_percent': round(occupied / 24 * 100, 1),
                     'total_quantity': active.aggregate(total=Sum('quantity'))['total'] or 0,
                     'oldest_pallet': {'pallet_number': oldest.pallet_number, 'loaded_at': oldest.loaded_at} if oldest else None,
                     'loads_today': today_events.filter(event_type='LOAD').count(),
                     'unloads_today': today_events.filter(event_type='UNLOAD').count()})


@api_view(['GET'])
@permission_classes([IsAuditorOrAdmin])
def dashboard_history(request):
    try:
        days = max(1, min(90, int(request.query_params.get('days', 7))))
    except ValueError:
        days = 7
    if days != 7:
        days = 7
    today = timezone.localdate()
    snapshots = {item.date: item.occupied_count for item in OccupancySnapshot.objects.filter(date__gte=today.replace(day=1)).order_by('date')}
    result = []
    carried = 0
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        if day in snapshots:
            carried = snapshots[day]
        occupied = live_occupied_count() if day == today else carried
        result.append({'date': day.isoformat(), 'occupied': occupied, 'free': 24 - occupied})
    return Response(result)


@api_view(['GET'])
@permission_classes([IsAuditorOrAdmin])
def dashboard_events(request):
    try:
        limit = max(1, min(100, int(request.query_params.get('limit', 20))))
    except ValueError:
        limit = 20
    events = StockEvent.objects.select_related('performed_by').order_by('-created_at')[:limit]
    return Response([{'id': e.id, 'event_type': e.event_type, 'pallet_number': e.pallet_number,
                      'barcode': e.barcode, 'item_name': e.item_name, 'quantity': e.quantity,
                      'location_code': e.location_code, 'performed_by': e.performed_by.username,
                      'created_at': e.created_at} for e in events])


def user_payload(user):
    return {'id': user.id, 'username': user.username, 'role': user.role, 'is_active': user.is_active}


@api_view(['GET', 'POST'])
@permission_classes([IsAdminRole])
def user_list_create(request):
    User = get_user_model()
    if request.method == 'GET':
        return Response([user_payload(u) for u in User.objects.all().order_by('username')])
    username = str(request.data.get('username', '')).strip()
    password = str(request.data.get('password', ''))
    role = str(request.data.get('role', '')).strip()
    if role not in ('admin', 'auditor', 'technician'):
        raise APIError('VALIDATION_ERROR', 'Invalid role.', 400, {'role': ['Role must be admin, auditor or technician.']})
    if User.objects.filter(username__iexact=username).exists():
        raise APIError('VALIDATION_ERROR', 'Username already exists.', 409, {'username': ['Username already exists.']})
    if any(ch.isspace() for ch in password):
        raise APIError('VALIDATION_ERROR', 'Password cannot contain whitespace.', 400, {'password': ['Password cannot contain whitespace.']})
    try:
        validate_password(password)
    except ValidationError as exc:
        raise APIError('VALIDATION_ERROR', 'Password does not meet policy.', 400, {'password': list(exc.messages)})
    user = User.objects.create_user(username=username, password=password, role=role)
    return Response(user_payload(user), status=201)


@api_view(['PATCH', 'DELETE'])
@permission_classes([IsAdminRole])
def user_update_delete(request, user_id):
    User = get_user_model()
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        raise APIError('VALIDATION_ERROR', 'User not found.', 404)
    if request.method == 'PATCH':
        if 'role' in request.data:
            role = request.data['role']
            if role not in ('admin', 'auditor', 'technician'):
                raise APIError('VALIDATION_ERROR', 'Invalid role.', 400, {'role': ['Invalid role.']})
            if user.id == request.user.id and role != 'admin':
                raise APIError('VALIDATION_ERROR', 'You cannot demote yourself.', 409)
            if user.role == 'admin' and role != 'admin' and User.objects.filter(role='admin', is_active=True).count() <= 1:
                raise APIError('VALIDATION_ERROR', 'Cannot demote the last active admin.', 409)
            user.role = role
        if 'is_active' in request.data:
            active = request.data['is_active']
            if isinstance(active, bool) and not active:
                if user.id == request.user.id:
                    raise APIError('VALIDATION_ERROR', 'You cannot deactivate yourself.', 409)
                if user.role == 'admin' and user.is_active and User.objects.filter(role='admin', is_active=True).count() <= 1:
                    raise APIError('VALIDATION_ERROR', 'Cannot deactivate the last active admin.', 409)
            if isinstance(active, bool):
                user.is_active = active
                if not active:
                    Token.objects.filter(user=user).delete()
        user.save()
        return Response(user_payload(user))
    if user.id == request.user.id:
        raise APIError('VALIDATION_ERROR', 'You cannot deactivate yourself.', 409)
    if user.role == 'admin' and user.is_active and User.objects.filter(role='admin', is_active=True).count() <= 1:
        raise APIError('VALIDATION_ERROR', 'Cannot deactivate the last active admin.', 409)
    user.is_active = False
    user.save(update_fields=['is_active'])
    Token.objects.filter(user=user).delete()
    return Response({'detail': 'User access removed.'})


@api_view(['POST'])
@permission_classes([IsAdminRole])
def set_password(request, user_id):
    User = get_user_model()
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        raise APIError('VALIDATION_ERROR', 'User not found.', 404)
    password = str(request.data.get('password', ''))
    if any(ch.isspace() for ch in password):
        raise APIError('VALIDATION_ERROR', 'Password cannot contain whitespace.', 400, {'password': ['Password cannot contain whitespace.']})
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise APIError('VALIDATION_ERROR', 'Password does not meet policy.', 400, {'password': list(exc.messages)})
    user.set_password(password)
    user.save(update_fields=['password'])
    Token.objects.filter(user=user).delete()
    return Response({'detail': 'Password updated.'})
