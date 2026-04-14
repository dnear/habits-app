"""
Database Models for Habit Tracker
"""

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta

db = SQLAlchemy()

class User(db.Model):
    """User model for authentication"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    dark_mode = db.Column(db.Boolean, default=False)
    
    # Relationships
    habits = db.relationship('Habit', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Hash and set password"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verify password"""
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'


class Habit(db.Model):
    """Habit model for storing user habits"""
    __tablename__ = 'habits'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    habit_type = db.Column(db.String(20), nullable=False, default='checkbox')  # checkbox, numeric, duration, liter
    target = db.Column(db.Float, nullable=True)  # Target value for numeric/duration habits
    duration_unit = db.Column(db.String(20), nullable=True)  # minutes, hours, days
    target_value = db.Column(db.Float, nullable=True)  # Raw target value for duration habits
    unit = db.Column(db.String(20), nullable=True)  # Optional unit label for numeric-like habits (e.g., L)
    category = db.Column(db.String(50), default='General')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    logs = db.relationship('HabitLog', backref='habit', lazy=True, cascade='all, delete-orphan',
                          order_by='desc(HabitLog.date)')

    DURATION_MULTIPLIERS = {
        'minutes': 1,
        'hours': 60,
        'days': 1440,
    }
    
    def get_today_log(self):
        """Get or create today's log entry"""
        today = date.today()
        log = HabitLog.query.filter_by(habit_id=self.id, date=today).first()
        if not log:
            log = HabitLog(habit_id=self.id, date=today, value=0)
            db.session.add(log)
            db.session.commit()
        return log

    @classmethod
    def convert_to_minutes(cls, value, unit):
        """Convert a duration value into minutes."""
        unit = (unit or 'minutes').lower()
        multiplier = cls.DURATION_MULTIPLIERS.get(unit)
        if multiplier is None:
            raise ValueError('Invalid duration unit.')
        return float(value) * multiplier

    def get_target_in_minutes(self):
        """Get normalized target in minutes for duration habits."""
        if self.habit_type != 'duration':
            return None

        if self.target_value is not None and self.target_value > 0:
            return self.convert_to_minutes(self.target_value, self.duration_unit)

        # Backward compatibility for older duration habits that may only use `target`
        return self.target if self.target and self.target > 0 else None

    def get_log_display_value(self, log):
        """Get log value converted to the habit display unit."""
        if not log:
            return 0.0

        if self.habit_type == 'duration':
            unit = (self.duration_unit or 'minutes').lower()
            multiplier = self.DURATION_MULTIPLIERS.get(unit, 1)
            return float(log.value or 0) / multiplier

        return float(log.value or 0)

    def get_display_unit_label(self):
        """Get display unit label for UI."""
        if self.habit_type == 'duration':
            return self.duration_unit or 'minutes'

        if self.habit_type == 'liter':
            return 'L'

        return self.unit

    def get_progress_percentage(self, log=None):
        """Get progress percentage for a specific log or today's log."""
        if log is None:
            log = self.get_today_log()

        if self.habit_type == 'checkbox':
            return 100.0 if bool(log.value) else 0.0

        if self.habit_type == 'duration':
            target_minutes = self.get_target_in_minutes()
            if target_minutes and target_minutes > 0:
                return min((float(log.value or 0) / target_minutes) * 100, 100)
            return 100.0 if float(log.value or 0) > 0 else 0.0

        if self.target and self.target > 0:
            return min((float(log.value or 0) / self.target) * 100, 100)

        return 100.0 if float(log.value or 0) > 0 else 0.0

    def is_completed_today(self):
        """Check if today's habit log is completed."""
        return self._is_log_completed(self.get_today_log())
    
    def get_log_for_date(self, check_date):
        """Get log for a specific date"""
        if isinstance(check_date, datetime):
            check_date = check_date.date()
        return HabitLog.query.filter_by(habit_id=self.id, date=check_date).first()
    
    def calculate_current_streak(self):
        """Calculate current consecutive days streak"""
        streak = 0
        check_date = date.today()
        
        while True:
            log = self.get_log_for_date(check_date)
            if log and self._is_log_completed(log):
                streak += 1
                check_date -= timedelta(days=1)
            else:
                break
        
        return streak
    
    def calculate_longest_streak(self):
        """Calculate longest streak ever achieved"""
        logs = HabitLog.query.filter_by(habit_id=self.id).order_by(HabitLog.date).all()
        
        if not logs:
            return 0
        
        longest_streak = 0
        current_streak = 0
        prev_date = None
        
        for log in logs:
            if self._is_log_completed(log):
                if prev_date and (log.date - prev_date).days == 1:
                    current_streak += 1
                else:
                    current_streak = 1
                longest_streak = max(longest_streak, current_streak)
                prev_date = log.date
            else:
                current_streak = 0
                prev_date = None
        
        return longest_streak
    
    def _is_log_completed(self, log):
        """Check if a log entry is considered completed"""
        if self.habit_type == 'checkbox':
            return bool(log.value)

        if self.habit_type == 'duration':
            target_minutes = self.get_target_in_minutes()
            if target_minutes:
                return float(log.value or 0) >= target_minutes
            return float(log.value or 0) > 0

        if self.target:
            return log.value >= self.target

        return log.value > 0
    
    def get_completion_rate(self, days=7):
        """Get completion rate for the last N days"""
        end_date = date.today()
        start_date = end_date - timedelta(days=days-1)
        
        completed = 0
        total = 0
        
        current = start_date
        while current <= end_date:
            log = self.get_log_for_date(current)
            if log:
                total += 1
                if self._is_log_completed(log):
                    completed += 1
            current += timedelta(days=1)
        
        return (completed / total * 100) if total > 0 else 0
    
    def get_weekly_data(self):
        """Get daily completion data for the last 7 days"""
        data = []
        labels = []
        
        for i in range(6, -1, -1):
            check_date = date.today() - timedelta(days=i)
            log = self.get_log_for_date(check_date)
            
            labels.append(check_date.strftime('%a'))
            
            if log:
                if self.habit_type == 'checkbox':
                    data.append(1 if log.value else 0)
                elif self.target:
                    data.append(min(log.value / self.target, 1) * 100)
                else:
                    data.append(log.value)
            else:
                data.append(0)
        
        return {'labels': labels, 'data': data}
    
    def __repr__(self):
        return f'<Habit {self.name}>'


class HabitLog(db.Model):
    """Daily log entries for habits"""
    __tablename__ = 'habit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    habit_id = db.Column(db.Integer, db.ForeignKey('habits.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    value = db.Column(db.Float, default=0)  # 0/1 for checkbox, number for numeric/duration/liter
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('habit_id', 'date', name='unique_habit_date'),)
    
    def __repr__(self):
        return f'<HabitLog {self.habit_id} - {self.date}>'
