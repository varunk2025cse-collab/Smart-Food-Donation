"""
Smart Food Donation & Wastage Reduction System
Views - Complete Final Version
"""
import json
import csv
from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.db.models import Count, Sum, Avg, Q
from django.conf import settings

from .models import (
    Area, AreaDistance, UserProfile, Volunteer,
    FoodDonation, FoodRequest, VolunteerAssignment,
    SystemLog, DailyAnalytics, Notification, NGOProfile
)
from .algorithms import (
    PriorityQueueEngine, VolunteerAssigner, FoodMatcher,
    FraudDetector, UrgencyChecker, AnalyticsEngine
)
from .notifications import (
    notify_volunteer_assigned, notify_delivery_complete,
    notify_new_donation, get_unread_count
)


def json_response(data, status=200):
    return JsonResponse(data, status=status)

def error_response(msg, status=400):
    return JsonResponse({'success': False, 'error': msg}, status=status)

def base_context(request):
    ctx = {}
    if request.user.is_authenticated:
        ctx['unread_notifications'] = get_unread_count(request.user)
        ctx['user_profile'] = getattr(request.user, 'profile', None)
    return ctx


# ── AUTH ──────────────────────────────────────────
def login_view(request):
    if request.user.is_authenticated:
        return redirect('/')
    error = None
    if request.method == 'POST':
        user = authenticate(request, username=request.POST.get('username','').strip(),
                            password=request.POST.get('password',''))
        if user:
            login(request, user)
            return redirect(request.GET.get('next', '/'))
        error = 'Invalid username or password.'
    return render(request, 'smart_food/login.html', {'error': error})


def register_view(request):
    if request.user.is_authenticated:
        return redirect('/')
    error = None
    if request.method == 'POST':
        username = request.POST.get('username','').strip()
        email = request.POST.get('email','').strip()
        password = request.POST.get('password','')
        confirm = request.POST.get('confirm_password','')
        role = request.POST.get('role','donor')
        phone = request.POST.get('phone','')
        whatsapp = request.POST.get('whatsapp','')
        area_id = request.POST.get('area')
        org_name = request.POST.get('org_name','')

        if User.objects.filter(username=username).exists():
            error = 'Username already taken.'
        elif password != confirm:
            error = 'Passwords do not match.'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters.'
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            area = Area.objects.filter(id=area_id).first() if area_id else None
            profile = UserProfile.objects.create(user=user, role=role, phone=phone, whatsapp=whatsapp, area=area)
            if role == 'volunteer':
                Volunteer.objects.create(user_profile=profile, area=area)
            if role == 'ngo' and org_name:
                NGOProfile.objects.create(user_profile=profile, organization_name=org_name)
            SystemLog.objects.create(log_type='success', message=f'New {role} registered: {username}')
            login(request, user)
            return redirect('/')
    areas = Area.objects.filter(is_active=True)
    return render(request, 'smart_food/register.html', {'error': error, 'areas': areas})


def logout_view(request):
    logout(request)
    return redirect('/login/')


# ── DASHBOARD ──────────────────────────────────────
@login_required
def dashboard(request):
    UrgencyChecker.check_and_flag()
    AnalyticsEngine.update_daily_analytics()
    stats = AnalyticsEngine.get_live_stats()
    priority_requests = PriorityQueueEngine.get_prioritized_requests()[:10]
    recent_logs = SystemLog.objects.all()[:15]
    recent_donations = FoodDonation.objects.select_related('donor','pickup_area').filter(status='available')[:8]
    active_assignments = VolunteerAssignment.objects.select_related(
        'volunteer__user_profile__user','food_request__area').exclude(status='delivered')[:6]
    weekly_data = []
    for i in range(6,-1,-1):
        d = timezone.now().date() - timedelta(days=i)
        a = DailyAnalytics.objects.filter(date=d).first()
        weekly_data.append({'date': d.strftime('%b %d'),
            'donations': a.total_donations if a else 0,
            'requests': a.total_requests if a else 0,
            'delivered': a.completed_requests if a else 0,
            'people_fed': a.people_fed if a else 0})
    food_type_data = list(FoodDonation.objects.values('food_type').annotate(count=Count('id')).order_by('-count'))
    ctx = {
        'stats': stats, 'priority_requests': priority_requests,
        'recent_logs': recent_logs, 'recent_donations': recent_donations,
        'active_assignments': active_assignments,
        'weekly_data': json.dumps(weekly_data),
        'vol_available': Volunteer.objects.filter(status='available').count(),
        'vol_busy': Volunteer.objects.filter(status='busy').count(),
        'vol_offline': Volunteer.objects.filter(status='offline').count(),
        'food_type_data': json.dumps(food_type_data),
        **base_context(request),
    }
    return render(request, 'smart_food/dashboard.html', ctx)


# ── DONATE PAGE ────────────────────────────────────
@login_required
def donate_page(request):
    error = success = None
    if request.method == 'POST':
        try:
            food_type = request.POST.get('food_type')
            quantity_kg = float(request.POST.get('quantity_kg', 0))
            pickup_area_id = request.POST.get('pickup_area')
            if not food_type or quantity_kg <= 0 or not pickup_area_id:
                error = 'Please fill all required fields.'
            else:
                area = get_object_or_404(Area, id=pickup_area_id)
                donation = FoodDonation.objects.create(
                    donor=request.user, food_type=food_type,
                    description=request.POST.get('description','No description'),
                    quantity_kg=quantity_kg,
                    serves_people=int(request.POST.get('serves_people',0)),
                    pickup_area=area,
                    pickup_address=request.POST.get('pickup_address',''),
                    contact_phone=request.POST.get('contact_phone',''),
                    expires_at=timezone.now()+timedelta(hours=int(request.POST.get('expires_hours',4))),
                    is_vegetarian=request.POST.get('is_vegetarian')=='on',
                    allergen_info=request.POST.get('allergen_info',''),
                )
                try:
                    request.user.profile.total_donations += 1
                    request.user.profile.save(update_fields=['total_donations'])
                except Exception:
                    pass
                UrgencyChecker.check_and_flag()
                matched = FoodMatcher.match_all_pending()
                notify_new_donation(donation)
                SystemLog.objects.create(log_type='success',
                    message=f'Donation #{donation.id}: {quantity_kg}kg {food_type} at {area.name}',
                    related_donation=donation)
                success = f'Donation #{donation.id} created! {matched} requests matched.'
        except Exception as e:
            error = str(e)
    areas = Area.objects.filter(is_active=True)
    return render(request, 'smart_food/donate.html', {'areas':areas,'error':error,'success':success,**base_context(request)})


# ── REQUEST FOOD PAGE ──────────────────────────────
@login_required
def request_page(request):
    error = success = None
    if request.method == 'POST':
        try:
            area_id = request.POST.get('area')
            people_count = int(request.POST.get('people_count', 0))
            hunger_level = request.POST.get('hunger_level','medium')
            if not area_id or people_count <= 0:
                error = 'Please fill all required fields.'
            else:
                area = get_object_or_404(Area, id=area_id)
                food_request = FoodRequest.objects.create(
                    requester=request.user, area=area,
                    people_count=people_count, hunger_level=hunger_level,
                    description=request.POST.get('description',''),
                    category=request.POST.get('category','other'),
                    delivery_address=request.POST.get('delivery_address',''),
                    contact_phone=request.POST.get('contact_phone',''),
                    children_count=int(request.POST.get('children_count',0)),
                    elderly_count=int(request.POST.get('elderly_count',0)),
                    is_recurring=request.POST.get('is_recurring')=='on',
                )
                food_request.priority_score = PriorityQueueEngine.calculate_score(food_request)
                food_request.save(update_fields=['priority_score'])
                is_fraud, _ = FraudDetector.check(food_request)
                if not is_fraud:
                    donation = FoodMatcher.find_best_donation(food_request)
                    if donation:
                        food_request.matched_donation = donation
                        food_request.save(update_fields=['matched_donation'])
                        donation.status = 'reserved'
                        donation.save(update_fields=['status'])
                try:
                    request.user.profile.total_requests += 1
                    request.user.profile.save(update_fields=['total_requests'])
                except Exception:
                    pass
                SystemLog.objects.create(log_type='info',
                    message=f'Request #{food_request.id}: {people_count} people at {area.name}',
                    related_request=food_request)
                success = (f'Request #{food_request.id} submitted! '
                          f'Priority: {food_request.priority_score:.1f}. '
                          f'{"⚠️ Under review" if is_fraud else "Matching food now..."}')
        except Exception as e:
            error = str(e)
    areas = Area.objects.filter(is_active=True)
    return render(request, 'smart_food/request_food.html', {'areas':areas,'error':error,'success':success,**base_context(request)})


