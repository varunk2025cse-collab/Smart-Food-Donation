"""
Smart Food Donation & Wastage Reduction System
Database Models - 11 Core Models (Enhanced)
"""
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


class Area(models.Model):
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=100, default='')
    state = models.CharField(max_length=100, default='Tamil Nadu')
    pincode = models.CharField(max_length=10, default='')
    latitude = models.FloatField(default=0.0)
    longitude = models.FloatField(default=0.0)
    is_active = models.BooleanField(default=True)
    population_served = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.name}, {self.city}"

    class Meta:
        ordering = ['name']


class AreaDistance(models.Model):
    from_area = models.ForeignKey(Area, related_name='distances_from', on_delete=models.CASCADE)
    to_area = models.ForeignKey(Area, related_name='distances_to', on_delete=models.CASCADE)
    distance_km = models.FloatField()
    estimated_minutes = models.IntegerField()

    def __str__(self):
        return f"{self.from_area.name} → {self.to_area.name} ({self.distance_km} km)"

    class Meta:
        unique_together = ('from_area', 'to_area')


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('donor', 'Donor'),
        ('ngo', 'NGO'),
        ('volunteer', 'Volunteer'),
        ('admin', 'Admin'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='donor')
    phone = models.CharField(max_length=15, blank=True)
    whatsapp = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, blank=True)
    preferred_language = models.CharField(max_length=10, default='en',
        choices=[('en','English'),('ta','Tamil'),('hi','Hindi')])
    is_active = models.BooleanField(default=True)
    is_flagged = models.BooleanField(default=False)
    flag_reason = models.TextField(blank=True)
    total_donations = models.IntegerField(default=0)
    total_requests = models.IntegerField(default=0)
    profile_photo = models.ImageField(upload_to='profiles/', null=True, blank=True)
    bio = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_active = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.role})"


class Volunteer(models.Model):
    STATUS_CHOICES = [
        ('available', 'Available'),
        ('busy', 'Busy'),
        ('offline', 'Offline'),
    ]
    user_profile = models.OneToOneField(UserProfile, on_delete=models.CASCADE, related_name='volunteer_profile')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    rating = models.FloatField(default=5.0, validators=[MinValueValidator(1.0), MaxValueValidator(5.0)])
    active_deliveries = models.IntegerField(default=0)
    total_deliveries = models.IntegerField(default=0)
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, blank=True)
    vehicle_type = models.CharField(max_length=50, blank=True, default='bike')
    is_verified = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user_profile} - {self.status}"


class FoodDonation(models.Model):
    FOOD_TYPE_CHOICES = [
        ('cooked', 'Cooked Food'),
        ('raw', 'Raw Ingredients'),
        ('packaged', 'Packaged Food'),
        ('fruits', 'Fruits & Vegetables'),
        ('dairy', 'Dairy Products'),
        ('bakery', 'Bakery Items'),
        ('beverages', 'Beverages'),
        ('grains', 'Grains & Pulses'),
    ]
    STATUS_CHOICES = [
        ('available', 'Available'),
        ('reserved', 'Reserved'),
        ('delivered', 'Delivered'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    ]

    donor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='donations')
    food_type = models.CharField(max_length=20, choices=FOOD_TYPE_CHOICES)
    description = models.TextField()
    quantity_kg = models.FloatField()
    serves_people = models.IntegerField(default=0)
    pickup_area = models.ForeignKey(Area, on_delete=models.CASCADE, related_name='donations')
    pickup_address = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=15, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    is_urgent = models.BooleanField(default=False)
    is_vegetarian = models.BooleanField(default=True)
    allergen_info = models.TextField(blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    notes = models.TextField(blank=True)
    notification_sent = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.food_type} - {self.quantity_kg}kg by {self.donor.username}"

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    @property
    def time_left(self):
        delta = self.expires_at - timezone.now()
        if delta.total_seconds() < 0:
            return "Expired"
        hours = int(delta.total_seconds() // 3600)
        mins = int((delta.total_seconds() % 3600) // 60)
        return f"{hours}h {mins}m"

    class Meta:
        ordering = ['-created_at']


class FoodRequest(models.Model):
    HUNGER_LEVEL_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical Emergency'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('assigned', 'Volunteer Assigned'),
        ('picked_up', 'Food Picked Up'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]
    CATEGORY_CHOICES = [
        ('orphanage', 'Orphanage'),
        ('old_age', 'Old Age Home'),
        ('shelter', 'Shelter Home'),
        ('flood_relief', 'Flood/Disaster Relief'),
        ('daily_poor', 'Daily Poor Families'),
        ('migrant', 'Migrant Workers'),
        ('hospital', 'Hospital Patients'),
        ('other', 'Other'),
    ]

    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name='requests')
    area = models.ForeignKey(Area, on_delete=models.CASCADE, related_name='requests')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    people_count = models.IntegerField()
    children_count = models.IntegerField(default=0)
    elderly_count = models.IntegerField(default=0)
    hunger_level = models.CharField(max_length=10, choices=HUNGER_LEVEL_CHOICES)
    description = models.TextField(blank=True)
    delivery_address = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=15, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    priority_score = models.FloatField(default=0.0)
    is_suspicious = models.BooleanField(default=False)
    fraud_reason = models.TextField(blank=True)
    matched_donation = models.ForeignKey(FoodDonation, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='matched_requests')
    is_recurring = models.BooleanField(default=False)
    recurring_days = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Request by {self.requester.username} - {self.people_count} people ({self.hunger_level})"

    class Meta:
        ordering = ['-priority_score', '-created_at']


class VolunteerAssignment(models.Model):
    STATUS_CHOICES = [
        ('assigned', 'Assigned'),
        ('picked_up', 'Picked Up'),
        ('out_for_delivery', 'Out for Delivery'),
        ('delivered', 'Delivered'),
        ('failed', 'Failed'),
    ]

    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name='assignments')
    food_request = models.ForeignKey(FoodRequest, on_delete=models.CASCADE, related_name='assignments')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='assigned')
    estimated_minutes = models.IntegerField(default=30)
    assigned_at = models.DateTimeField(auto_now_add=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    feedback = models.TextField(blank=True)
    rating_given = models.IntegerField(null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)])
    kg_delivered = models.FloatField(default=0.0)
    people_fed = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.volunteer} → {self.food_request}"

    class Meta:
        ordering = ['-assigned_at']


