# 🌾 Smart Food Donation & Wastage Reduction System
### Feeding India — One Meal at a Time 🇮🇳

**Version**: 3.0 Final | **Framework**: Django 4.2 | **Language**: Python 3

---

## 🚀 Quick Start (5 Commands)

```powershell
# 1. Create virtual environment
py -m venv .venv

# 2. Activate it
.\.venv\Scripts\Activate.ps1

# 3. Install Django
py -m pip install "Django>=4.2,<5.0"

# 4. Setup database + sample data
py manage.py makemigrations smart_food
py manage.py migrate
py manage.py seed_data

# 5. Run server
py manage.py runserver
```

Open → **http://127.0.0.1:8000/**

---

## 🔐 All Login Credentials

| Username | Password | Role |
|----------|----------|------|
| `admin` | `admin123456` | 🔴 Admin |
| `ravi_donor` | `pass123456` | 🔵 Donor |
| `hotel_grand` | `pass123456` | 🔵 Donor |
| `fresh_bakery` | `pass123456` | 🔵 Donor |
| `anbu_ngo` | `pass123456` | 🟢 NGO |
| `care_foundation` | `pass123456` | 🟢 NGO |
| `hope_trust` | `pass123456` | 🟢 NGO |
| `vel_vol` | `pass123456` | 🟠 Volunteer |
| `kumar_vol` | `pass123456` | 🟠 Volunteer |
| `sasi_vol` | `pass123456` | 🟠 Volunteer |
| `meena_vol` | `pass123456` | 🟠 Volunteer |

---

## 🌐 All Pages

| URL | Page | Who Uses It |
|-----|------|-------------|
| `/` | 📊 Live Dashboard | Admin |
| `/donate/` | 🍱 Donate Food | Donors |
| `/request-food/` | 🙏 Request Food | NGOs |
| `/manage/` | 🚚 Manage Distributions | Admin |
| `/ngo/` | 🏢 NGO Portal | NGOs |
| `/volunteers/` | 🚴 Volunteers | Admin |
| `/donations/` | 📦 All Donations | Admin |
| `/requests/` | 📋 All Requests | Admin |
| `/analytics/` | 📈 Analytics | Admin |
| `/map/` | 🗺️ Food Map | Admin |
| `/notifications/` | 🔔 Notifications | All |
| `/admin/` | ⚙️ Admin Panel | Admin |
| `/api/docs/` | 🔌 API Docs | Developers |

---

## 🔌 API Endpoints

```
POST /api/donate/              Create food donation
GET  /api/donations/           List all donations
POST /api/request/             Create food request
GET  /api/requests/            List all requests
POST /api/assign-volunteer/    Assign best volunteer
POST /api/mark-delivered/      Mark delivery complete
GET  /api/volunteer-stats/     Volunteer performance
POST /api/process-queue/       Run priority queue
POST /api/check-urgency/       Flag expiring donations
POST /api/fraud-detection/     Run fraud scan
GET  /api/analytics/           Live system stats
POST /api/add-area/            Add service area
GET  /export/donations/        Download donations CSV
GET  /export/requests/         Download requests CSV
```

---

## 🧠 Smart Algorithms

### Priority Queue Score
```
score = (hunger × 5) + (people × 2) + waiting_hours
hunger: Critical=4, High=3, Medium=2, Low=1
```

### Volunteer Assignment Score
```
score = (1/(active+1)) × 40   (least busy)
      + (1/(distance+1)) × 40  (nearest)
      + (rating/5) × 20        (best rated)
```

### Fraud Detection (4 Rules)
1. Priority score > 80
2. 5+ requests from same area in 1 hour
3. Same person made 3+ requests in 24 hours
4. People count > 100

---

## 📦 Project Structure

```
smart_food_system/
├── manage.py                    Django runner
├── settings.py                  Configuration
├── urls.py                      Root URLs
├── requirements.txt             Dependencies
│
├── smart_food/                  Main app
│   ├── models.py                11 database models
│   ├── views.py                 32 views + APIs
│   ├── urls.py                  29 URL routes
│   ├── admin.py                 11 admin modules (fixed)
│   ├── algorithms.py            6 smart algorithms
│   ├── notifications.py         SMS/WhatsApp/in-app alerts
│   └── management/commands/
│       └── seed_data.py         Sample data loader
│
└── templates/smart_food/        15 HTML templates
    ├── base.html                Sidebar layout
    ├── dashboard.html           Live dashboard
    ├── donate.html              Donation form
    ├── request_food.html        NGO request form
    ├── manage_requests.html     Assign & deliver
    ├── ngo_portal.html          NGO dashboard
    ├── analytics.html           Charts & reports
    ├── volunteers.html          Volunteer stats
    ├── donations_list.html      All donations table
    ├── requests_list.html       All requests table
    ├── map_view.html            Food map
    ├── notifications.html       Alert center
    ├── api_docs.html            API reference
    ├── login.html               Login page
    └── register.html            Registration
```

---

## 📱 Future Upgrades (When Ready)

### Enable SMS/WhatsApp Alerts (Twilio)
1. Sign up at twilio.com (free trial)
2. Get your Account SID, Auth Token, Phone Number
3. Edit `settings.py`:
```python
TWILIO_ACCOUNT_SID = 'your_sid_here'
TWILIO_AUTH_TOKEN = 'your_token_here'
TWILIO_PHONE_NUMBER = '+1234567890'
```
4. Install: `py -m pip install twilio`

### Enable Google Maps
1. Get API key from console.cloud.google.com
2. Edit `settings.py`:
```python
GOOGLE_MAPS_API_KEY = 'your_key_here'
```

### Deploy Online Free (Railway/Render)
1. Push to GitHub
2. Connect to railway.app or render.com
3. Add environment variables
4. Deploy! NGOs worldwide can use it.

---

## ❤️ Our Mission

> Every day, tonnes of food goes to waste while millions sleep hungry.
> This system bridges that gap — connecting surplus food with people in need,
> powered by intelligent algorithms and the spirit of community service.

**Together we can eliminate hunger in India. 🌾**
