"""
Smart Food System - Complete Admin Panel (All Fixed)
"""
from django.contrib import admin
from django.utils.html import mark_safe
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin
from .models import (
    Area, AreaDistance, UserProfile, Volunteer, FoodDonation,
    FoodRequest, VolunteerAssignment, SystemLog, DailyAnalytics,
    Notification, NGOProfile
)

# ── Admin Site Branding ──────────────────────────────
admin.site.site_header = mark_safe('<span style="color:#10b981;">🌾 Smart Food System</span> Admin')
admin.site.site_title = "Smart Food Admin"
admin.site.index_title = "🌾 System Management — Feeding India, One Meal at a Time"


# ── Area ────────────────────────────────────────────
@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ['name', 'city', 'state', 'pincode', 'population_served', 'is_active']
    list_filter = ['is_active', 'city', 'state']
    search_fields = ['name', 'city', 'pincode']
    list_editable = ['is_active', 'population_served']
    ordering = ['city', 'name']


# ── AreaDistance ─────────────────────────────────────
@admin.register(AreaDistance)
class AreaDistanceAdmin(admin.ModelAdmin):
    list_display = ['from_area', 'to_area', 'distance_km', 'estimated_minutes', 'get_time_badge']
    search_fields = ['from_area__name', 'to_area__name']

    def get_time_badge(self, obj):
        mins = obj.estimated_minutes
        if mins < 30:
            return mark_safe('<span style="color:#10b981;font-weight:bold;">🟢 Fast</span>')
        elif mins < 60:
            return mark_safe('<span style="color:#f59e0b;font-weight:bold;">🟠 Medium</span>')
        return mark_safe('<span style="color:#ef4444;font-weight:bold;">🔴 Far</span>')
    get_time_badge.short_description = 'Speed'


# ── UserProfile ──────────────────────────────────────
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['get_name', 'get_role_badge', 'phone', 'whatsapp', 'area',
                    'get_flag_status', 'is_active', 'total_donations', 'total_requests', 'created_at']
    list_filter = ['role', 'is_active', 'is_flagged', 'area', 'preferred_language']
    search_fields = ['user__username', 'user__email', 'user__first_name', 'phone']
    readonly_fields = ['created_at', 'last_active']
    list_editable = ['is_active']
    list_per_page = 25

    def get_name(self, obj):
        return obj.user.get_full_name() or obj.user.username
    get_name.short_description = 'Name'

    def get_role_badge(self, obj):
        colors = {
            'donor': ('#3b82f6', '🍱 Donor'),
            'ngo': ('#10b981', '🏢 NGO'),
            'volunteer': ('#f59e0b', '🚴 Volunteer'),
            'admin': ('#ef4444', '⚙️ Admin'),
        }
        color, label = colors.get(obj.role, ('#6b7280', obj.role))
        return mark_safe(
            f'<span style="background:{color};color:white;padding:3px 10px;'
            f'border-radius:12px;font-size:11px;font-weight:700;">{label}</span>'
        )
    get_role_badge.short_description = 'Role'

    def get_flag_status(self, obj):
        # FIXED: mark_safe() — no format_html() error
        if obj.is_flagged:
            return mark_safe('<span style="color:#ef4444;font-weight:bold;">⚠️ FLAGGED</span>')
        return mark_safe('<span style="color:#10b981;font-weight:bold;">✓ OK</span>')
    get_flag_status.short_description = 'Fraud Status'