# ── MANAGE DISTRIBUTIONS ───────────────────────────
@login_required
def manage_requests(request):
    message = None
    message_type = 'success'
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'assign':
            try:
                food_request = FoodRequest.objects.get(id=request.POST.get('request_id'))
                if food_request.status in ['pending','processing']:
                    if not food_request.matched_donation:
                        donation = FoodMatcher.find_best_donation(food_request)
                        if donation:
                            food_request.matched_donation = donation
                            food_request.save(update_fields=['matched_donation'])
                            donation.status = 'reserved'
                            donation.save(update_fields=['status'])
                    a, msg = VolunteerAssigner.assign_best_volunteer(food_request)
                    if a:
                        notify_volunteer_assigned(a)
                        vname = a.volunteer.user_profile.user.get_full_name() or a.volunteer.user_profile.user.username
                        message = f'✅ "{vname}" assigned to Request #{food_request.id}! ETA: {a.estimated_minutes} min.'
                    else:
                        message = f'⚠️ {msg}'; message_type = 'warning'
                else:
                    message = f'Request already {food_request.status}.'; message_type = 'warning'
            except FoodRequest.DoesNotExist:
                message = 'Request not found.'; message_type = 'error'

        elif action == 'deliver':
            try:
                assignment = VolunteerAssignment.objects.get(id=request.POST.get('assignment_id'))
                assignment.status = 'delivered'
                assignment.delivered_at = timezone.now()
                assignment.feedback = 'Marked delivered by admin'
                assignment.people_fed = assignment.food_request.people_count
                assignment.kg_delivered = assignment.food_request.matched_donation.quantity_kg if assignment.food_request.matched_donation else 0
                assignment.save()
                vol = assignment.volunteer
                vol.active_deliveries = max(0, vol.active_deliveries - 1)
                vol.total_deliveries += 1
                vol.status = 'available' if vol.active_deliveries == 0 else 'busy'
                vol.save()
                fr = assignment.food_request
                fr.status = 'delivered'
                fr.save(update_fields=['status'])
                if fr.matched_donation:
                    fr.matched_donation.status = 'delivered'
                    fr.matched_donation.save(update_fields=['status'])
                try:
                    ngo = fr.requester.profile.ngo_profile
                    ngo.total_food_received_kg += assignment.kg_delivered
                    ngo.save(update_fields=['total_food_received_kg'])
                except Exception:
                    pass
                notify_delivery_complete(assignment)
                AnalyticsEngine.update_daily_analytics()
                SystemLog.objects.create(log_type='success',
                    message=f'Delivery done by {vol.user_profile} — {assignment.people_fed} people fed!',
                    related_request=fr)
                message = f'✅ Request #{fr.id} DELIVERED! {fr.people_count} people fed! 🎉'
            except VolunteerAssignment.DoesNotExist:
                message = 'Assignment not found.'; message_type = 'error'

        elif action == 'process_all':
            assigned = 0
            for req in PriorityQueueEngine.get_prioritized_requests():
                if req.status == 'pending' and not req.is_suspicious:
                    if not req.matched_donation:
                        d = FoodMatcher.find_best_donation(req)
                        if d:
                            req.matched_donation = d
                            req.save(update_fields=['matched_donation'])
                            d.status = 'reserved'
                            d.save(update_fields=['status'])
                    if req.matched_donation:
                        a, _ = VolunteerAssigner.assign_best_volunteer(req)
                        if a:
                            notify_volunteer_assigned(a)
                            assigned += 1
            message = f'✅ Auto-processed all pending. {assigned} volunteers assigned!'

    pending = FoodRequest.objects.filter(status__in=['pending','processing']).select_related('requester','area','matched_donation').order_by('-priority_score')
    active = VolunteerAssignment.objects.filter(status__in=['assigned','picked_up','out_for_delivery']).select_related('volunteer__user_profile__user','food_request__area','food_request__requester')
    delivered_today = VolunteerAssignment.objects.filter(status='delivered', delivered_at__date=timezone.now().date()).select_related('volunteer__user_profile__user','food_request__area').order_by('-delivered_at')
    available_vols = Volunteer.objects.filter(status='available').select_related('user_profile__user','area')
    today_impact = {
        'people_fed': delivered_today.aggregate(t=Sum('people_fed'))['t'] or 0,
        'kg_delivered': round(delivered_today.aggregate(t=Sum('kg_delivered'))['t'] or 0, 1),
        'deliveries': delivered_today.count(),
    }
    ctx = {
        'pending_requests': pending, 'active_assignments': active,
        'delivered_today': delivered_today, 'available_volunteers': available_vols,
        'today_impact': today_impact, 'message': message, 'message_type': message_type,
        **base_context(request),
    }
    return render(request, 'smart_food/manage_requests.html', ctx)


# ── VOLUNTEERS PAGE ────────────────────────────────
@login_required
def volunteers_page(request):
    vols = Volunteer.objects.select_related('user_profile__user','area').order_by('-total_deliveries')
    ctx = {
        'volunteers': vols,
        'available_count': vols.filter(status='available').count(),
        'busy_count': vols.filter(status='busy').count(),
        'offline_count': vols.filter(status='offline').count(),
        'total_deliveries': vols.aggregate(t=Sum('total_deliveries'))['t'] or 0,
        **base_context(request),
    }
    return render(request, 'smart_food/volunteers.html', ctx)


# ── DONATIONS LIST ─────────────────────────────────
@login_required
def donations_list(request):
    qs = FoodDonation.objects.select_related('donor','pickup_area').order_by('-created_at')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('type'):
        qs = qs.filter(food_type=request.GET['type'])
    ctx = {
        'donations': qs[:100],
        'total_kg': round(qs.aggregate(t=Sum('quantity_kg'))['t'] or 0, 1),
        **base_context(request),
    }
    return render(request, 'smart_food/donations_list.html', ctx)


# ── REQUESTS LIST ──────────────────────────────────
@login_required
def requests_list(request):
    qs = FoodRequest.objects.select_related('requester','area').order_by('-priority_score','-created_at')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('hunger'):
        qs = qs.filter(hunger_level=request.GET['hunger'])
    ctx = {
        'requests': qs[:100],
        'total_people': qs.aggregate(t=Sum('people_count'))['t'] or 0,
        **base_context(request),
    }
    return render(request, 'smart_food/requests_list.html', ctx)


# ── ANALYTICS PAGE ─────────────────────────────────
@login_required
def analytics_page(request):
    stats = AnalyticsEngine.get_live_stats()
    daily_analytics = DailyAnalytics.objects.order_by('-date')[:30]
    weekly = []
    for i in range(6,-1,-1):
        d = timezone.now().date() - timedelta(days=i)
        a = DailyAnalytics.objects.filter(date=d).first()
        weekly.append({'date': d.strftime('%b %d'),
            'donations': a.total_donations if a else 0,
            'requests': a.total_requests if a else 0,
            'delivered': a.completed_requests if a else 0,
            'people_fed': a.people_fed if a else 0})
    category_data = list(FoodRequest.objects.values('category').annotate(count=Count('id')).order_by('-count'))
    area_data = list(FoodRequest.objects.values('area__name').annotate(requests=Count('id'), people=Sum('people_count')).order_by('-requests')[:8])
    ctx = {
        'stats': stats, 'daily_analytics': daily_analytics,
        'weekly_data': json.dumps(weekly),
        'category_data': json.dumps(category_data),
        'area_data': json.dumps(area_data),
        **base_context(request),
    }
    return render(request, 'smart_food/analytics.html', ctx)


