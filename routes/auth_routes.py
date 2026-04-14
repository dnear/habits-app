"""
Authentication Routes for Habit Tracker
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from models import db, User
from functools import wraps

auth_bp = Blueprint('auth', __name__)


def login_required(f):
    """Decorator to require login for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


def get_current_user():
    """Get current logged-in user"""
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None


@auth_bp.route('/')
def index():
    """Redirect to dashboard if logged in, else to login"""
    if 'user_id' in session:
        return redirect(url_for('habit.dashboard'))
    return redirect(url_for('auth.login'))


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if 'user_id' in session:
        return redirect(url_for('habit.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            flash('Please enter both username and password.', 'error')
            return render_template('login.html')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session.permanent = True
            flash(f'Welcome back, {username}!', 'success')
            return redirect(url_for('habit.dashboard'))
        else:
            flash('Invalid username or password.', 'error')
    
    return render_template('login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if 'user_id' in session:
        return redirect(url_for('habit.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        if not username or not password:
            flash('Please fill in all fields.', 'error')
            return render_template('login.html', register=True)
        
        if len(username) < 3:
            flash('Username must be at least 3 characters long.', 'error')
            return render_template('login.html', register=True)
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('login.html', register=True)
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('login.html', register=True)
        
        # Check if username exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists. Please choose another.', 'error')
            return render_template('login.html', register=True)
        
        # Create new user
        try:
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            
            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred. Please try again.', 'error')
    
    return render_template('login.html', register=True)


@auth_bp.route('/logout')
def logout():
    """User logout"""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/toggle-dark-mode', methods=['POST'])
@login_required
def toggle_dark_mode():
    """Toggle dark mode preference"""
    user = get_current_user()
    if user:
        mode = request.form.get('mode', '').strip().lower()
        if mode in {'dark', 'light'}:
            user.dark_mode = mode == 'dark'
        else:
            user.dark_mode = not user.dark_mode

        db.session.commit()
        session['dark_mode'] = user.dark_mode

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': True, 'dark_mode': bool(session.get('dark_mode'))})

    return redirect(request.referrer or url_for('habit.dashboard'))