# ── Volunteer ────────────────────────────────────────
@admin.register(Volunteer)
class VolunteerAdmin(admin.ModelAdmin):
    list_display = ['get_name', 'get_status_badge', 'get_stars', 'area',
                    'active_deliveries', 'total_deliveries', 'vehicle_type', 'is_verified']
    list_filter = ['status', 'area', 'is_verified', 'vehicle_type']
    search_fields = ['user_profile__user__username', 'user_profile__user__first_name']
    list_editable = ['is_verified']

    def get_name(self, obj):
        return obj.user_profile.user.get_full_name() or obj.user_profile.user.username
    get_name.short_description = 'Volunteer'

    def get_status_badge(self, obj):
        colors = {'available': '#10b981', 'busy': '#f59e0b', 'offline': '#6b7280'}
        icons = {'available': '🟢', 'busy': '🟠', 'offline': '⚫'}
        c = colors.get(obj.status, '#6b7280')
        i = icons.get(obj.status, '⚫')
        return mark_safe(f'<span style="color:{c};font-weight:bold;">{i} {obj.get_status_display()}</span>')
    get_status_badge.short_description = 'Status'

    def get_stars(self, obj):
        full = int(obj.rating)
        return mark_safe(f'{"⭐" * full} <small>({obj.rating})</small>')
    get_stars.short_description = 'Rating'


# ── FoodDonation ─────────────────────────────────────
@admin.register(FoodDonation)
class FoodDonationAdmin(admin.ModelAdmin):
    list_display = ['get_donor', 'get_food_icon', 'quantity_kg', 'serves_people',
                    'pickup_area', 'get_status_badge', 'get_urgency_badge',
                    'is_vegetarian', 'expires_at', 'created_at']
    list_filter = ['status', 'food_type', 'is_urgent', 'is_vegetarian', 'pickup_area']
    search_fields = ['donor__username', 'donor__first_name', 'description']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
    list_per_page = 20
    actions = ['mark_urgent', 'mark_expired']

    def get_donor(self, obj):
        return obj.donor.get_full_name() or obj.donor.username
    get_donor.short_description = 'Donor'

    def get_food_icon(self, obj):
        icons = {'cooked':'🍛','raw':'🌾','packaged':'📦','fruits':'🍎',
                 'dairy':'🥛','bakery':'🍞','beverages':'🥤','grains':'🌾'}
        icon = icons.get(obj.food_type, '🍽️')
        return mark_safe(f'{icon} {obj.get_food_type_display()}')
    get_food_icon.short_description = 'Food Type'

    def get_status_badge(self, obj):
        colors = {'available':'#10b981','reserved':'#3b82f6','delivered':'#6b7280',
                  'expired':'#ef4444','cancelled':'#9ca3af'}
        c = colors.get(obj.status, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:2px 10px;'
            f'border-radius:10px;font-size:11px;font-weight:700;">{obj.get_status_display()}</span>'
        )
    get_status_badge.short_description = 'Status'

    def get_urgency_badge(self, obj):
        # FIXED: mark_safe() — no format_html() error
        if obj.is_urgent:
            return mark_safe(
                '<span style="background:#ef4444;color:white;padding:3px 8px;'
                'border-radius:4px;font-size:11px;font-weight:700;">🔴 URGENT</span>'
            )
        return mark_safe('<span style="color:#6b7280;font-size:11px;">Normal</span>')
    get_urgency_badge.short_description = 'Urgency'

    def mark_urgent(self, request, queryset):
        queryset.update(is_urgent=True)
        self.message_user(request, f'{queryset.count()} donations marked urgent.')
    mark_urgent.short_description = '🔴 Mark as Urgent'

    def mark_expired(self, request, queryset):
        queryset.update(status='expired')
        self.message_user(request, f'{queryset.count()} donations marked expired.')
    mark_expired.short_description = '❌ Mark as Expired'