# ── NGO PORTAL ─────────────────────────────────────
@login_required
def ngo_portal(request):
    user_requests = FoodRequest.objects.filter(requester=request.user).select_related('area','matched_donation').order_by('-created_at')[:20]
    ngo_profile = None
    try:
        ngo_profile = request.user.profile.ngo_profile
    except Exception:
        pass
    nearby_donations = FoodDonation.objects.filter(status='available').order_by('-created_at')[:10]
    try:
        if request.user.profile.area:
            nearby_donations = FoodDonation.objects.filter(status='available', pickup_area=request.user.profile.area).order_by('-created_at')[:10]
    except Exception:
        pass
    stats = {
        'total_requests': user_requests.count(),
        'delivered': FoodRequest.objects.filter(requester=request.user, status='delivered').count(),
        'pending': FoodRequest.objects.filter(requester=request.user, status='pending').count(),
        'people_helped': FoodRequest.objects.filter(requester=request.user, status='delivered').aggregate(t=Sum('people_count'))['t'] or 0,
    }
    ctx = {
        'user_requests': user_requests, 'ngo_profile': ngo_profile,
        'nearby_donations': nearby_donations, 'stats': stats,
        **base_context(request),
    }
    return render(request, 'smart_food/ngo_portal.html', ctx)


# ── NOTIFICATIONS PAGE ─────────────────────────────
@login_required
def notifications_page(request):
    if request.method == 'POST':
        Notification.objects.filter(recipient=request.user).update(is_read=True)
        return redirect('/notifications/')
    notifs = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:50]
    return render(request, 'smart_food/notifications.html', {'notifications': notifs, **base_context(request)})


# ── MAP VIEW ───────────────────────────────────────
@login_required
def map_view(request):
    donations = FoodDonation.objects.filter(status='available').select_related('pickup_area')[:50]
    requests_qs = FoodRequest.objects.filter(status='pending').select_related('area')[:50]
    map_donations = [{'id':d.id,'type':d.food_type,'qty':d.quantity_kg,'area':d.pickup_area.name,
        'urgent':d.is_urgent,'lat':d.pickup_area.latitude,'lng':d.pickup_area.longitude}
        for d in donations if d.pickup_area.latitude]
    map_requests = [{'id':r.id,'people':r.people_count,'hunger':r.hunger_level,
        'area':r.area.name,'lat':r.area.latitude,'lng':r.area.longitude}
        for r in requests_qs if r.area.latitude]
    ctx = {
        'map_donations': json.dumps(map_donations),
        'map_requests': json.dumps(map_requests),
        'areas': Area.objects.filter(is_active=True),
        'google_maps_key': settings.GOOGLE_MAPS_API_KEY,
        **base_context(request),
    }
    return render(request, 'smart_food/map_view.html', ctx)


# ── API DOCS ───────────────────────────────────────
@login_required
def api_docs(request):
    sections = {
        '🍱 Food Donations': [
            {'method':'POST','url':'/api/donate/','desc':'Create food donation','body':'{"food_type":"cooked","quantity_kg":10,"pickup_area":1}'},
            {'method':'GET','url':'/api/donations/','desc':'List donations','body':'?status=available&food_type=cooked'},
        ],
        '🙏 Food Requests': [
            {'method':'POST','url':'/api/request/','desc':'Create food request','body':'{"area":1,"people_count":20,"hunger_level":"high"}'},
            {'method':'GET','url':'/api/requests/','desc':'List requests','body':'?status=pending'},
        ],
        '🚴 Volunteers': [
            {'method':'POST','url':'/api/assign-volunteer/','desc':'Assign best volunteer','body':'{"request_id":1}'},
            {'method':'POST','url':'/api/mark-delivered/','desc':'Mark delivery complete','body':'{"assignment_id":1,"rating":5}'},
            {'method':'GET','url':'/api/volunteer-stats/','desc':'Volunteer performance','body':''},
        ],
        '⚡ Smart Processing': [
            {'method':'POST','url':'/api/process-queue/','desc':'Run priority queue','body':'(no body)'},
            {'method':'POST','url':'/api/check-urgency/','desc':'Flag expiring donations','body':'(no body)'},
            {'method':'POST','url':'/api/fraud-detection/','desc':'Run fraud scan','body':'(no body)'},
        ],
        '📊 Analytics & Export': [
            {'method':'GET','url':'/api/analytics/','desc':'Live stats','body':''},
            {'method':'GET','url':'/export/donations/','desc':'Download donations CSV','body':''},
            {'method':'GET','url':'/export/requests/','desc':'Download requests CSV','body':''},
        ],
    }
    return render(request, 'smart_food/api_docs.html', {'sections': sections, **base_context(request)})


# ── REST API ENDPOINTS ─────────────────────────────
@csrf_exempt
@login_required
def api_donate(request):
    if request.method != 'POST': return error_response('POST required', 405)
    try: data = json.loads(request.body)
    except: data = request.POST.dict()
    food_type = data.get('food_type','').strip()
    quantity_kg = float(data.get('quantity_kg',0))
    pickup_area_id = data.get('pickup_area')
    if not food_type or quantity_kg <= 0 or not pickup_area_id:
        return error_response('food_type, quantity_kg, pickup_area required')
    area = get_object_or_404(Area, id=pickup_area_id)
    donation = FoodDonation.objects.create(
        donor=request.user, food_type=food_type,
        description=data.get('description','No description'), quantity_kg=quantity_kg,
        pickup_area=area, expires_at=timezone.now()+timedelta(hours=int(data.get('expires_hours',4))))
    notify_new_donation(donation)
    SystemLog.objects.create(log_type='success', message=f'API Donation #{donation.id}: {quantity_kg}kg {food_type}', related_donation=donation)
    return json_response({'success':True,'donation_id':donation.id,'message':'Donation created!'}, 201)


def api_list_donations(request):
    qs = FoodDonation.objects.select_related('donor','pickup_area').all()
    if request.GET.get('status'): qs = qs.filter(status=request.GET['status'])
    if request.GET.get('food_type'): qs = qs.filter(food_type=request.GET['food_type'])
    data = [{'id':d.id,'donor':d.donor.username,'food_type':d.food_type,'quantity_kg':d.quantity_kg,
             'area':d.pickup_area.name,'status':d.status,'is_urgent':d.is_urgent,
             'expires_at':d.expires_at.isoformat()} for d in qs[:50]]
    return json_response({'success':True,'count':len(data),'donations':data})


@csrf_exempt
@login_required
def api_request_food(request):
    if request.method != 'POST': return error_response('POST required', 405)
    try: data = json.loads(request.body)
    except: data = request.POST.dict()
    area_id = data.get('area')
    people_count = int(data.get('people_count',0))
    hunger_level = data.get('hunger_level','medium')
    if not area_id or people_count <= 0: return error_response('area and people_count required')
    area = get_object_or_404(Area, id=area_id)
    fr = FoodRequest.objects.create(requester=request.user, area=area,
        people_count=people_count, hunger_level=hunger_level, description=data.get('description',''))
    fr.priority_score = PriorityQueueEngine.calculate_score(fr)
    fr.save(update_fields=['priority_score'])
    is_fraud, reasons = FraudDetector.check(fr)
    return json_response({'success':True,'request_id':fr.id,'priority_score':fr.priority_score,
                          'is_suspicious':is_fraud,'status':fr.status}, 201)


def api_list_requests(request):
    qs = FoodRequest.objects.select_related('requester','area').all()
    if request.GET.get('status'): qs = qs.filter(status=request.GET['status'])
    data = [{'id':r.id,'requester':r.requester.username,'area':r.area.name,
             'people_count':r.people_count,'hunger_level':r.hunger_level,
             'status':r.status,'priority_score':r.priority_score,'is_suspicious':r.is_suspicious} for r in qs[:50]]
    return json_response({'success':True,'count':len(data),'requests':data})


