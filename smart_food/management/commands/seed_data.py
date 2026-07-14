"""
Seed sample data for Smart Food Donation System
Run: python manage.py seed_data
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
import random


class Command(BaseCommand):
    help = 'Seed rich sample data for Smart Food Donation System'

    def handle(self, *args, **kwargs):
        from smart_food.models import (
            Area, AreaDistance, UserProfile, Volunteer,
            FoodDonation, FoodRequest, VolunteerAssignment,
            SystemLog, DailyAnalytics
        )

        self.stdout.write(self.style.WARNING('\n🌱 Seeding Smart Food System data...\n'))

        # Areas
        areas_data = [
            ('Anna Nagar',   'Chennai',  '600040', 13.0850, 80.2101, 150000),
            ('T. Nagar',     'Chennai',  '600017', 13.0418, 80.2341, 200000),
            ('Adyar',        'Chennai',  '600020', 13.0067, 80.2568, 120000),
            ('Velachery',    'Chennai',  '600042', 12.9815, 80.2180, 180000),
            ('Tambaram',     'Chennai',  '600045', 12.9249, 80.1000, 160000),
            ('Dindigul Town','Dindigul', '624001', 10.3624, 77.9695,  90000),
            ('Palani',       'Dindigul', '624601', 10.4492, 77.5208,  70000),
            ('Kodaikanal',   'Dindigul', '624101', 10.2381, 77.4892,  30000),
        ]
        areas = []
        for name, city, pincode, lat, lng, pop in areas_data:
            area, _ = Area.objects.get_or_create(
                name=name, city=city,
                defaults={'pincode': pincode, 'latitude': lat,
                          'longitude': lng, 'population_served': pop}
            )
            if area.latitude == 0.0:
                area.latitude = lat; area.longitude = lng
                area.population_served = pop; area.save()
            areas.append(area)
        self.stdout.write(f'  ✓ {len(areas)} areas')

        # Distances
        for fi, ti, dist, mins in [
            (0,1,5.0,15),(0,2,12.0,25),(0,3,18.0,35),(0,4,25.0,50),
            (1,2,8.0,18),(1,3,15.0,30),(1,4,22.0,45),
            (2,3,10.0,20),(2,4,18.0,38),(3,4,12.0,25),
            (5,6,30.0,60),(5,7,60.0,120),(6,7,40.0,80),
        ]:
            if fi < len(areas) and ti < len(areas):
                AreaDistance.objects.get_or_create(from_area=areas[fi], to_area=areas[ti],
                    defaults={'distance_km': dist, 'estimated_minutes': mins})
        self.stdout.write('  ✓ Area distances')

        # Admin
        if not User.objects.filter(username='admin').exists():
            admin = User.objects.create_superuser('admin', 'admin@smartfood.com', 'admin123456')
            admin.first_name = 'System'; admin.last_name = 'Admin'; admin.save()
            UserProfile.objects.create(user=admin, role='admin', area=areas[0])
        self.stdout.write('  ✓ Admin: admin / admin123456')

        # Donors
        donor_users = []
        for uname, fname, email, ai in [
            ('ravi_donor','Ravi Kumar','ravi@example.com',0),
            ('priya_donor','Priya Sharma','priya@example.com',1),
            ('hotel_grand','Hotel Grand Palace','hotel@grand.com',2),
            ('fresh_bakery','Fresh Bakery','bakery@fresh.com',3),
            ('star_caterers','Star Caterers','star@catering.com',0),
        ]:
            if not User.objects.filter(username=uname).exists():
                parts = fname.split(' ',1)
                u = User.objects.create_user(uname, email, 'pass123456')
                u.first_name = parts[0]; u.last_name = parts[1] if len(parts)>1 else ''; u.save()
                UserProfile.objects.create(user=u, role='donor', area=areas[ai])
            donor_users.append(User.objects.get(username=uname))
        self.stdout.write(f'  ✓ {len(donor_users)} donors')

        # NGOs
        for uname, fname, email, ai in [
            ('anbu_ngo','Anbu Illam NGO','anbu@ngo.com',5),
            ('care_foundation','Care Foundation','care@found.com',0),
            ('hope_trust','Hope Trust','hope@trust.com',2),
        ]:
            if not User.objects.filter(username=uname).exists():
                parts = fname.split(' ',1)
                u = User.objects.create_user(uname, email, 'pass123456')
                u.first_name = parts[0]; u.last_name = parts[1] if len(parts)>1 else ''; u.save()
                UserProfile.objects.create(user=u, role='ngo', area=areas[ai])
        self.stdout.write('  ✓ 3 NGOs')

        # Volunteers
        for uname, fname, email, ai, rating, vehicle, status, deliveries in [
            ('vel_vol','Vel Murugan','vel@vol.com',0,4.8,'bike','available',45),
            ('kumar_vol','Kumar Raj','kumar@vol.com',1,4.5,'cycle','available',32),
            ('sasi_vol','Sasikala Devi','sasi@vol.com',2,4.9,'bike','available',67),
            ('muthu_vol','Muthukumar','muthu@vol.com',3,4.2,'scooter','available',28),
            ('senthil_vol','Senthil Kumar','senthil@vol.com',5,4.7,'bike','busy',51),
            ('meena_vol','Meena Kumari','meena@vol.com',0,4.6,'car','available',39),
        ]:
            if not User.objects.filter(username=uname).exists():
                parts = fname.split(' ',1)
                u = User.objects.create_user(uname, email, 'pass123456')
                u.first_name = parts[0]; u.last_name = parts[1] if len(parts)>1 else ''; u.save()
                profile = UserProfile.objects.create(user=u, role='volunteer', area=areas[ai])
                Volunteer.objects.create(user_profile=profile, area=areas[ai], rating=rating,
                    vehicle_type=vehicle, status=status, total_deliveries=deliveries)
        self.stdout.write('  ✓ 6 volunteers')

        # Food Donations
        for i,(ftype,desc,qty,ai,exp_h) in enumerate([
            ('cooked','Wedding biryani and curry — fresh today',25.0,0,3),
            ('bakery','End-of-day bread, buns and pastries',8.0,1,2),
            ('cooked','Hotel buffet leftovers — rice, dal, sabzi',40.0,2,4),
            ('raw','Surplus rice and dhal from warehouse',50.0,3,8),
            ('fruits','Mixed fruits near best-before date',15.0,5,2),
            ('packaged','Biscuits and snacks — sealed packs',20.0,0,10),
            ('dairy','Surplus milk and curd from dairy',10.0,1,1),
            ('cooked','Office canteen surplus — healthy meals',18.0,4,2),
        ]):
            FoodDonation.objects.get_or_create(
                donor=donor_users[i % len(donor_users)], food_type=ftype, description=desc,
                defaults={'quantity_kg':qty,'pickup_area':areas[ai],
                    'expires_at':timezone.now()+timedelta(hours=exp_h),'status':'available'}
            )
        self.stdout.write('  ✓ Food donations')

        # Food Requests
        from smart_food.algorithms import PriorityQueueEngine
        for uname, fname, email, ai, pcount, hunger, desc in [
            ('lakshmi_r','Lakshmi Devi','lakshmi@req.com',1,20,'high','Street children shelter'),
            ('rajan_r','Rajan Kumar','rajan@req.com',2,15,'medium','Old age home'),
            ('kavitha_r','Kavitha','kavitha@req.com',5,30,'high','Flood relief camp'),
            ('arjun_r','Arjun Das','arjun@req.com',0,8,'low','Community kitchen'),
            ('sundari_r','Sundari Amma','sundari@req.com',3,25,'medium','Orphanage'),
            ('dinesh_r','Dinesh','dinesh@req.com',1,12,'high','Migrant workers camp'),
        ]:
            if not User.objects.filter(username=uname).exists():
                parts = fname.split(' ',1)
                u = User.objects.create_user(uname, email, 'pass123456')
                u.first_name = parts[0]; u.last_name = parts[1] if len(parts)>1 else ''; u.save()
                UserProfile.objects.create(user=u, role='ngo', area=areas[ai])
            u = User.objects.get(username=uname)
            if not FoodRequest.objects.filter(requester=u).exists():
                req = FoodRequest.objects.create(requester=u, area=areas[ai],
                    people_count=pcount, hunger_level=hunger, description=desc)
                req.priority_score = PriorityQueueEngine.calculate_score(req)
                req.save(update_fields=['priority_score'])
        self.stdout.write('  ✓ Food requests')

        # 7 days of historical analytics
        for i in range(7, 0, -1):
            d = timezone.now().date() - timedelta(days=i)
            DailyAnalytics.objects.get_or_create(date=d, defaults={
                'total_donations': random.randint(3,12),
                'total_requests': random.randint(4,15),
                'completed_requests': random.randint(2,10),
                'waste_reduction_kg': round(random.uniform(20,80),1),
                'active_volunteers': random.randint(3,6),
                'fraud_detected': random.randint(0,2),
                'avg_delivery_minutes': round(random.uniform(20,45),1),
            })
        DailyAnalytics.objects.update_or_create(date=timezone.now().date(), defaults={
            'total_donations': FoodDonation.objects.count(),
            'total_requests': FoodRequest.objects.count(),
            'completed_requests': FoodRequest.objects.filter(status='delivered').count(),
            'waste_reduction_kg': 0.0,
            'active_volunteers': Volunteer.objects.filter(status__in=['available','busy']).count(),
        })
        self.stdout.write('  ✓ Analytics data (7 days history)')

        # System logs
        if SystemLog.objects.count() < 3:
            SystemLog.objects.create(log_type='success', message='Smart Food System initialized successfully!')
            SystemLog.objects.create(log_type='info',
                message=f'{FoodDonation.objects.count()} donations, {FoodRequest.objects.count()} requests, {Volunteer.objects.filter(status="available").count()} volunteers online')
            SystemLog.objects.create(log_type='warning', message='2 donations expiring within 2 hours')

        self.stdout.write(self.style.SUCCESS(
            f'\n✅ COMPLETE!\n'
            f'   📦 {FoodDonation.objects.count()} donations\n'
            f'   🙏 {FoodRequest.objects.count()} requests\n'
            f'   🚴 {Volunteer.objects.count()} volunteers\n'
            f'   👤 {User.objects.count()} total users\n\n'
            f'   🔐 Admin login: admin / admin123456\n'
            f'   🔐 All others: pass123456\n'
            f'   🌐 Dashboard: http://127.0.0.1:8000/\n'
        ))
