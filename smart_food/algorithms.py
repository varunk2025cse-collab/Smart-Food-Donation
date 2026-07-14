"""
Smart Food Donation & Wastage Reduction System
Intelligent Algorithms:
  1. PriorityQueueEngine   - Max-priority queue using heapq
  2. VolunteerAssigner     - Smart volunteer matching
  3. FoodMatcher           - Best donation-request matching
  4. FraudDetector         - 4-rule fraud detection
  5. UrgencyChecker        - Auto-flag expiring donations
  6. AnalyticsEngine       - Daily stats computation
"""
import heapq
from datetime import timedelta
from django.utils import timezone
from django.db.models import Count, Avg, Sum


# ─────────────────────────────────────────────
# 1. Priority Queue Engine
# ─────────────────────────────────────────────
class PriorityQueueEngine:
    """
    Max-priority queue backed by heapq (min-heap with negated scores).
    Entry format: (-priority_score, created_at_timestamp, request_id)

    Priority Formula:
        score = (hunger_level × 5) + (people_count × 2) + waiting_hours
    """

    HUNGER_WEIGHT = {'critical': 4, 'high': 3, 'medium': 2, 'low': 1}

    def __init__(self):
        self._heap = []
        self._entry_finder = {}

    @classmethod
    def calculate_score(cls, request):
        hunger = cls.HUNGER_WEIGHT.get(request.hunger_level, 1)
        waiting = (timezone.now() - request.created_at).total_seconds() / 3600
        score = (hunger * 5) + (request.people_count * 2) + waiting
        return round(score, 2)

    def push(self, request):
        score = self.calculate_score(request)
        entry = (-score, request.created_at.timestamp(), request.id)
        heapq.heappush(self._heap, entry)
        self._entry_finder[request.id] = entry

    def pop(self):
        while self._heap:
            neg_score, ts, req_id = heapq.heappop(self._heap)
            if req_id in self._entry_finder:
                del self._entry_finder[req_id]
                return req_id, -neg_score
        return None, None

    def build_from_pending(self):
        from smart_food.models import FoodRequest
        pending = FoodRequest.objects.filter(status='pending')
        for req in pending:
            self.push(req)

    @classmethod
    def get_prioritized_requests(cls):
        from smart_food.models import FoodRequest
        requests = list(FoodRequest.objects.filter(status='pending').select_related('area', 'requester'))
        for req in requests:
            req.priority_score = cls.calculate_score(req)
            req.save(update_fields=['priority_score'])
        return sorted(requests, key=lambda r: r.priority_score, reverse=True)


# ─────────────────────────────────────────────
# 2. Volunteer Assigner
# ─────────────────────────────────────────────
class VolunteerAssigner:
    """
    Scores each available volunteer:
        score = (1 / (active_deliveries + 1)) × 40   ← Least busy
              + (1 / (distance_km + 1))       × 40   ← Nearest
              + (rating / 5)                  × 20   ← Best rated
    """

    @classmethod
    def get_distance(cls, area1, area2):
        if area1 == area2:
            return 0.0
        try:
            from smart_food.models import AreaDistance
            dist = AreaDistance.objects.get(from_area=area1, to_area=area2)
            return dist.distance_km
        except Exception:
            try:
                from smart_food.models import AreaDistance
                dist = AreaDistance.objects.get(from_area=area2, to_area=area1)
                return dist.distance_km
            except Exception:
                return 10.0  # default fallback

    @classmethod
    def score_volunteer(cls, volunteer, request_area):
        distance = cls.get_distance(volunteer.area, request_area) if volunteer.area else 15.0
        busy_score = (1 / (volunteer.active_deliveries + 1)) * 40
        distance_score = (1 / (distance + 1)) * 40
        rating_score = (volunteer.rating / 5) * 20
        return round(busy_score + distance_score + rating_score, 2)

    @classmethod
    def assign_best_volunteer(cls, food_request):
        from smart_food.models import Volunteer, VolunteerAssignment
        available = Volunteer.objects.filter(status='available').select_related('area', 'user_profile__user')
        if not available.exists():
            return None, "No available volunteers"

        best_volunteer = None
        best_score = -1
        for vol in available:
            score = cls.score_volunteer(vol, food_request.area)
            if score > best_score:
                best_score = score
                best_volunteer = vol

        if best_volunteer:
            # Estimate delivery time
            distance = cls.get_distance(best_volunteer.area, food_request.area) if best_volunteer.area else 10.0
            est_minutes = max(15, int(distance * 4) + 10)

            assignment = VolunteerAssignment.objects.create(
                volunteer=best_volunteer,
                food_request=food_request,
                status='assigned',
                estimated_minutes=est_minutes,
            )
            best_volunteer.active_deliveries += 1
            best_volunteer.status = 'busy' if best_volunteer.active_deliveries >= 2 else 'available'
            best_volunteer.save(update_fields=['active_deliveries', 'status'])

            food_request.status = 'assigned'
            food_request.save(update_fields=['status'])

            return assignment, f"Assigned {best_volunteer.user_profile} (score: {best_score})"
        return None, "Could not assign volunteer"