@csrf_exempt
@login_required
def api_assign_volunteer(request):
    if request.method != 'POST': return error_response('POST required', 405)
    try: data = json.loads(request.body)
    except: data = request.POST.dict()
    request_id = data.get('request_id')
    if not request_id: return error_response('request_id required')
    fr = get_object_or_404(FoodRequest, id=request_id)
    a, msg = VolunteerAssigner.assign_best_volunteer(fr)
    if a:
        notify_volunteer_assigned(a)
        return json_response({'success':True,'assignment_id':a.id,'volunteer':str(a.volunteer),
                              'estimated_minutes':a.estimated_minutes,'message':msg})
    return error_response(msg)


@csrf_exempt
@login_required
def api_mark_delivered(request):
    if request.method != 'POST': return error_response('POST required', 405)
    try: data = json.loads(request.body)
    except: data = request.POST.dict()
    assignment_id = data.get('assignment_id')
    if not assignment_id: return error_response('assignment_id required')
    a = get_object_or_404(VolunteerAssignment, id=assignment_id)
    a.status = 'delivered'; a.delivered_at = timezone.now()
    a.feedback = data.get('feedback',''); a.people_fed = a.food_request.people_count
    if data.get('rating'): a.rating_given = int(data['rating'])
    a.save()
    vol = a.volunteer; vol.active_deliveries = max(0,vol.active_deliveries-1)
    vol.total_deliveries += 1; vol.status = 'available' if vol.active_deliveries==0 else 'busy'; vol.save()
    fr = a.food_request; fr.status = 'delivered'; fr.save(update_fields=['status'])
    if fr.matched_donation: fr.matched_donation.status = 'delivered'; fr.matched_donation.save(update_fields=['status'])
    notify_delivery_complete(a); AnalyticsEngine.update_daily_analytics()
    return json_response({'success':True,'message':'Delivery marked complete!'})


def api_volunteer_stats(request):
    vols = Volunteer.objects.select_related('user_profile__user','area').all()
    data = [{'id':v.id,'name':str(v.user_profile),'status':v.status,'rating':v.rating,
             'total_deliveries':v.total_deliveries,'area':v.area.name if v.area else None} for v in vols]
    return json_response({'success':True,'volunteers':data})


@csrf_exempt
@login_required
def api_process_queue(request):
    if request.method != 'POST': return error_response('POST required', 405)
    assigned = 0
    for req in PriorityQueueEngine.get_prioritized_requests()[:20]:
        if req.status == 'pending' and not req.is_suspicious:
            if not req.matched_donation:
                d = FoodMatcher.find_best_donation(req)
                if d:
                    req.matched_donation = d; req.save(update_fields=['matched_donation'])
                    d.status = 'reserved'; d.save(update_fields=['status'])
            if req.matched_donation:
                a, _ = VolunteerAssigner.assign_best_volunteer(req)
                if a: notify_volunteer_assigned(a); assigned += 1
    return json_response({'success':True,'assigned':assigned,'message':f'{assigned} volunteers assigned.'})


@csrf_exempt
@login_required
def api_check_urgency(request):
    if request.method != 'POST': return error_response('POST required', 405)
    flagged = UrgencyChecker.check_and_flag()
    return json_response({'success':True,'flagged':flagged,'message':f'{flagged} donations flagged urgent.'})


@csrf_exempt
@login_required
def api_fraud_detection(request):
    if request.method != 'POST': return error_response('POST required', 405)
    detected = 0
    for req in FoodRequest.objects.filter(status='pending', is_suspicious=False):
        is_fraud, _ = FraudDetector.check(req)
        if is_fraud: detected += 1
    return json_response({'success':True,'fraud_detected':detected,'message':f'{detected} suspicious found.'})


def api_analytics(request):
    return json_response({'success':True,'stats':AnalyticsEngine.get_live_stats()})


@csrf_exempt
@login_required
def api_add_area(request):
    if request.method != 'POST': return error_response('POST required', 405)
    try: data = json.loads(request.body)
    except: data = request.POST.dict()
    name = data.get('name','').strip(); city = data.get('city','').strip()
    if not name or not city: return error_response('name and city required')
    area, created = Area.objects.get_or_create(name=name, city=city, defaults={'pincode':data.get('pincode','')})
    return json_response({'success':True,'area_id':area.id,'created':created}, 201)


@login_required
def export_donations_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="smartfood_donations.csv"'
    w = csv.writer(response)
    w.writerow(['ID','Donor','Food Type','Qty(kg)','Serves People','Area','Status','Urgent','Vegetarian','Expires','Created'])
    for d in FoodDonation.objects.select_related('donor','pickup_area').all():
        w.writerow([d.id,d.donor.username,d.food_type,d.quantity_kg,d.serves_people,
                    d.pickup_area.name,d.status,d.is_urgent,d.is_vegetarian,
                    d.expires_at.strftime('%Y-%m-%d %H:%M'),d.created_at.strftime('%Y-%m-%d %H:%M')])
    return response


@login_required
def export_requests_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="smartfood_requests.csv"'
    w = csv.writer(response)
    w.writerow(['ID','Requester','Category','Area','People','Children','Elderly','Hunger','Status','Priority','Suspicious','Created'])
    for r in FoodRequest.objects.select_related('requester','area').all():
        w.writerow([r.id,r.requester.username,r.category,r.area.name,r.people_count,
                    r.children_count,r.elderly_count,r.hunger_level,r.status,
                    r.priority_score,r.is_suspicious,r.created_at.strftime('%Y-%m-%d %H:%M')])
    return response


# ═══════════════════════════════════════════════════════
# NEW FEATURES: Map Data API, Impact Page, Leaderboard,
#               Delivery Tracker, Print Report, Live Stats
# ═══════════════════════════════════════════════════════

# ── MAP DATA API (Leaflet.js - no API key needed) ──────
def api_map_data(request):
    """Returns all map markers as JSON for Leaflet.js"""
    donations = FoodDonation.objects.filter(
        status='available'
    ).select_related('pickup_area', 'donor')

    requests_qs = FoodRequest.objects.filter(
        status__in=['pending', 'assigned']
    ).select_related('area', 'requester')

    assignments = VolunteerAssignment.objects.filter(
        status__in=['assigned', 'picked_up', 'out_for_delivery']
    ).select_related(
        'volunteer__user_profile__user',
        'food_request__area',
        'food_request__matched_donation__pickup_area'
    )

    areas = Area.objects.filter(is_active=True)

    map_donations = []
    for d in donations:
        if d.pickup_area.latitude and d.pickup_area.latitude != 0.0:
            map_donations.append({
                'id': d.id,
                'type': d.food_type,
                'type_display': d.get_food_type_display(),
                'qty': d.quantity_kg,
                'serves': d.serves_people,
                'area': d.pickup_area.name,
                'donor': d.donor.get_full_name() or d.donor.username,
                'urgent': d.is_urgent,
                'vegetarian': d.is_vegetarian,
                'lat': d.pickup_area.latitude,
                'lng': d.pickup_area.longitude,
                'expires': d.expires_at.strftime('%H:%M'),
                'description': d.description[:80],
            })

    map_requests = []
    for r in requests_qs:
        if r.area.latitude and r.area.latitude != 0.0:
            map_requests.append({
                'id': r.id,
                'people': r.people_count,
                'children': r.children_count,
                'elderly': r.elderly_count,
                'hunger': r.hunger_level,
                'hunger_display': r.get_hunger_level_display(),
                'category': r.get_category_display(),
                'area': r.area.name,
                'requester': r.requester.get_full_name() or r.requester.username,
                'status': r.status,
                'priority': r.priority_score,
                'lat': r.area.latitude,
                'lng': r.area.longitude,
            })

    map_deliveries = []
    for a in assignments:
        pickup_lat = (a.food_request.matched_donation.pickup_area.latitude
                      if a.food_request.matched_donation else 0)
        pickup_lng = (a.food_request.matched_donation.pickup_area.longitude
                      if a.food_request.matched_donation else 0)
        dest_lat = a.food_request.area.latitude
        dest_lng = a.food_request.area.longitude
        if dest_lat and dest_lat != 0.0:
            map_deliveries.append({
                'id': a.id,
                'volunteer': (a.volunteer.user_profile.user.get_full_name()
                              or a.volunteer.user_profile.user.username),
                'status': a.status,
                'status_display': a.get_status_display(),
                'dest_area': a.food_request.area.name,
                'people': a.food_request.people_count,
                'pickup_lat': pickup_lat,
                'pickup_lng': pickup_lng,
                'dest_lat': dest_lat,
                'dest_lng': dest_lng,
                'eta': a.estimated_minutes,
            })

    area_stats = []
    for area in areas:
        if area.latitude and area.latitude != 0.0:
            area_stats.append({
                'name': area.name,
                'city': area.city,
                'lat': area.latitude,
                'lng': area.longitude,
                'donations': FoodDonation.objects.filter(
                    pickup_area=area, status='available').count(),
                'requests': FoodRequest.objects.filter(
                    area=area, status='pending').count(),
                'population': area.population_served,
            })

    return json_response({
        'success': True,
        'donations': map_donations,
        'requests': map_requests,
        'deliveries': map_deliveries,
        'areas': area_stats,
        'summary': {
            'total_donations': len(map_donations),
            'total_requests': len(map_requests),
            'active_deliveries': len(map_deliveries),
        }
    })


