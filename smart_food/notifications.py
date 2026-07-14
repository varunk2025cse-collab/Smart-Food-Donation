"""
Smart Food System - Notification Engine
Handles: In-app notifications, SMS (Twilio), WhatsApp, Email
"""
from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone


def send_notification(recipient, notif_type, title, message, link=''):
    """Create in-app notification for a user"""
    from .models import Notification
    Notification.objects.create(
        recipient=recipient,
        notif_type=notif_type,
        title=title,
        message=message,
        link=link,
    )


def notify_volunteer_assigned(assignment):
    """Notify volunteer when assigned a delivery"""
    vol_user = assignment.volunteer.user_profile.user
    req = assignment.food_request
    send_notification(
        recipient=vol_user,
        notif_type='assignment',
        title='🚴 New Delivery Assignment!',
        message=(f'You have been assigned to deliver food to {req.area.name}. '
                 f'{req.people_count} people are waiting. ETA: {assignment.estimated_minutes} min.'),
        link='/manage/',
    )
    # Try SMS if Twilio configured
    phone = assignment.volunteer.user_profile.phone or assignment.volunteer.user_profile.whatsapp
    if phone and settings.TWILIO_ACCOUNT_SID:
        send_sms(phone,
            f"[SmartFood] New delivery: {req.people_count} people at {req.area.name}. "
            f"ETA {assignment.estimated_minutes} min. Open: http://127.0.0.1:8000/manage/")


def notify_delivery_complete(assignment):
    """Notify requester when food is delivered"""
    req_user = assignment.food_request.requester
    req = assignment.food_request
    send_notification(
        recipient=req_user,
        notif_type='delivered',
        title='✅ Food Delivered!',
        message=(f'Your food request #{req.id} has been fulfilled! '
                 f'{req.people_count} people have received food. Thank you!'),
        link='/',
    )


def notify_urgent_donation(donation, ngos):
    """Notify NGOs about an urgent donation"""
    for ngo_user in ngos:
        send_notification(
            recipient=ngo_user,
            notif_type='urgent',
            title='🔴 Urgent Donation Available!',
            message=(f'{donation.quantity_kg}kg of {donation.get_food_type_display()} '
                     f'is expiring soon at {donation.pickup_area.name}. Request now!'),
            link='/request-food/',
        )


def notify_new_donation(donation):
    """Notify nearby NGOs about new donation"""
    from .models import UserProfile
    nearby_ngos = UserProfile.objects.filter(
        role='ngo', is_active=True, area=donation.pickup_area
    ).select_related('user')
    for profile in nearby_ngos:
        send_notification(
            recipient=profile.user,
            notif_type='new_donation',
            title='🍱 New Food Available in Your Area!',
            message=(f'{donation.quantity_kg}kg of {donation.get_food_type_display()} '
                     f'is available at {donation.pickup_area.name} by {donation.donor.get_full_name() or donation.donor.username}.'),
            link='/request-food/',
        )


def send_sms(phone_number, message):
    """Send SMS via Twilio (requires TWILIO settings)"""
    try:
        if not settings.TWILIO_ACCOUNT_SID:
            print(f"[SMS - Console Mode] To: {phone_number}\nMsg: {message}")
            return True
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        client.messages.create(
            body=message,
            from_=settings.TWILIO_PHONE_NUMBER,
            to=f'+91{phone_number.replace(" ", "").replace("+91", "")}'
        )
        return True
    except Exception as e:
        print(f"SMS Error: {e}")
        return False


def get_unread_count(user):
    """Get unread notification count for a user"""
    from .models import Notification
    return Notification.objects.filter(recipient=user, is_read=False).count()
