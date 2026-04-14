"""
Habit Tracker - Flask Application
A mobile-friendly habit tracking web application
"""

from flask import Flask
from datetime import datetime
import os

# Initialize Flask app
app = Flask(__name__)

# Load configuration
env = os.environ.get('FLASK_ENV', 'development')
from config import config
app.config.from_object(config.get(env, config['default']))

# Override with environment variables if set
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', app.config['SECRET_KEY'])
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', app.config['SQLALCHEMY_DATABASE_URI'])

# Initialize extensions
from models import db, User, Habit, HabitLog

db.init_app(app)

# Register blueprints
from routes.auth_routes import auth_bp
from routes.habit_routes import habit_bp

app.register_blueprint(auth_bp)
app.register_blueprint(habit_bp)

# Template filters
@app.template_filter('format_date')
def format_date(value, format='%b %d'):
    """Format date for display"""
    if value is None:
        return ''
    if isinstance(value, str):
        try:
            value = datetime.strptime(value, '%Y-%m-%d')
        except ValueError:
            return value
    return value.strftime(format)

# Create database tables
with app.app_context():
    db.create_all()
    print("Database tables created successfully!")

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