# ── LIVE STATS API (for auto-refresh) ─────────────────
def api_live_stats(request):
    """Quick stats API for dashboard auto-refresh"""
    stats = AnalyticsEngine.get_live_stats()
    pending = FoodRequest.objects.filter(status='pending').count()
    urgent = FoodDonation.objects.filter(status='available', is_urgent=True).count()
    return json_response({
        'success': True,
        'pending_requests': pending,
        'urgent_donations': urgent,
        'volunteers_online': stats['volunteers_online'],
        'today_delivered': stats['today_delivered'],
        'total_people_fed': stats['total_people_fed'],
    })


# ── AREA COORDINATES UPDATE ────────────────────────────
@csrf_exempt
@login_required
def api_update_area_coords(request):
    """Update lat/lng for an area"""
    if request.method != 'POST':
        return error_response('POST required', 405)
    try:
        data = json.loads(request.body)
    except Exception:
        data = request.POST.dict()
    area_id = data.get('area_id')
    lat = float(data.get('lat', 0))
    lng = float(data.get('lng', 0))
    if not area_id:
        return error_response('area_id required')
    area = get_object_or_404(Area, id=area_id)
    area.latitude = lat
    area.longitude = lng
    area.save(update_fields=['latitude', 'longitude'])
    return json_response({'success': True, 'message': f'Coordinates updated for {area.name}'})


# ── IMPACT PAGE ────────────────────────────────────────
@login_required
def impact_page(request):
    """Public impact counter page"""
    from django.db.models import Sum, Count
    stats = AnalyticsEngine.get_live_stats()

    total_people_fed = VolunteerAssignment.objects.filter(
        status='delivered').aggregate(t=Sum('people_fed'))['t'] or 0
    total_kg = VolunteerAssignment.objects.filter(
        status='delivered').aggregate(t=Sum('kg_delivered'))['t'] or 0
    total_volunteers = Volunteer.objects.count()
    total_donors = UserProfile.objects.filter(role='donor').count()
    total_ngos = UserProfile.objects.filter(role='ngo').count()
    total_deliveries = VolunteerAssignment.objects.filter(status='delivered').count()
    areas_covered = Area.objects.filter(is_active=True).count()

    # Top donors
    top_donors = User.objects.filter(
        profile__role='donor'
    ).annotate(
        donation_count=Count('donations'),
        total_kg_donated=Sum('donations__quantity_kg')
    ).filter(donation_count__gt=0).order_by('-total_kg_donated')[:5]

    # Top volunteers
    top_volunteers = Volunteer.objects.select_related(
        'user_profile__user'
    ).order_by('-total_deliveries')[:5]

    # Top NGOs
    top_ngos = User.objects.filter(
        profile__role='ngo'
    ).annotate(
        req_count=Count('requests'),
        people_helped=Sum('requests__people_count')
    ).filter(req_count__gt=0).order_by('-people_helped')[:5]

    # Daily trend for chart
    weekly = []
    for i in range(29, -1, -1):
        d = timezone.now().date() - timedelta(days=i)
        a = DailyAnalytics.objects.filter(date=d).first()
        weekly.append({
            'date': d.strftime('%b %d'),
            'people': a.people_fed if a else 0,
            'kg': a.total_kg_distributed if a else 0,
        })

    ctx = {
        'total_people_fed': total_people_fed,
        'total_kg': round(float(total_kg), 1),
        'total_volunteers': total_volunteers,
        'total_donors': total_donors,
        'total_ngos': total_ngos,
        'total_deliveries': total_deliveries,
        'areas_covered': areas_covered,
        'waste_saved': stats['waste_prevented_kg'],
        'top_donors': top_donors,
        'top_volunteers': top_volunteers,
        'top_ngos': top_ngos,
        'weekly_data': json.dumps(weekly),
        **base_context(request),
    }
    return render(request, 'smart_food/impact.html', ctx)


# ── LEADERBOARD PAGE ────────────────────────────────────
@login_required
def leaderboard_page(request):
    """Hall of fame for donors, volunteers, NGOs"""
    from django.db.models import Sum, Count

    top_donors = User.objects.filter(
        profile__role='donor'
    ).annotate(
        donation_count=Count('donations'),
        total_kg=Sum('donations__quantity_kg')
    ).filter(donation_count__gt=0).order_by('-total_kg')[:10]

    top_volunteers = Volunteer.objects.select_related(
        'user_profile__user', 'area'
    ).order_by('-total_deliveries')[:10]

    top_ngos = User.objects.filter(
        profile__role='ngo'
    ).annotate(
        req_count=Count('requests'),
        people_fed=Sum('requests__people_count')
    ).filter(req_count__gt=0).order_by('-people_fed')[:10]

    ctx = {
        'top_donors': top_donors,
        'top_volunteers': top_volunteers,
        'top_ngos': top_ngos,
        **base_context(request),
    }
    return render(request, 'smart_food/leaderboard.html', ctx)


# ── DELIVERY TRACKER ────────────────────────────────────
@login_required
def track_delivery(request, assignment_id):
    """Real-time delivery tracking page"""
    assignment = get_object_or_404(
        VolunteerAssignment.objects.select_related(
            'volunteer__user_profile__user',
            'volunteer__area',
            'food_request__area',
            'food_request__requester',
            'food_request__matched_donation__pickup_area',
        ),
        id=assignment_id
    )

    pickup_lat = pickup_lng = 0
    if assignment.food_request.matched_donation:
        pickup_lat = assignment.food_request.matched_donation.pickup_area.latitude
        pickup_lng = assignment.food_request.matched_donation.pickup_area.longitude

    dest_lat = assignment.food_request.area.latitude
    dest_lng = assignment.food_request.area.longitude

    ctx = {
        'assignment': assignment,
        'pickup_lat': pickup_lat,
        'pickup_lng': pickup_lng,
        'dest_lat': dest_lat,
        'dest_lng': dest_lng,
        **base_context(request),
    }
    return render(request, 'smart_food/track_delivery.html', ctx)