# ── FoodRequest ──────────────────────────────────────
@admin.register(FoodRequest)
class FoodRequestAdmin(admin.ModelAdmin):
    list_display = ['get_id', 'get_requester', 'category', 'area', 'people_count',
                    'get_hunger_badge', 'get_status_badge', 'priority_score',
                    'get_suspicious_badge', 'created_at']
    list_filter = ['status', 'hunger_level', 'category', 'is_suspicious', 'area']
    search_fields = ['requester__username', 'requester__first_name', 'description']
    readonly_fields = ['created_at', 'updated_at', 'priority_score']
    date_hierarchy = 'created_at'
    list_per_page = 20
    actions = ['approve_requests', 'reject_requests']

    def get_id(self, obj):
        return mark_safe(f'<strong>#{obj.id}</strong>')
    get_id.short_description = 'ID'

    def get_requester(self, obj):
        return obj.requester.get_full_name() or obj.requester.username
    get_requester.short_description = 'Requester'

    def get_hunger_badge(self, obj):
        colors = {'low':'#10b981','medium':'#f59e0b','high':'#ef4444','critical':'#7c3aed'}
        c = colors.get(obj.hunger_level, '#6b7280')
        return mark_safe(f'<span style="color:{c};font-weight:bold;">{obj.get_hunger_level_display()}</span>')
    get_hunger_badge.short_description = 'Hunger'

    def get_status_badge(self, obj):
        colors = {'pending':'#f59e0b','processing':'#06b6d4','assigned':'#3b82f6',
                  'picked_up':'#8b5cf6','delivered':'#10b981','cancelled':'#6b7280'}
        c = colors.get(obj.status, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:2px 10px;'
            f'border-radius:10px;font-size:11px;font-weight:700;">{obj.get_status_display()}</span>'
        )
    get_status_badge.short_description = 'Status'

    def get_suspicious_badge(self, obj):
        # FIXED: mark_safe() — no format_html() error
        if obj.is_suspicious:
            return mark_safe(
                '<span style="background:#ef4444;color:white;padding:3px 8px;'
                'border-radius:4px;font-size:11px;font-weight:700;">⚠️ SUSPICIOUS</span>'
            )
        return mark_safe('<span style="color:#10b981;font-size:11px;">✓ OK</span>')
    get_suspicious_badge.short_description = 'Fraud'

    def approve_requests(self, request, queryset):
        queryset.filter(is_suspicious=True).update(is_suspicious=False, fraud_reason='')
        self.message_user(request, f'Requests approved and cleared of fraud flags.')
    approve_requests.short_description = '✅ Approve (Clear Fraud Flag)'

    def reject_requests(self, request, queryset):
        queryset.update(status='cancelled')
        self.message_user(request, f'{queryset.count()} requests cancelled.')
    reject_requests.short_description = '❌ Cancel Requests'


# ── VolunteerAssignment ──────────────────────────────
@admin.register(VolunteerAssignment)
class VolunteerAssignmentAdmin(admin.ModelAdmin):
    list_display = ['get_volunteer', 'get_request', 'get_status_badge',
                    'estimated_minutes', 'kg_delivered', 'people_fed',
                    'assigned_at', 'delivered_at']
    list_filter = ['status']
    search_fields = ['volunteer__user_profile__user__username']
    readonly_fields = ['assigned_at']

    def get_volunteer(self, obj):
        return obj.volunteer.user_profile.user.get_full_name() or obj.volunteer.user_profile.user.username
    get_volunteer.short_description = 'Volunteer'

    def get_request(self, obj):
        return mark_safe(f'Request #{obj.food_request.id} — {obj.food_request.area.name}')
    get_request.short_description = 'Request'

    def get_status_badge(self, obj):
        colors = {'assigned':'#3b82f6','picked_up':'#8b5cf6','out_for_delivery':'#f59e0b',
                  'delivered':'#10b981','failed':'#ef4444'}
        c = colors.get(obj.status, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:2px 10px;'
            f'border-radius:10px;font-size:11px;font-weight:700;">{obj.get_status_display()}</span>'
        )
    get_status_badge.short_description = 'Status'


# ── Notification ─────────────────────────────────────
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['recipient', 'notif_type', 'title', 'is_read', 'created_at']
    list_filter = ['notif_type', 'is_read']
    search_fields = ['recipient__username', 'title', 'message']
    readonly_fields = ['created_at']
    actions = ['mark_all_read']

    def mark_all_read(self, request, queryset):
        queryset.update(is_read=True)
    mark_all_read.short_description = '✓ Mark as Read'