class Notification(models.Model):
    TYPE_CHOICES = [
        ('assignment', 'Volunteer Assigned'),
        ('delivered', 'Delivery Complete'),
        ('urgent', 'Urgent Donation'),
        ('fraud', 'Fraud Alert'),
        ('new_donation', 'New Donation Available'),
        ('new_request', 'New Request Received'),
    ]
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notif_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    link = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.notif_type} → {self.recipient.username}"

    class Meta:
        ordering = ['-created_at']


class SystemLog(models.Model):
    LOG_TYPE_CHOICES = [
        ('info', 'Info'),
        ('warning', 'Warning'),
        ('error', 'Error'),
        ('fraud', 'Fraud Alert'),
        ('urgent', 'Urgent'),
        ('success', 'Success'),
    ]
    log_type = models.CharField(max_length=20, choices=LOG_TYPE_CHOICES, default='info')
    message = models.TextField()
    related_donation = models.ForeignKey(FoodDonation, on_delete=models.SET_NULL, null=True, blank=True)
    related_request = models.ForeignKey(FoodRequest, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.log_type.upper()}] {self.message[:60]}"

    class Meta:
        ordering = ['-created_at']


class DailyAnalytics(models.Model):
    date = models.DateField(unique=True)
    total_donations = models.IntegerField(default=0)
    total_requests = models.IntegerField(default=0)
    completed_requests = models.IntegerField(default=0)
    waste_reduction_kg = models.FloatField(default=0.0)
    active_volunteers = models.IntegerField(default=0)
    fraud_detected = models.IntegerField(default=0)
    avg_delivery_minutes = models.FloatField(default=0.0)
    people_fed = models.IntegerField(default=0)
    total_kg_distributed = models.FloatField(default=0.0)

    def __str__(self):
        return f"Analytics for {self.date}"

    @property
    def success_rate(self):
        if self.total_requests == 0:
            return 0
        return round((self.completed_requests / self.total_requests) * 100, 1)

    class Meta:
        ordering = ['-date']


class NGOProfile(models.Model):
    """Extended profile for NGO organizations"""
    user_profile = models.OneToOneField(UserProfile, on_delete=models.CASCADE, related_name='ngo_profile')
    organization_name = models.CharField(max_length=200)
    registration_number = models.CharField(max_length=100, blank=True)
    established_year = models.IntegerField(null=True, blank=True)
    website = models.URLField(blank=True)
    description = models.TextField(blank=True)
    people_served_daily = models.IntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    verification_doc = models.FileField(upload_to='ngo_docs/', null=True, blank=True)
    total_food_received_kg = models.FloatField(default=0.0)
    areas_served = models.ManyToManyField(Area, blank=True)

    def __str__(self):
        return self.organization_name


# ═══════════════════════════════════════════════════
# NEW MODELS — Emergency, Chat, Rating, Subscription
# ═══════════════════════════════════════════════════

class EmergencyAlert(models.Model):
    """SOS emergency food alert for critical situations"""
    SEVERITY_CHOICES = [
        ('moderate', 'Moderate'),
        ('severe', 'Severe'),
        ('critical', 'Critical / Life Threatening'),
    ]
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('responding', 'Responding'),
        ('resolved', 'Resolved'),
    ]
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='emergency_alerts')
    area = models.ForeignKey('Area', on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField()
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='severe')
    people_affected = models.IntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    contact_phone = models.CharField(max_length=15, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    responders = models.ManyToManyField(User, related_name='emergency_responses', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.severity.upper()}] {self.title}"

    class Meta:
        ordering = ['-created_at']


