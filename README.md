# Pike13 Face Recognition Attendance System

🎯 **Automated attendance system using face recognition for martial arts academies, integrated with Pike13.**

---

## ✨ Features

- ✅ **Real-time Face Recognition** - OpenCV-based face detection and recognition
- ✅ **Pike13 Integration** - Automatic attendance sync with Pike13 API
- ✅ **Auto Check-in** - Automatic event detection and camera activation
- ✅ **Offline Support** - Local database with cloud sync when online
- ✅ **Duplicate Prevention** - Cooldown period and database validation
- ✅ **Modern UI** - Clean, intuitive Tkinter interface
- ✅ **Multi-event Support** - Handle multiple events per day

---

## 📋 Requirements

- **Python** 3.8 or higher
- **Camera** - Webcam or IP camera
- **Pike13 Account** - With API access token
- **MySQL Database** - Local or remote

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Create `.env` file in project root:

```env
# Pike13 API Configuration
PIKE13_CLIENT_ID=your_client_id_here
PIKE13_ACCESS_TOKEN=your_access_token_here
PIKE13_SUBDOMAIN=your_subdomain

# Database Configuration
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=pike13_attendance

# Camera Configuration (optional)
CAMERA_TYPE=webcam
CAMERA_SOURCE=0
```

### 3. Setup Database

```bash
python auto_setup.py
```

This will:
- Create database and tables
- Sync clients from Pike13
- Verify Pike13 API connection
- Test database connectivity

### 4. Run Application

```bash
python main.py
```

---

## 📂 Project Structure

```
pikeface/
│
├── 📄 main.py                      # Main application entry point
├── 📄 auto_setup.py                # Database setup & initialization
├── 📄 requirements.txt             # Python dependencies
├── 📄 .env                         # Configuration (API keys, DB)
├── 📄 .gitignore                   # Git ignore rules
│
├── 📁 api/                         # Pike13 API Integration
│   ├── pike13_client.py            # Pike13 API client
│   └── app_server.py               # REST API server (optional)
│
├── 📁 config/                      # Configuration Files
│   ├── db_config.py                # Database configuration
│   ├── camera_config.py            # Camera settings
│   └── timezone_config.py          # Timezone configuration
│
├── 📁 core/                        # Core Application Logic
│   ├── face_register.py            # Face registration module
│   ├── face_checkin.py             # Face check-in module
│   └── integration_layer.py        # Pike13 integration layer
│
├── 📁 database/                    # Database Layer
│   ├── mysql_database_pike13.py    # MySQL implementation
│   └── schema.sql                  # Database schema
│
├── 📁 utils/                       # Utility Modules
│   ├── face_detector.py            # Face detection (OpenCV)
│   ├── camera_manager.py           # Camera management
│   └── ui_theme.py                 # UI styling & theme
│
├── 📁 data/                        # Data Storage
│   └── faces/                      # Registered face images
│
├── 📁 logs/                        # Application Logs
│
└── 📁 docs/                        # Documentation
    └── DEPLOYMENT_STRATEGY.md      # Deployment guide
```

---

## 🎮 Usage

### Register New Student Face

1. Click **"Register Face"** button
2. Select student from dropdown (synced from Pike13)
3. Position face in camera view
4. Click **"Capture"** multiple times (5-10 photos recommended)
5. Click **"Train"** to save face recognition model

### Event Check-in

**Automatic Mode (Recommended):**
1. Click **"Event Check-in"**
2. System automatically detects active events
3. Camera starts automatically during event window
4. Student shows face to camera
5. Auto check-in when face is recognized
6. Attendance syncs to Pike13 automatically

**Manual Mode:**
1. Click **"Event Check-in"**
2. Select event from dropdown
3. Click **"Start Camera"**
4. Student shows face to camera
5. Check-in on recognition

---

## ⚙️ Configuration

### Camera Settings

Edit `config/camera_config.py`:

```python
CAMERA_TYPE = 'webcam'      # Options: 'webcam', 'ip_camera'
CAMERA_SOURCE = 0           # Webcam index (0, 1, 2...) or IP URL
```

### Database Settings

Edit `config/db_config.py` or use `.env` file (recommended).

### Timezone Settings

System uses **local timezone** by default. Events are fetched based on your computer's current date/time.

---

## 🔧 Troubleshooting

### Camera Not Working

Check camera configuration in `config/camera_config.py` and ensure camera is not being used by another application.

### Database Connection Failed

Verify database credentials in `.env` file and ensure MySQL server is running.

### Pike13 API Errors

1. Check `PIKE13_ACCESS_TOKEN` in `.env` file
2. Verify `PIKE13_SUBDOMAIN` is correct
3. Ensure API token has required permissions

### Face Recognition Not Working

1. Register faces with good lighting
2. Capture multiple angles (5-10 photos)
3. Ensure face is close to camera (min 150px)
4. Re-train if recognition accuracy is low

---

## 📊 Database Schema

### Tables

- **clients** - Pike13 client/member data
- **events** - Event occurrences from Pike13
- **visits** - Check-in records (local + Pike13 synced)
- **registered_faces** - Face recognition training data

---

## 🔐 Security

- ✅ API keys stored in `.env` (not in git)
- ✅ Face data stored locally
- ✅ Database credentials encrypted
- ✅ HTTPS for Pike13 API calls
- ✅ No sensitive data in logs

---

## 🚀 Deployment

See `docs/DEPLOYMENT_STRATEGY.md` for deployment options:

- **Electron Desktop App** (Recommended for tablets)
- **Progressive Web App (PWA)**
- **Docker Container**
- **Cloud Deployment**

---

## 📝 API Integration

### Pike13 API Calls

1. **Eligibility Check** - Validates if client can check in
2. **Create Visit** - Records attendance in Pike13
3. **Get Events** - Fetches today's event schedule
4. **Get Clients** - Syncs member database

### Check-in Flow

```
Face Detected → Face Recognized → Eligibility Check (Pike13 API)
    ↓
Can Check In? → Create Local Record → Create Pike13 Visit
    ↓
Success → Show Confirmation
```

---

## 📄 License

Proprietary - West Coast Martial Arts Academy

---

**Made with ❤️ for West Coast Martial Arts Academy**

*Version 1.0.0 - October 2025*