# ── SystemLog ────────────────────────────────────────
@admin.register(SystemLog)
class SystemLogAdmin(admin.ModelAdmin):
    list_display = ['get_type_badge', 'message', 'related_donation', 'related_request', 'created_at']
    list_filter = ['log_type', 'created_at']
    search_fields = ['message']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'

    def get_type_badge(self, obj):
        colors = {'info':'#3b82f6','warning':'#f59e0b','error':'#ef4444',
                  'fraud':'#7c3aed','urgent':'#f97316','success':'#10b981'}
        c = colors.get(obj.log_type, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:2px 10px;'
            f'border-radius:10px;font-size:11px;font-weight:700;">{obj.get_log_type_display()}</span>'
        )
    get_type_badge.short_description = 'Type'


# ── DailyAnalytics ───────────────────────────────────
@admin.register(DailyAnalytics)
class DailyAnalyticsAdmin(admin.ModelAdmin):
    list_display = ['date', 'total_donations', 'total_requests', 'completed_requests',
                    'people_fed', 'waste_reduction_kg', 'total_kg_distributed',
                    'active_volunteers', 'get_success_rate']
    readonly_fields = ['date']
    ordering = ['-date']

    def get_success_rate(self, obj):
        rate = obj.success_rate
        c = '#10b981' if rate >= 70 else '#f59e0b' if rate >= 40 else '#ef4444'
        return mark_safe(f'<span style="color:{c};font-weight:bold;">{rate}%</span>')
    get_success_rate.short_description = 'Success Rate'


# ── NGOProfile ───────────────────────────────────────
@admin.register(NGOProfile)
class NGOProfileAdmin(admin.ModelAdmin):
    list_display = ['organization_name', 'get_user', 'registration_number',
                    'people_served_daily', 'total_food_received_kg', 'is_verified']
    list_filter = ['is_verified']
    search_fields = ['organization_name', 'registration_number']
    list_editable = ['is_verified']

    def get_user(self, obj):
        return obj.user_profile.user.get_full_name() or obj.user_profile.user.username
    get_user.short_description = 'User'


# ── New Model Admin Registrations ────────────────────────
from .models import EmergencyAlert, FoodBankInventory, VolunteerFeedback
from .models import FoodWasteReport, CommunityPost, DonationSubscription, SupportTicket


@admin.register(EmergencyAlert)
class EmergencyAlertAdmin(admin.ModelAdmin):
    list_display = ['get_severity_badge', 'title', 'area', 'people_affected', 'get_status_badge', 'created_at']
    list_filter = ['severity', 'status', 'area']
    search_fields = ['title', 'description']
    readonly_fields = ['created_at']
    actions = ['mark_resolved']

    def get_severity_badge(self, obj):
        colors = {'moderate': '#f59e0b', 'severe': '#ef4444', 'critical': '#7c3aed'}
        c = colors.get(obj.severity, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:3px 10px;border-radius:10px;font-size:11px;font-weight:700;">'
            f'{"🟡" if obj.severity=="moderate" else "🔴" if obj.severity=="severe" else "🚨"} {obj.get_severity_display()}</span>'
        )
    get_severity_badge.short_description = 'Severity'

    def get_status_badge(self, obj):
        colors = {'open': '#ef4444', 'responding': '#f59e0b', 'resolved': '#10b981'}
        c = colors.get(obj.status, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:2px 8px;border-radius:8px;font-size:11px;font-weight:700;">{obj.get_status_display()}</span>'
        )
    get_status_badge.short_description = 'Status'

    def mark_resolved(self, request, queryset):
        from django.utils import timezone
        queryset.update(status='resolved', resolved_at=timezone.now())
        self.message_user(request, f'{queryset.count()} alerts marked resolved.')
    mark_resolved.short_description = '✅ Mark as Resolved'


@admin.register(FoodBankInventory)
class FoodBankInventoryAdmin(admin.ModelAdmin):
    list_display = ['item_name', 'area', 'food_type', 'quantity', 'unit', 'get_stock_status', 'last_updated']
    list_filter = ['area', 'food_type', 'unit']
    search_fields = ['item_name']
    list_editable = ['quantity']

    def get_stock_status(self, obj):
        if obj.is_low:
            return mark_safe('<span style="color:#ef4444;font-weight:bold;">⚠️ LOW STOCK</span>')
        return mark_safe('<span style="color:#10b981;font-weight:bold;">✓ OK</span>')
    get_stock_status.short_description = 'Stock Level'