class FoodBankInventory(models.Model):
    """Track food bank stock levels"""
    UNIT_CHOICES = [
        ('kg', 'Kilograms'),
        ('litre', 'Litres'),
        ('pieces', 'Pieces'),
        ('packets', 'Packets'),
        ('boxes', 'Boxes'),
    ]
    area = models.ForeignKey('Area', on_delete=models.CASCADE, related_name='inventory')
    item_name = models.CharField(max_length=100)
    food_type = models.CharField(max_length=20, choices=FoodDonation.FOOD_TYPE_CHOICES, default='raw')
    quantity = models.FloatField(default=0)
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES, default='kg')
    minimum_threshold = models.FloatField(default=5.0)
    last_updated = models.DateTimeField(auto_now=True)
    added_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"{self.item_name} — {self.quantity} {self.unit} @ {self.area}"

    @property
    def is_low(self):
        return self.quantity <= self.minimum_threshold

    class Meta:
        ordering = ['area', 'item_name']
        verbose_name_plural = 'Food Bank Inventory'


class VolunteerFeedback(models.Model):
    """Feedback and ratings after delivery"""
    assignment = models.OneToOneField('VolunteerAssignment', on_delete=models.CASCADE,
                                      related_name='detailed_feedback')
    rating = models.IntegerField(default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)])
    food_quality = models.IntegerField(default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)])
    timeliness = models.IntegerField(default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)])
    volunteer_behaviour = models.IntegerField(default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    would_recommend = models.BooleanField(default=True)
    submitted_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback for Assignment #{self.assignment.id}"


class FoodWasteReport(models.Model):
    """Report food waste incidents to prevent in future"""
    reported_by = models.ForeignKey(User, on_delete=models.CASCADE)
    area = models.ForeignKey('Area', on_delete=models.CASCADE)
    waste_kg = models.FloatField()
    food_type = models.CharField(max_length=20, choices=FoodDonation.FOOD_TYPE_CHOICES)
    reason = models.TextField()
    prevention_suggestion = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.waste_kg}kg wasted at {self.area}"

    class Meta:
        ordering = ['-created_at']


class CommunityPost(models.Model):
    """Community board — announcements, needs, thanks"""
    POST_TYPE_CHOICES = [
        ('announcement', '📢 Announcement'),
        ('need', '🙏 Food Need'),
        ('thanks', '💚 Thank You'),
        ('tip', '💡 Tip / Advice'),
        ('event', '📅 Food Event'),
    ]
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_posts')
    post_type = models.CharField(max_length=20, choices=POST_TYPE_CHOICES, default='announcement')
    title = models.CharField(max_length=200)
    content = models.TextField()
    area = models.ForeignKey('Area', on_delete=models.SET_NULL, null=True, blank=True)
    is_pinned = models.BooleanField(default=False)
    likes = models.IntegerField(default=0)
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.post_type}] {self.title}"

    class Meta:
        ordering = ['-is_pinned', '-created_at']


class DonationSubscription(models.Model):
    """Recurring donation schedule — donors commit to donate regularly"""
    FREQUENCY_CHOICES = [
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('biweekly', 'Every 2 Weeks'),
        ('monthly', 'Monthly'),
    ]
    donor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='subscriptions')
    food_type = models.CharField(max_length=20, choices=FoodDonation.FOOD_TYPE_CHOICES)
    quantity_kg = models.FloatField()
    pickup_area = models.ForeignKey('Area', on_delete=models.CASCADE)
    frequency = models.CharField(max_length=20, choices=FREQUENCY_CHOICES)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    next_donation_date = models.DateField()
    total_donated_kg = models.FloatField(default=0)
    times_donated = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.donor.username} — {self.quantity_kg}kg {self.food_type} ({self.frequency})"

    class Meta:
        ordering = ['next_donation_date']


class SupportTicket(models.Model):
    """Help/support system for users"""
    CATEGORY_CHOICES = [
        ('technical', '🔧 Technical Issue'),
        ('donation', '🍱 Donation Help'),
        ('request', '🙏 Request Help'),
        ('volunteer', '🚴 Volunteer Help'),
        ('fraud', '⚠️ Report Fraud'),
        ('other', '📋 Other'),
    ]
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ]
    submitted_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='support_tickets')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    subject = models.CharField(max_length=200)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    priority = models.CharField(max_length=10,
        choices=[('low','Low'),('medium','Medium'),('high','High')], default='medium')
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='resolved_tickets')
    response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Ticket #{self.id}: {self.subject}"

    class Meta:
        ordering = ['-created_at']