# ─────────────────────────────────────────────
# 3. Food Matcher
# ─────────────────────────────────────────────
class FoodMatcher:
    """
    Matches pending food requests to available donations.
    Preference: same area > nearest area > any available
    """

    @classmethod
    def find_best_donation(cls, food_request):
        from smart_food.models import FoodDonation
        now = timezone.now()

        # Same area first
        same_area = FoodDonation.objects.filter(
            status='available',
            pickup_area=food_request.area,
            expires_at__gt=now
        ).order_by('-created_at').first()

        if same_area:
            return same_area

        # Any area
        any_area = FoodDonation.objects.filter(
            status='available',
            expires_at__gt=now
        ).order_by('-created_at').first()

        return any_area

    @classmethod
    def match_all_pending(cls):
        from smart_food.models import FoodRequest
        matched = 0
        pending = FoodRequest.objects.filter(status='pending', matched_donation__isnull=True, is_suspicious=False)
        for req in pending:
            donation = cls.find_best_donation(req)
            if donation:
                req.matched_donation = donation
                req.save(update_fields=['matched_donation'])
                donation.status = 'reserved'
                donation.save(update_fields=['status'])
                matched += 1
        return matched


# ─────────────────────────────────────────────
# 4. Fraud Detector
# ─────────────────────────────────────────────
class FraudDetector:
    """
    4-rule fraud detection system:
      Rule 1: Suspiciously high priority score (>80)
      Rule 2: Multiple requests from same area in short time
      Rule 3: Same person requesting too frequently (>3 in 24h)
      Rule 4: Unusual people count (>100 people)
    """

    @classmethod
    def check(cls, food_request):
        reasons = []

        # Rule 1: Priority score abuse
        score = PriorityQueueEngine.calculate_score(food_request)
        if score > 80:
            reasons.append(f"Rule 1: Unusually high priority score ({score})")

        # Rule 2: Area flooding
        recent_window = timezone.now() - timedelta(hours=1)
        area_count = food_request.__class__.objects.filter(
            area=food_request.area,
            created_at__gte=recent_window
        ).exclude(id=food_request.id).count()
        if area_count >= 5:
            reasons.append(f"Rule 2: {area_count} requests from same area in last hour")

        # Rule 3: Requester frequency
        day_ago = timezone.now() - timedelta(hours=24)
        user_count = food_request.__class__.objects.filter(
            requester=food_request.requester,
            created_at__gte=day_ago
        ).exclude(id=food_request.id).count()
        if user_count >= 3:
            reasons.append(f"Rule 3: Requester made {user_count} requests in 24 hours")

        # Rule 4: Unusual count
        if food_request.people_count > 100:
            reasons.append(f"Rule 4: Unusual people count ({food_request.people_count})")

        if reasons:
            food_request.is_suspicious = True
            food_request.fraud_reason = ' | '.join(reasons)
            food_request.save(update_fields=['is_suspicious', 'fraud_reason'])

            # Flag user
            try:
                profile = food_request.requester.profile
                profile.is_flagged = True
                profile.flag_reason = food_request.fraud_reason
                profile.save(update_fields=['is_flagged', 'flag_reason'])
            except Exception:
                pass

            from smart_food.models import SystemLog
            SystemLog.objects.create(
                log_type='fraud',
                message=f"Fraud detected for request #{food_request.id}: {food_request.fraud_reason}",
                related_request=food_request,
            )
            return True, reasons

        return False, []


