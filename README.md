# Habit Tracker

A modern, mobile-friendly habit tracking web application built with Flask.

![Habit Tracker](https://img.shields.io/badge/Flask-3.0.0-blue)
![Python](https://img.shields.io/badge/Python-3.8+-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

## Features

- **User Authentication**: Secure login and registration with password hashing
- **Habit Management**: Add, edit, delete habits with different tracking types
- **Daily Tracking**: Mark habits as complete or log numeric values
- **Streak System**: Automatic streak calculation (current and longest)
- **Statistics**: Weekly and monthly progress with Chart.js visualizations
- **Mobile-First Design**: Optimized for mobile browsers with bottom navigation
- **Dark Mode**: Toggle between light and dark themes
- **Categories**: Organize habits by categories
- **Responsive UI**: Clean, modern interface with Tailwind CSS

## Tech Stack

- **Backend**: Flask (Python)
- **Database**: SQLite with SQLAlchemy ORM
- **Frontend**: HTML + Tailwind CSS + Alpine.js
- **Charts**: Chart.js
- **Authentication**: Session-based with Werkzeug security

## Project Structure

```
habit-tracker/
├── app.py                 # Main Flask application
├── models.py              # Database models (User, Habit, HabitLog)
├── requirements.txt       # Python dependencies
├── routes/
│   ├── __init__.py
│   ├── auth_routes.py     # Authentication routes
│   └── habit_routes.py    # Habit management routes
├── templates/
│   ├── base.html          # Base template
│   ├── dashboard.html     # Main dashboard
│   ├── add_habit.html     # Add/Edit habit form
│   ├── stats.html         # Statistics page
│   └── login.html         # Login/Register page
├── static/
│   ├── css/
│   └── js/
└── database.db            # SQLite database (auto-created)
```

## Installation

### 1. Clone or Download

```bash
cd habit-tracker
```

### 2. Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate  # On Linux/Mac
# or
venv\Scripts\activate  # On Windows
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Application

#### Development Mode

```bash
python app.py
```

The app will be available at `http://localhost:5000`

#### Production Mode (with Gunicorn)

```bash
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

## Deployment on Linux Server (Armbian)

### 1. Install Python and pip

```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv -y
```

### 2. Create App Directory

```bash
sudo mkdir -p /var/www/habit-tracker
sudo chown $USER:$USER /var/www/habit-tracker
cd /var/www/habit-tracker
```

### 3. Upload Project Files

Copy all project files to `/var/www/habit-tracker/`

### 4. Setup Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 5. Create Systemd Service

Create `/etc/systemd/system/habit-tracker.service`:

```ini
[Unit]
Description=Habit Tracker Flask App
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/habit-tracker
Environment="PATH=/var/www/habit-tracker/venv/bin"
Environment="SECRET_KEY=your-secret-key-here-change-this"
ExecStart=/var/www/habit-tracker/venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

### 6. Start the Service

```bash
sudo systemctl daemon-reload
sudo systemctl enable habit-tracker
sudo systemctl start habit-tracker
sudo systemctl status habit-tracker
```

### 7. Configure Nginx (Optional, for reverse proxy)

Create `/etc/nginx/sites-available/habit-tracker`:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static {
        alias /var/www/habit-tracker/static;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

Enable the site:

```bash
sudo ln -s /etc/nginx/sites-available/habit-tracker /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Flask secret key | `dev-secret-key-change-in-production` |
| `DATABASE_URL` | Database connection string | `sqlite:///database.db` |

## Habit Types

1. **Simple (Checkbox)**: Yes/No habits - just mark as done
2. **Numeric**: Track countable habits (glasses of water, pages read, etc.)
3. **Duration**: Track time-based habits in minutes (meditation, exercise, etc.)

## Mobile Features

- Bottom navigation bar for easy thumb access
- Large tap-friendly buttons
- Smooth animations and haptic feedback
- PWA-ready (can be added to home screen)
- Responsive cards and forms

## API Endpoints

### Authentication
- `GET/POST /login` - User login
- `GET/POST /register` - User registration
- `GET /logout` - User logout
- `POST /toggle-dark-mode` - Toggle dark mode preference

### Habits
- `GET /dashboard` - Main dashboard
- `GET /add-habit` - Add habit form
- `POST /add-habit` - Create new habit
- `GET /edit-habit/<id>` - Edit habit form
- `POST /edit-habit/<id>` - Update habit
- `POST /delete-habit/<id>` - Delete habit
- `POST /habit/toggle/<id>` - Toggle checkbox habit
- `POST /habit/update-value/<id>` - Update numeric habit value
- `GET /stats` - Statistics page
- `GET /api/habit/<id>/history` - Get habit history (JSON)

## Security Features

- Password hashing with Werkzeug
- Session-based authentication
- CSRF protection via Flask sessions
- SQL injection protection via SQLAlchemy ORM
- XSS protection via template escaping

## Customization

### Changing Colors

Edit the Tailwind config in `templates/base.html`:

```javascript
tailwind.config = {
    theme: {
        extend: {
            colors: {
                primary: {
                    500: '#your-color',
                    600: '#your-dark-color',
                }
            }
        }
    }
}
```

### Adding New Habit Types

1. Update the `habit_type` choices in `models.py`
2. Add UI handling in `templates/dashboard.html`
3. Update validation in `routes/habit_routes.py`

## Troubleshooting

### Database Issues

If you encounter database errors:

```bash
# Delete and recreate database
rm database.db
python -c "from app import app; from models import db; app.app_context().push(); db.create_all()"
```

### Permission Issues

```bash
# Fix permissions
sudo chown -R www-data:www-data /var/www/habit-tracker
sudo chmod -R 755 /var/www/habit-tracker
```

### Port Already in Use

```bash
# Find and kill process using port 5000
sudo lsof -ti:5000 | xargs kill -9
```

## License

MIT License - feel free to use and modify!

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## Support

For issues or questions, please open a GitHub issue or contact the maintainer.