@admin.register(VolunteerFeedback)
class VolunteerFeedbackAdmin(admin.ModelAdmin):
    list_display = ['assignment', 'get_stars', 'food_quality', 'timeliness', 'volunteer_behaviour', 'would_recommend', 'created_at']
    list_filter = ['rating', 'would_recommend']
    readonly_fields = ['created_at']

    def get_stars(self, obj):
        return mark_safe(f'{"⭐" * obj.rating} ({obj.rating}/5)')
    get_stars.short_description = 'Overall Rating'


@admin.register(FoodWasteReport)
class FoodWasteReportAdmin(admin.ModelAdmin):
    list_display = ['reported_by', 'waste_kg', 'food_type', 'area', 'created_at']
    list_filter = ['food_type', 'area']
    readonly_fields = ['created_at']


@admin.register(CommunityPost)
class CommunityPostAdmin(admin.ModelAdmin):
    list_display = ['get_type_badge', 'title', 'author', 'area', 'likes', 'is_pinned', 'is_approved', 'created_at']
    list_filter = ['post_type', 'is_pinned', 'is_approved']
    search_fields = ['title', 'content']
    list_editable = ['is_pinned', 'is_approved']

    def get_type_badge(self, obj):
        colors = {
            'announcement': '#3b82f6', 'need': '#ef4444',
            'thanks': '#10b981', 'tip': '#f59e0b', 'event': '#8b5cf6'
        }
        c = colors.get(obj.post_type, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:2px 8px;border-radius:8px;font-size:11px;font-weight:700;">{obj.get_post_type_display()}</span>'
        )
    get_type_badge.short_description = 'Type'


@admin.register(DonationSubscription)
class DonationSubscriptionAdmin(admin.ModelAdmin):
    list_display = ['get_donor', 'food_type', 'quantity_kg', 'pickup_area', 'frequency', 'next_donation_date', 'total_donated_kg', 'times_donated', 'is_active']
    list_filter = ['frequency', 'is_active', 'food_type']
    list_editable = ['is_active']

    def get_donor(self, obj):
        return obj.donor.get_full_name() or obj.donor.username
    get_donor.short_description = 'Donor'


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ['get_id', 'subject', 'submitted_by', 'category', 'get_priority_badge', 'get_status_badge', 'created_at']
    list_filter = ['status', 'category', 'priority']
    search_fields = ['subject', 'description']
    readonly_fields = ['created_at', 'updated_at']
    actions = ['mark_resolved_tickets']

    def get_id(self, obj):
        return mark_safe(f'<strong>#{obj.id}</strong>')
    get_id.short_description = '#'

    def get_priority_badge(self, obj):
        colors = {'low': '#6b7280', 'medium': '#f59e0b', 'high': '#ef4444'}
        c = colors.get(obj.priority, '#6b7280')
        return mark_safe(f'<span style="color:{c};font-weight:bold;">{obj.get_priority_display()}</span>')
    get_priority_badge.short_description = 'Priority'

    def get_status_badge(self, obj):
        colors = {'open': '#ef4444', 'in_progress': '#f59e0b', 'resolved': '#10b981', 'closed': '#6b7280'}
        c = colors.get(obj.status, '#6b7280')
        return mark_safe(
            f'<span style="background:{c};color:white;padding:2px 8px;border-radius:8px;font-size:11px;font-weight:700;">{obj.get_status_display()}</span>'
        )
    get_status_badge.short_description = 'Status'

    def mark_resolved_tickets(self, request, queryset):
        queryset.update(status='resolved')
        self.message_user(request, f'{queryset.count()} tickets resolved.')
    mark_resolved_tickets.short_description = '✅ Mark Resolved'