# ─────────────────────────────────────────────
# 5. Urgency Checker
# ─────────────────────────────────────────────
class UrgencyChecker:
    """Auto-flag donations expiring within 2 hours."""

    @classmethod
    def check_and_flag(cls):
        from smart_food.models import FoodDonation, SystemLog
        now = timezone.now()
        threshold = now + timedelta(hours=2)

        urgent = FoodDonation.objects.filter(
            status='available',
            is_urgent=False,
            expires_at__lte=threshold,
            expires_at__gt=now
        )
        flagged = 0
        for donation in urgent:
            donation.is_urgent = True
            donation.save(update_fields=['is_urgent'])
            SystemLog.objects.create(
                log_type='urgent',
                message=f"Donation #{donation.id} ({donation.food_type}, {donation.quantity_kg}kg) expiring soon!",
                related_donation=donation,
            )
            flagged += 1

        # Auto-expire past-expiry donations
        expired = FoodDonation.objects.filter(status='available', expires_at__lte=now)
        for donation in expired:
            donation.status = 'expired'
            donation.save(update_fields=['status'])

        return flagged


# ─────────────────────────────────────────────
# 6. Analytics Engine
# ─────────────────────────────────────────────
class AnalyticsEngine:
    """Compute and store daily analytics."""

    @classmethod
    def get_live_stats(cls):
        from smart_food.models import FoodDonation, FoodRequest, Volunteer, VolunteerAssignment, DailyAnalytics
        today = timezone.now().date()

        total_donations = FoodDonation.objects.count()
        total_requests = FoodRequest.objects.count()
        completed = FoodRequest.objects.filter(status='delivered').count()
        pending = FoodRequest.objects.filter(status='pending').count()
        active_donations = FoodDonation.objects.filter(status='available').count()
        urgent_donations = FoodDonation.objects.filter(status='available', is_urgent=True).count()
        volunteers_online = Volunteer.objects.filter(status__in=['available', 'busy']).count()
        fraud_count = FoodRequest.objects.filter(is_suspicious=True).count()

        waste_kg = FoodDonation.objects.filter(status='delivered').aggregate(
            total=Sum('quantity_kg'))['total'] or 0.0

        today_donations = FoodDonation.objects.filter(created_at__date=today).count()
        today_requests = FoodRequest.objects.filter(created_at__date=today).count()
        today_delivered = VolunteerAssignment.objects.filter(
            status='delivered', delivered_at__date=today).count()

        success_rate = round((completed / total_requests * 100), 1) if total_requests > 0 else 0.0
        avg_delivery = VolunteerAssignment.objects.filter(
            status='delivered').aggregate(avg=Avg('estimated_minutes'))['avg'] or 0.0

        people_fed = VolunteerAssignment.objects.filter(
            status='delivered').aggregate(total=Sum('people_fed'))['total'] or 0
        total_kg_dist = VolunteerAssignment.objects.filter(
            status='delivered').aggregate(total=Sum('kg_delivered'))['total'] or 0.0

        return {
            'total_donations': total_donations,
            'total_requests': total_requests,
            'completed_deliveries': completed,
            'pending_requests': pending,
            'active_donations': active_donations,
            'urgent_donations': urgent_donations,
            'volunteers_online': volunteers_online,
            'fraud_detected': fraud_count,
            'waste_prevented_kg': round(waste_kg, 1),
            'today_donations': today_donations,
            'today_requests': today_requests,
            'today_delivered': today_delivered,
            'success_rate': success_rate,
            'avg_delivery_minutes': round(avg_delivery, 1),
            'total_people_fed': int(people_fed),
            'total_kg_distributed': round(float(total_kg_dist), 1),
        }

    @classmethod
    def update_daily_analytics(cls):
        from smart_food.models import FoodDonation, FoodRequest, Volunteer, VolunteerAssignment, DailyAnalytics
        today = timezone.now().date()
        stats = cls.get_live_stats()

        analytics, created = DailyAnalytics.objects.update_or_create(
            date=today,
            defaults={
                'total_donations': stats['today_donations'],
                'total_requests': stats['today_requests'],
                'completed_requests': stats['today_delivered'],
                'waste_reduction_kg': stats['waste_prevented_kg'],
                'active_volunteers': stats['volunteers_online'],
                'fraud_detected': stats['fraud_detected'],
                'avg_delivery_minutes': stats['avg_delivery_minutes'],
                'people_fed': stats['total_people_fed'],
                'total_kg_distributed': stats['total_kg_distributed'],
            }
        )
        return analytics
