from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.dashboard, name='dashboard'),
    path('donate/', views.donate_page, name='donate'),
    path('request-food/', views.request_page, name='request_food'),
    path('manage/', views.manage_requests, name='manage_requests'),
    path('volunteers/', views.volunteers_page, name='volunteers'),
    path('donations/', views.donations_list, name='donations_list'),
    path('requests/', views.requests_list, name='requests_list'),
    path('analytics/', views.analytics_page, name='analytics'),
    path('ngo/', views.ngo_portal, name='ngo_portal'),
    path('notifications/', views.notifications_page, name='notifications'),
    path('map/', views.map_view, name='map_view'),
    path('api/docs/', views.api_docs, name='api_docs'),
    path('api/donate/', views.api_donate, name='api_donate'),
    path('api/donations/', views.api_list_donations, name='api_donations'),
    path('api/request/', views.api_request_food, name='api_request'),
    path('api/requests/', views.api_list_requests, name='api_requests'),
    path('api/assign-volunteer/', views.api_assign_volunteer, name='api_assign_volunteer'),
    path('api/mark-delivered/', views.api_mark_delivered, name='api_mark_delivered'),
    path('api/volunteer-stats/', views.api_volunteer_stats, name='api_volunteer_stats'),
    path('api/process-queue/', views.api_process_queue, name='api_process_queue'),
    path('api/check-urgency/', views.api_check_urgency, name='api_check_urgency'),
    path('api/fraud-detection/', views.api_fraud_detection, name='api_fraud_detection'),
    path('api/analytics/', views.api_analytics, name='api_analytics'),
    path('api/add-area/', views.api_add_area, name='api_add_area'),
    path('export/donations/', views.export_donations_csv, name='export_donations'),
    path('export/requests/', views.export_requests_csv, name='export_requests'),

    # ── New Feature Pages ─────────────────────
    path('impact/', views.impact_page, name='impact'),
    path('leaderboard/', views.leaderboard_page, name='leaderboard'),
    path('track/<int:assignment_id>/', views.track_delivery, name='track_delivery'),
    path('print/report/', views.print_report, name='print_report'),

    # ── Map Data APIs ─────────────────────────
    path('api/map-data/', views.api_map_data, name='api_map_data'),
    path('api/live-stats/', views.api_live_stats, name='api_live_stats'),
    path('api/area-update/', views.api_update_area_coords, name='api_area_update'),

    # ── Emergency SOS ─────────────────────────
    path('emergency/', views.emergency_page, name='emergency'),
    path('emergency/create/', views.create_emergency, name='create_emergency'),
    path('emergency/<int:alert_id>/respond/', views.respond_emergency, name='respond_emergency'),

    # ── Food Bank ─────────────────────────────
    path('foodbank/', views.foodbank_page, name='foodbank'),
    path('foodbank/add/', views.add_inventory, name='add_inventory'),

    # ── Community Board ───────────────────────
    path('community/', views.community_page, name='community'),
    path('community/post/', views.create_post, name='create_post'),
    path('community/<int:post_id>/like/', views.like_post, name='like_post'),

    # ── Recurring Donations ───────────────────
    path('subscriptions/', views.subscriptions_page, name='subscriptions'),
    path('subscriptions/create/', views.create_subscription, name='create_subscription'),

    # ── Feedback & Rating ─────────────────────
    path('feedback/<int:assignment_id>/', views.submit_feedback, name='submit_feedback'),

    # ── Support ───────────────────────────────
    path('support/', views.support_page, name='support'),
    path('support/create/', views.create_ticket, name='create_ticket'),

    # ── Waste Report ──────────────────────────
    path('waste-report/', views.waste_report_page, name='waste_report'),

    # ── Profile ───────────────────────────────
    path('profile/', views.profile_page, name='profile'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),

    # ── Search ────────────────────────────────
    path('search/', views.search_page, name='search'),
    # ── Extra Pages ──────────────────────────
    path('tips/', views.food_safety_tips, name='food_safety_tips'),
    path('health/', views.system_health, name='system_health'),
    path('areas/', views.areas_page, name='areas_page'),
    path('password/', views.change_password, name='change_password'),
    path('volunteer/register/', views.volunteer_register, name='volunteer_register'),
    path('ngo/verify/', views.ngo_verify_request, name='ngo_verify_request'),

    # ── AJAX endpoints ──────────────────────
    path('api/notification-count/', views.api_notification_count, name='api_notif_count'),
    path('api/donation-stats/', views.api_donation_stats, name='api_donation_stats'),
]