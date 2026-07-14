import os
import random
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from smart_food.models import (
    Area, UserProfile, Volunteer, NGOProfile,
    FoodDonation, FoodRequest, VolunteerAssignment, AreaDistance,
    SystemLog, DailyAnalytics, Notification
)
from smart_food.algorithms import PriorityQueueEngine, FoodMatcher, VolunteerAssigner

class Command(BaseCommand):
    help = 'Clear existing mock data and seed massive dataset focused only on Tamil Nadu'

    def handle(self, *args, **kwargs):
        self.stdout.write("Clearing old data (Keeping Superusers)...")

        # Delete operations
        VolunteerAssignment.objects.all().delete()
        FoodRequest.objects.all().delete()
        FoodDonation.objects.all().delete()
        NGOProfile.objects.all().delete()
        Volunteer.objects.all().delete()
        UserProfile.objects.exclude(user__is_superuser=True).delete()
        User.objects.exclude(is_superuser=True).delete()
        AreaDistance.objects.all().delete()
        Area.objects.all().delete()
        SystemLog.objects.all().delete()
        DailyAnalytics.objects.all().delete()
        Notification.objects.all().delete()

        self.stdout.write("Generating 250+ Tamil Nadu Areas...")
        
        # TN Hubs
        hubs = [
            ("Chennai", 13.0827, 80.2707, 20),
            ("Coimbatore", 11.0168, 76.9558, 20),
            ("Madurai", 9.9252, 78.1198, 15),
            ("Tiruchirappalli", 10.7905, 78.7047, 15),
            ("Salem", 11.6643, 78.1460, 15),
            ("Tiruppur", 11.1085, 77.3411, 10),
            ("Erode", 11.3410, 77.7172, 10),
            ("Vellore", 12.9165, 79.1325, 10),
            ("Thoothukudi", 8.7642, 78.1348, 10),
            ("Namakkal", 11.2189, 78.1674, 5),
            ("Kanyakumari", 8.0883, 77.5385, 10),
            ("Dindigul", 10.3673, 77.9803, 10),
            ("Thanjavur", 10.7870, 79.1378, 10),
            ("Ranipet", 12.9275, 79.3302, 5),
            ("Sivakasi", 9.4533, 77.8024, 5),
            ("Karur", 10.9504, 78.0833, 5),
            ("Ooty", 11.4102, 76.6950, 5),
            ("Hosur", 12.7409, 77.8253, 5),
            ("Viluppuram", 11.9401, 79.4861, 5),
            ("Kanchipuram", 12.8368, 79.7036, 10),
            ("Cuddalore", 11.7480, 79.7714, 5),
            ("Pudukkottai", 10.3797, 78.8205, 5),
            ("Nagapattinam", 10.7672, 79.8433, 5),
            ("Ramanathapuram", 9.3639, 78.8321, 5),
            ("Sivaganga", 9.8433, 78.4809, 5),
            ("Tirunelveli", 8.7139, 77.7567, 10),
            ("Krishnagiri", 12.5186, 78.2137, 5),
            ("Dharmapuri", 12.1211, 78.1582, 5),
            ("Theni", 10.0104, 77.4768, 5)
        ]

        areas_list = []
        loc_counter = 1
        for city, base_lat, base_lng, count in hubs:
            for i in range(count):
                # Add random slight offset for different neighborhoods (about 1-10km diff)
                lat_offset = random.uniform(-0.15, 0.15)
                lng_offset = random.uniform(-0.15, 0.15)
                
                area = Area.objects.create(
                    name=f"{city} Locality {i+1}",
                    city=city,
                    state="Tamil Nadu",
                    pincode=f"6{random.randint(0,9)}{random.randint(0,9)}{random.randint(100,999)}",
                    latitude=base_lat + lat_offset,
                    longitude=base_lng + lng_offset,
                    population_served=random.randint(1000, 50000)
                )
                areas_list.append(area)

        self.stdout.write(f"Generated {len(areas_list)} areas. Generating Users...")
        
        roles = ['donor', 'ngo', 'volunteer']
        users_list = []
        # Generate 300 Users
        for i in range(300):
            role = random.choices(roles, weights=[40, 30, 30])[0]
            username = f"{role}_tn_{i}"
            user = User.objects.create_user(username=username, email=f"{username}@example.com", password="password123")
            user.first_name = f"Test_{role}"
            user.save()
            
            area = random.choice(areas_list)
            profile = UserProfile.objects.create(
                user=user, role=role, phone=f"98{random.randint(10000000,99999999)}",
                area=area, is_active=True
            )
            users_list.append(profile)

            if role == 'volunteer':
                v = Volunteer.objects.create(
                    user_profile=profile, status=random.choice(['available', 'busy']),
                    rating=round(random.uniform(3.5, 5.0), 1), area=area,
                    total_deliveries=random.randint(0, 50), is_verified=True,
                    vehicle_type=random.choice(['bike', 'car', 'van'])
                )
            elif role == 'ngo':
                n = NGOProfile.objects.create(
                    user_profile=profile, organization_name=f"Tamil Nadu Relief {i}",
                    people_served_daily=random.randint(50, 500), is_verified=True
                )

        self.stdout.write("Seeding Food Donations (active & completed)...")
        donors = [u for u in users_list if u.role == 'donor']
        donations = []
        food_types = [c[0] for c in FoodDonation.FOOD_TYPE_CHOICES]
        
        for i in range(250):
            donor = random.choice(donors)
            qty = random.uniform(5.0, 100.0)
            status = random.choices(
                ['available', 'reserved', 'delivered', 'expired'], 
                weights=[60, 10, 20, 10]
            )[0]
            
            d = FoodDonation.objects.create(
                donor=donor.user, food_type=random.choice(food_types),
                description=f"Fresh {status} batch in {donor.area.city}",
                quantity_kg=qty, serves_people=int(qty * 3),
                pickup_area=donor.area, status=status,
                is_urgent=random.choice([True, False]),
                expires_at=timezone.now() + timedelta(hours=random.randint(1, 48) if status in ['available', 'reserved'] else -random.randint(1, 48))
            )
            donations.append(d)

        self.stdout.write("Seeding Food Requests...")
        ngos = [u for u in users_list if u.role == 'ngo']
        reqs = []
        hunger_levels = [c[0] for c in FoodRequest.HUNGER_LEVEL_CHOICES]
        categories = [c[0] for c in FoodRequest.CATEGORY_CHOICES]
        
        for i in range(300):
            ngo = random.choice(ngos)
            status = random.choices(
                ['pending', 'processing', 'assigned', 'picked_up', 'delivered'],
                weights=[50, 10, 10, 10, 20]
            )[0]
            
            r = FoodRequest.objects.create(
                requester=ngo.user, area=ngo.area, category=random.choice(categories),
                people_count=random.randint(10, 200),
                hunger_level=random.choice(hunger_levels),
                status=status
            )
            r.priority_score = PriorityQueueEngine.calculate_score(r)
            r.save()
            reqs.append(r)

        self.stdout.write("Matching and Assigning...")
        vols = Volunteer.objects.all()
        
        for r in reqs:
            if r.status in ['assigned', 'picked_up', 'delivered']:
                # mock a match and assignment
                d = random.choice(donations)
                r.matched_donation = d
                r.save()
                
                vol = random.choice(vols)
                a = VolunteerAssignment.objects.create(
                    volunteer=vol, food_request=r, status=r.status,
                    kg_delivered=d.quantity_kg, people_fed=r.people_count
                )
                if r.status == 'delivered':
                    a.delivered_at = timezone.now() - timedelta(hours=random.randint(1,24))
                    a.save()
                    d.status = 'delivered'
                    d.save()

        # Update Daily Analytics
        self.stdout.write("Updating Analytics...")
        for i in range(10):
            d = timezone.now().date() - timedelta(days=i)
            DailyAnalytics.objects.create(
                date=d, total_donations=random.randint(20, 100),
                total_requests=random.randint(30, 80),
                completed_requests=random.randint(15, 60),
                people_fed=random.randint(50, 2000),
                total_kg_distributed=random.uniform(50.0, 500.0),
                active_volunteers=random.randint(10, 50)
            )
            
        self.stdout.write(self.style.SUCCESS('Successfully seeded massive Tamil Nadu dataset: 250+ Areas, 300 Users, 550 Records!'))