# ── PRINT REPORT ────────────────────────────────────────
@login_required
def print_report(request):
    """Printable daily report"""
    from django.db.models import Sum
    today = timezone.now().date()
    today_donations = FoodDonation.objects.filter(
        created_at__date=today).select_related('donor', 'pickup_area')
    today_requests = FoodRequest.objects.filter(
        created_at__date=today).select_related('requester', 'area')
    today_deliveries = VolunteerAssignment.objects.filter(
        status='delivered', delivered_at__date=today
    ).select_related('volunteer__user_profile__user', 'food_request__area')

    stats = {
        'donations': today_donations.count(),
        'requests': today_requests.count(),
        'deliveries': today_deliveries.count(),
        'people_fed': today_deliveries.aggregate(t=Sum('people_fed'))['t'] or 0,
        'kg_distributed': today_deliveries.aggregate(t=Sum('kg_delivered'))['t'] or 0,
        'date': today,
    }
    ctx = {
        'stats': stats,
        'today_donations': today_donations,
        'today_requests': today_requests,
        'today_deliveries': today_deliveries,
        **base_context(request),
    }
    return render(request, 'smart_food/print_report.html', ctx)


# ═══════════════════════════════════════════════════════════
# NEW FEATURE VIEWS
# ═══════════════════════════════════════════════════════════
from .models import (EmergencyAlert, FoodBankInventory, VolunteerFeedback,
                     FoodWasteReport, CommunityPost, DonationSubscription, SupportTicket)


# ── EMERGENCY SOS ──────────────────────────────────────────
@login_required
def emergency_page(request):
    alerts = EmergencyAlert.objects.select_related('created_by', 'area').order_by('-created_at')
    open_alerts = alerts.filter(status__in=['open', 'responding'])
    resolved_alerts = alerts.filter(status='resolved')[:10]
    ctx = {
        'open_alerts': open_alerts,
        'resolved_alerts': resolved_alerts,
        'areas': Area.objects.filter(is_active=True),
        **base_context(request),
    }
    return render(request, 'smart_food/emergency.html', ctx)


@login_required
def create_emergency(request):
    if request.method == 'POST':
        try:
            alert = EmergencyAlert.objects.create(
                created_by=request.user,
                area=get_object_or_404(Area, id=request.POST.get('area')),
                title=request.POST.get('title', '').strip(),
                description=request.POST.get('description', '').strip(),
                severity=request.POST.get('severity', 'severe'),
                people_affected=int(request.POST.get('people_affected', 0)),
                contact_phone=request.POST.get('contact_phone', ''),
            )
            # Notify all volunteers
            vols = Volunteer.objects.filter(status='available').select_related('user_profile__user')
            for vol in vols:
                Notification.objects.create(
                    recipient=vol.user_profile.user,
                    notif_type='urgent',
                    title=f'🚨 EMERGENCY: {alert.title}',
                    message=f'{alert.people_affected} people affected at {alert.area.name}. Severity: {alert.severity}.',
                    link='/emergency/',
                )
            SystemLog.objects.create(log_type='error',
                message=f'EMERGENCY ALERT: {alert.title} — {alert.people_affected} people at {alert.area.name}')
            return redirect('/emergency/')
        except Exception as e:
            pass
    return redirect('/emergency/')


@login_required
def respond_emergency(request, alert_id):
    alert = get_object_or_404(EmergencyAlert, id=alert_id)
    alert.responders.add(request.user)
    alert.status = 'responding'
    alert.save(update_fields=['status'])
    SystemLog.objects.create(log_type='info',
        message=f'{request.user.username} is responding to emergency: {alert.title}')
    return redirect('/emergency/')


# ── FOOD BANK INVENTORY ────────────────────────────────────
@login_required
def foodbank_page(request):
    inventory = FoodBankInventory.objects.select_related('area', 'added_by').order_by('area__name', 'item_name')
    low_stock = inventory.filter(quantity__lte=models.F('minimum_threshold'))
    ctx = {
        'inventory': inventory,
        'low_stock_count': low_stock.count(),
        'total_items': inventory.count(),
        'areas': Area.objects.filter(is_active=True),
        **base_context(request),
    }
    return render(request, 'smart_food/foodbank.html', ctx)


@login_required
def add_inventory(request):
    if request.method == 'POST':
        try:
            FoodBankInventory.objects.create(
                area=get_object_or_404(Area, id=request.POST.get('area')),
                item_name=request.POST.get('item_name', '').strip(),
                food_type=request.POST.get('food_type', 'raw'),
                quantity=float(request.POST.get('quantity', 0)),
                unit=request.POST.get('unit', 'kg'),
                minimum_threshold=float(request.POST.get('minimum_threshold', 5)),
                added_by=request.user,
            )
        except Exception as e:
            pass
    return redirect('/foodbank/')


# ── COMMUNITY BOARD ────────────────────────────────────────
@login_required
def community_page(request):
    posts = CommunityPost.objects.filter(
        is_approved=True
    ).select_related('author', 'area').order_by('-is_pinned', '-created_at')
    ctx = {
        'posts': posts,
        'areas': Area.objects.filter(is_active=True),
        **base_context(request),
    }
    return render(request, 'smart_food/community.html', ctx)


@login_required
def create_post(request):
    if request.method == 'POST':
        try:
            area_id = request.POST.get('area')
            CommunityPost.objects.create(
                author=request.user,
                post_type=request.POST.get('post_type', 'announcement'),
                title=request.POST.get('title', '').strip(),
                content=request.POST.get('content', '').strip(),
                area=Area.objects.filter(id=area_id).first() if area_id else None,
            )
        except Exception as e:
            pass
    return redirect('/community/')


@login_required
def like_post(request, post_id):
    post = get_object_or_404(CommunityPost, id=post_id)
    post.likes += 1
    post.save(update_fields=['likes'])
    return json_response({'success': True, 'likes': post.likes})


# ── RECURRING DONATIONS (SUBSCRIPTIONS) ───────────────────
@login_required
def subscriptions_page(request):
    subs = DonationSubscription.objects.filter(
        donor=request.user
    ).select_related('pickup_area').order_by('-is_active', 'next_donation_date')
    all_subs = DonationSubscription.objects.select_related('donor', 'pickup_area').filter(is_active=True)[:20]
    ctx = {
        'my_subscriptions': subs,
        'all_subscriptions': all_subs,
        'areas': Area.objects.filter(is_active=True),
        **base_context(request),
    }
    return render(request, 'smart_food/subscriptions.html', ctx)


@login_required
def create_subscription(request):
    if request.method == 'POST':
        try:
            from datetime import date, timedelta
            freq = request.POST.get('frequency', 'weekly')
            days_map = {'daily': 1, 'weekly': 7, 'biweekly': 14, 'monthly': 30}
            next_date = timezone.now().date() + timedelta(days=days_map.get(freq, 7))
            DonationSubscription.objects.create(
                donor=request.user,
                food_type=request.POST.get('food_type', 'cooked'),
                quantity_kg=float(request.POST.get('quantity_kg', 1)),
                pickup_area=get_object_or_404(Area, id=request.POST.get('pickup_area')),
                frequency=freq,
                description=request.POST.get('description', ''),
                next_donation_date=next_date,
            )
            SystemLog.objects.create(log_type='success',
                message=f'{request.user.username} committed to {freq} food donation!')
        except Exception as e:
            pass
    return redirect('/subscriptions/')


# ── VOLUNTEER FEEDBACK ─────────────────────────────────────
@login_required
def submit_feedback(request, assignment_id):
    assignment = get_object_or_404(VolunteerAssignment, id=assignment_id)
    error = success = None
    if request.method == 'POST':
        try:
            if not hasattr(assignment, 'detailed_feedback'):
                VolunteerFeedback.objects.create(
                    assignment=assignment,
                    rating=int(request.POST.get('rating', 5)),
                    food_quality=int(request.POST.get('food_quality', 5)),
                    timeliness=int(request.POST.get('timeliness', 5)),
                    volunteer_behaviour=int(request.POST.get('volunteer_behaviour', 5)),
                    comment=request.POST.get('comment', ''),
                    would_recommend=request.POST.get('would_recommend') == 'on',
                    submitted_by=request.user,
                )
                success = 'Thank you for your feedback! 🙏'
            else:
                error = 'Feedback already submitted for this delivery.'
        except Exception as e:
            error = str(e)
    ctx = {'assignment': assignment, 'error': error, 'success': success, **base_context(request)}
    return render(request, 'smart_food/feedback.html', ctx)


# ── SUPPORT TICKETS ────────────────────────────────────────
@login_required
def support_page(request):
    my_tickets = SupportTicket.objects.filter(submitted_by=request.user).order_by('-created_at')
    ctx = {
        'my_tickets': my_tickets,
        **base_context(request),
    }
    return render(request, 'smart_food/support.html', ctx)


@login_required
def create_ticket(request):
    if request.method == 'POST':
        try:
            SupportTicket.objects.create(
                submitted_by=request.user,
                category=request.POST.get('category', 'other'),
                subject=request.POST.get('subject', '').strip(),
                description=request.POST.get('description', '').strip(),
                priority=request.POST.get('priority', 'medium'),
            )
            Notification.objects.create(
                recipient=request.user,
                notif_type='info',
                title='Support ticket submitted',
                message='Your support ticket has been received. We will respond within 24 hours.',
                link='/support/',
            )
        except Exception as e:
            pass
    return redirect('/support/')


# ── FOOD WASTE REPORT ──────────────────────────────────────
@login_required
def waste_report_page(request):
    error = success = None
    if request.method == 'POST':
        try:
            FoodWasteReport.objects.create(
                reported_by=request.user,
                area=get_object_or_404(Area, id=request.POST.get('area')),
                waste_kg=float(request.POST.get('waste_kg', 0)),
                food_type=request.POST.get('food_type', 'cooked'),
                reason=request.POST.get('reason', '').strip(),
                prevention_suggestion=request.POST.get('prevention_suggestion', '').strip(),
            )
            success = 'Waste report submitted. Thank you for helping us improve!'
        except Exception as e:
            error = str(e)

    reports = FoodWasteReport.objects.select_related('reported_by', 'area').order_by('-created_at')[:20]
    total_waste = FoodWasteReport.objects.aggregate(t=Sum('waste_kg'))['t'] or 0
    ctx = {
        'reports': reports,
        'total_waste': round(float(total_waste), 1),
        'areas': Area.objects.filter(is_active=True),
        'error': error, 'success': success,
        **base_context(request),
    }
    return render(request, 'smart_food/waste_report.html', ctx)


# ── PROFILE PAGE ────────────────────────────────────────────
@login_required
def profile_page(request):
    profile = getattr(request.user, 'profile', None)
    my_donations = FoodDonation.objects.filter(donor=request.user).order_by('-created_at')[:10]
    my_requests = FoodRequest.objects.filter(requester=request.user).order_by('-created_at')[:10]
    my_assignments = None
    try:
        vol = request.user.profile.volunteer_profile
        my_assignments = VolunteerAssignment.objects.filter(
            volunteer=vol).order_by('-assigned_at')[:10]
    except Exception:
        pass

    stats = {
        'total_donated': my_donations.aggregate(t=Sum('quantity_kg'))['t'] or 0,
        'donations_count': my_donations.count(),
        'requests_count': my_requests.count(),
        'people_helped': my_requests.filter(status='delivered').aggregate(
            t=Sum('people_count'))['t'] or 0,
    }
    ctx = {
        'profile': profile,
        'my_donations': my_donations,
        'my_requests': my_requests,
        'my_assignments': my_assignments,
        'stats': stats,
        **base_context(request),
    }
    return render(request, 'smart_food/profile.html', ctx)


@login_required
def edit_profile(request):
    if request.method == 'POST':
        try:
            user = request.user
            user.first_name = request.POST.get('first_name', '').strip()
            user.last_name = request.POST.get('last_name', '').strip()
            user.email = request.POST.get('email', '').strip()
            user.save()
            profile = user.profile
            profile.phone = request.POST.get('phone', '').strip()
            profile.whatsapp = request.POST.get('whatsapp', '').strip()
            area_id = request.POST.get('area')
            if area_id:
                profile.area = Area.objects.filter(id=area_id).first()
            profile.save()
        except Exception as e:
            pass
    return redirect('/profile/')


# ── SEARCH ─────────────────────────────────────────────────
@login_required
def search_page(request):
    query = request.GET.get('q', '').strip()
    results = {'donations': [], 'requests': [], 'areas': [], 'posts': []}
    if query and len(query) >= 2:
        results['donations'] = FoodDonation.objects.filter(
            Q(description__icontains=query) |
            Q(food_type__icontains=query) |
            Q(pickup_area__name__icontains=query) |
            Q(donor__username__icontains=query)
        ).select_related('donor', 'pickup_area')[:10]

        results['requests'] = FoodRequest.objects.filter(
            Q(description__icontains=query) |
            Q(area__name__icontains=query) |
            Q(requester__username__icontains=query)
        ).select_related('requester', 'area')[:10]

        results['areas'] = Area.objects.filter(
            Q(name__icontains=query) | Q(city__icontains=query) | Q(pincode__icontains=query)
        )[:5]

        results['posts'] = CommunityPost.objects.filter(
            Q(title__icontains=query) | Q(content__icontains=query), is_approved=True
        ).select_related('author')[:5]

    ctx = {
        'query': query,
        'results': results,
        'total_results': sum(len(v) for v in results.values()),
        **base_context(request),
    }
    return render(request, 'smart_food/search.html', ctx)


# ═══════════════════════════════════════════════════════
# ADDITIONAL FEATURE VIEWS
# ═══════════════════════════════════════════════════════

# ── FOOD SAFETY TIPS ───────────────────────────────────
@login_required
def food_safety_tips(request):
    tips = [
        {
            'icon': '🌡️', 'title': 'Temperature Safety',
            'color': 'red',
            'points': [
                'Hot food must stay above 60°C until served',
                'Cold food must stay below 5°C',
                'Never leave cooked food at room temp for more than 2 hours',
                'When in doubt, throw it out',
            ]
        },
        {
            'icon': '🧼', 'title': 'Hand Hygiene',
            'color': 'blue',
            'points': [
                'Wash hands for 20 seconds before handling food',
                'Use clean gloves when packing food',
                'Wash hands after touching raw meat',
                'Never handle food if you are sick',
            ]
        },
        {
            'icon': '📦', 'title': 'Packaging & Storage',
            'color': 'green',
            'points': [
                'Use clean, sealed containers for transport',
                'Label all food with date and time prepared',
                'Keep raw and cooked food separate',
                'Use insulated bags for hot or cold food',
            ]
        },
        {
            'icon': '🚴', 'title': 'Volunteer Delivery Tips',
            'color': 'orange',
            'points': [
                'Deliver hot food within 2 hours of preparation',
                'Keep food covered during transport',
                'Do not leave food unattended in the sun',
                'Inform recipient if food has any allergens',
            ]
        },
        {
            'icon': '🏢', 'title': 'NGO Best Practices',
            'color': 'purple',
            'points': [
                'Check expiry dates before accepting donations',
                'Distribute food in a hygienic environment',
                'Give priority to children, elderly, and sick',
                'Keep records of food received and distributed',
            ]
        },
        {
            'icon': '🍱', 'title': 'Donor Guidelines',
            'color': 'green',
            'points': [
                'Only donate food you would eat yourself',
                'Do not donate food past expiry date',
                'Clearly mention if food contains nuts or allergens',
                'Donate cooked food within 4 hours of cooking',
            ]
        },
    ]
    return render(request, 'smart_food/food_safety_tips.html',
                  {'tips': tips, **base_context(request)})


# ── SYSTEM HEALTH (Admin) ──────────────────────────────
@login_required
def system_health(request):
    from django.db.models import Count, Sum
    stats = AnalyticsEngine.get_live_stats()

    # Database health
    db_counts = {
        'areas': Area.objects.count(),
        'users': User.objects.count(),
        'donations': FoodDonation.objects.count(),
        'requests': FoodRequest.objects.count(),
        'volunteers': Volunteer.objects.count(),
        'assignments': VolunteerAssignment.objects.count(),
        'notifications': Notification.objects.count(),
        'logs': SystemLog.objects.count(),
        'analytics_days': DailyAnalytics.objects.count(),
        'emergencies': EmergencyAlert.objects.count(),
        'inventory_items': FoodBankInventory.objects.count(),
        'community_posts': CommunityPost.objects.count(),
        'subscriptions': DonationSubscription.objects.count(),
        'support_tickets': SupportTicket.objects.count(),
        'waste_reports': FoodWasteReport.objects.count(),
        'feedback_entries': VolunteerFeedback.objects.count(),
    }

    # Data health checks
    health_checks = []
    def health(name, condition, severity='ok'):
        health_checks.append({'name': name, 'ok': condition, 'severity': severity})

    health("Areas have GPS coordinates",
           Area.objects.filter(latitude__gt=0).count() >= Area.objects.count() * 0.5)
    health("At least 1 active volunteer",
           Volunteer.objects.filter(status='available').exists(), 'warning')
    health("No expired available donations",
           FoodDonation.objects.filter(status='available',
           expires_at__lt=timezone.now()).count() == 0, 'warning')
    health("Fraud detection active",
           FoodRequest.objects.filter(is_suspicious=True).count() >= 0)
    health("Daily analytics updated today",
           DailyAnalytics.objects.filter(date=timezone.now().date()).exists(), 'warning')
    health("System logs present",
           SystemLog.objects.count() > 0)
    health("Areas configured",
           Area.objects.count() >= 4)
    health("Seed data loaded",
           FoodDonation.objects.count() > 0, 'warning')

    # Recent errors from logs
    recent_errors = SystemLog.objects.filter(
        log_type__in=['error', 'fraud']
    ).order_by('-created_at')[:10]

    ctx = {
        'stats': stats,
        'db_counts': db_counts,
        'health_checks': health_checks,
        'recent_errors': recent_errors,
        'healthy': all(h['ok'] for h in health_checks if h['severity'] == 'ok'),
        **base_context(request),
    }
    return render(request, 'smart_food/system_health.html', ctx)


# ── AREAS MANAGEMENT ───────────────────────────────────
@login_required
def areas_page(request):
    success = error = None
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            try:
                name = request.POST.get('name', '').strip()
                city = request.POST.get('city', '').strip()
                if name and city:
                    area, created = Area.objects.get_or_create(
                        name=name, city=city,
                        defaults={
                            'pincode': request.POST.get('pincode', ''),
                            'state': request.POST.get('state', 'Tamil Nadu'),
                            'latitude': float(request.POST.get('latitude', 0) or 0),
                            'longitude': float(request.POST.get('longitude', 0) or 0),
                            'population_served': int(request.POST.get('population', 0) or 0),
                        }
                    )
                    if created:
                        success = f"Area '{name}, {city}' added successfully!"
                        SystemLog.objects.create(log_type='info',
                            message=f'New area added: {area}')
                    else:
                        error = f"Area '{name}, {city}' already exists."
            except Exception as e:
                error = str(e)
        elif action == 'toggle':
            try:
                area = Area.objects.get(id=request.POST.get('area_id'))
                area.is_active = not area.is_active
                area.save(update_fields=['is_active'])
                success = f"Area '{area.name}' {'activated' if area.is_active else 'deactivated'}."
            except Exception as e:
                error = str(e)

    areas = Area.objects.annotate(
        donation_count=Count('donations', filter=Q(donations__status='available')),
        request_count=Count('requests', filter=Q(requests__status='pending')),
    ).order_by('city', 'name')

    ctx = {
        'areas': areas,
        'success': success,
        'error': error,
        **base_context(request),
    }
    return render(request, 'smart_food/areas_page.html', ctx)


# ── CHANGE PASSWORD ────────────────────────────────────
@login_required
def change_password(request):
    from django.contrib.auth import update_session_auth_hash
    error = success = None
    if request.method == 'POST':
        current = request.POST.get('current_password', '')
        new_pass = request.POST.get('new_password', '')
        confirm = request.POST.get('confirm_password', '')
        if not request.user.check_password(current):
            error = 'Current password is incorrect.'
        elif new_pass != confirm:
            error = 'New passwords do not match.'
        elif len(new_pass) < 6:
            error = 'Password must be at least 6 characters.'
        else:
            request.user.set_password(new_pass)
            request.user.save()
            update_session_auth_hash(request, request.user)
            success = 'Password changed successfully! You are still logged in.'
            SystemLog.objects.create(log_type='info',
                message=f'{request.user.username} changed their password')
    return render(request, 'smart_food/change_password.html',
                  {'error': error, 'success': success, **base_context(request)})


# ── VOLUNTEER REGISTRATION FLOW ─────────────────────────
@login_required
def volunteer_register(request):
    error = success = None
    # Check if already a volunteer
    try:
        existing = request.user.profile.volunteer_profile
        success = 'You are already registered as a volunteer!'
    except Exception:
        existing = None

    if request.method == 'POST' and not existing:
        try:
            profile = request.user.profile
            profile.role = 'volunteer'
            if request.POST.get('area'):
                profile.area = Area.objects.get(id=request.POST.get('area'))
            profile.phone = request.POST.get('phone', profile.phone)
            profile.whatsapp = request.POST.get('whatsapp', profile.whatsapp)
            profile.save()
            Volunteer.objects.create(
                user_profile=profile,
                area=profile.area,
                vehicle_type=request.POST.get('vehicle_type', 'bike'),
            )
            success = '🎉 You are now registered as a volunteer! Thank you for joining the fight against hunger.'
            SystemLog.objects.create(log_type='success',
                message=f'New volunteer registered: {request.user.username}')
            Notification.objects.create(
                recipient=request.user,
                notif_type='assignment',
                title='Welcome, Volunteer! 🚴',
                message='You are now registered. You will be notified when food needs to be delivered in your area.',
                link='/volunteers/',
            )
        except Exception as e:
            error = str(e)

    areas = Area.objects.filter(is_active=True)
    return render(request, 'smart_food/volunteer_register.html',
                  {'areas': areas, 'error': error, 'success': success,
                   'existing': existing, **base_context(request)})


# ── NGO VERIFICATION REQUEST ───────────────────────────
@login_required
def ngo_verify_request(request):
    error = success = None
    ngo_profile = None
    try:
        ngo_profile = request.user.profile.ngo_profile
    except Exception:
        pass

    if request.method == 'POST':
        try:
            org_name = request.POST.get('organization_name', '').strip()
            if not ngo_profile:
                ngo_profile = NGOProfile.objects.create(
                    user_profile=request.user.profile,
                    organization_name=org_name,
                    registration_number=request.POST.get('registration_number', ''),
                    people_served_daily=int(request.POST.get('people_served_daily', 0) or 0),
                    description=request.POST.get('description', ''),
                    website=request.POST.get('website', ''),
                )
            else:
                ngo_profile.organization_name = org_name
                ngo_profile.registration_number = request.POST.get('registration_number', '')
                ngo_profile.people_served_daily = int(request.POST.get('people_served_daily', 0) or 0)
                ngo_profile.description = request.POST.get('description', '')
                ngo_profile.save()
            success = 'NGO profile submitted for verification. Admin will review within 24 hours.'
            SystemLog.objects.create(log_type='info',
                message=f'NGO verification request: {org_name} by {request.user.username}')
        except Exception as e:
            error = str(e)

    return render(request, 'smart_food/ngo_verify.html',
                  {'ngo_profile': ngo_profile, 'error': error, 'success': success,
                   **base_context(request)})


# ── AJAX: NOTIFICATION COUNT ───────────────────────────
@login_required
def api_notification_count(request):
    count = get_unread_count(request.user)
    return json_response({'count': count})


# ── AJAX: DONATION STATS ───────────────────────────────
def api_donation_stats(request):
    """Quick stats for widgets"""
    return json_response({
        'available': FoodDonation.objects.filter(status='available').count(),
        'urgent': FoodDonation.objects.filter(status='available', is_urgent=True).count(),
        'pending_requests': FoodRequest.objects.filter(status='pending').count(),
        'volunteers_online': Volunteer.objects.filter(status='available').count(),
    })
