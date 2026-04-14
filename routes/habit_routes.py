"""
Habit Routes for Habit Tracker
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from models import db, Habit, HabitLog, User
from routes.auth_routes import login_required, get_current_user
from datetime import datetime, date, timedelta

habit_bp = Blueprint('habit', __name__)

ALLOWED_HABIT_TYPES = {'checkbox', 'numeric', 'duration', 'liter'}
ALLOWED_DURATION_UNITS = {'minutes', 'hours', 'days'}


def _safe_float(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _format_number(value):
    if value is None:
        return '0'
    value = float(value)
    return str(int(value)) if value.is_integer() else f"{value:.2f}".rstrip('0').rstrip('.')


def _build_habit_form_data(habit=None, form_data=None):
    source = form_data or {}
    is_edit = habit is not None

    habit_type = source.get('type') or (habit.habit_type if is_edit else 'checkbox')

    if habit_type == 'duration':
        target_value = source.get('target_value')
        if target_value is None and is_edit and habit.target_value is not None:
            target_value = _format_number(habit.target_value)
    elif habit_type == 'liter':
        target_value = source.get('target_value')
        if target_value is None and is_edit and habit.target is not None:
            target_value = _format_number(habit.target)
    else:
        target_value = source.get('target')
        if target_value is None and is_edit and habit.target is not None:
            target_value = _format_number(habit.target)

    duration_unit = source.get('duration_unit')
    if duration_unit is None:
        duration_unit = habit.duration_unit if is_edit and habit.duration_unit else 'minutes'

    return {
        'name': source.get('name', habit.name if is_edit else ''),
        'type': habit_type,
        'target': source.get('target', _format_number(habit.target) if is_edit and habit.target else ''),
        'target_value': target_value if target_value is not None else '',
        'duration_unit': duration_unit,
        'category': source.get('category', habit.category if is_edit else ''),
        'is_active': source.get('is_active', 'on' if not is_edit or habit.is_active else ''),
    }


@habit_bp.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard showing today's habits"""
    user = get_current_user()
    
    # Get all active habits for user
    habits = Habit.query.filter_by(user_id=user.id, is_active=True).order_by(Habit.created_at.desc()).all()
    
    today = date.today()
    habit_cards = []
    longest_streak = 0
    
    # Precompute habit metrics and today's state in backend
    for habit in habits:
        log = habit.get_today_log()

        habit.current_streak = habit.calculate_current_streak()
        habit.longest_streak = habit.calculate_longest_streak()
        habit.is_completed_today = habit._is_log_completed(log)

        longest_streak = max(longest_streak, habit.longest_streak)

        target_for_display = None
        value_for_display = habit.get_log_display_value(log)
        unit_label = None
        if habit.habit_type == 'duration':
            target_for_display = habit.target_value
            unit_label = habit.duration_unit or 'minutes'
        elif habit.habit_type == 'liter':
            target_for_display = habit.target
            unit_label = 'L'
        elif habit.habit_type == 'numeric':
            target_for_display = habit.target

        progress_percentage = habit.get_progress_percentage(log)
        progress_text = None
        if habit.habit_type in {'numeric', 'duration', 'liter'} and target_for_display:
            if habit.habit_type == 'duration':
                progress_text = f"{_format_number(value_for_display)} / {_format_number(target_for_display)} {unit_label}"
            elif habit.habit_type == 'liter':
                progress_text = f"{_format_number(value_for_display)} / {_format_number(target_for_display)} L"
            else:
                progress_text = f"{_format_number(value_for_display)} / {_format_number(target_for_display)}"

        habit_cards.append({
            'habit': habit,
            'log': log,
            'current_streak': habit.current_streak,
            'is_completed': habit.is_completed_today,
            'value_display': _format_number(value_for_display),
            'target_display': _format_number(target_for_display) if target_for_display is not None else None,
            'unit_label': unit_label,
            'progress_percentage': round(progress_percentage, 1),
            'progress_text': progress_text,
            'input_step': '0.1' if habit.habit_type in {'numeric', 'duration', 'liter'} else '1',
        })
    
    # Calculate stats
    total_habits = len(habits)
    completed_today = sum(1 for card in habit_cards if card['is_completed'])
    completion_rate = (completed_today / total_habits * 100) if total_habits > 0 else 0
    
    # Get categories for filter
    categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
    categories = [cat[0] for cat in categories]
    
    return render_template('dashboard.html',
                         habits=habits,
                         habit_cards=habit_cards,
                         longest_streak=longest_streak,
                         total_habits=total_habits,
                         completed_today=completed_today,
                         completion_rate=round(completion_rate, 1),
                         categories=categories,
                         today=today,
                         today_weekday=today.strftime('%A'),
                         today_display=today.strftime('%B %d, %Y'))


@habit_bp.route('/habit/toggle/<int:habit_id>', methods=['POST'])
@login_required
def toggle_habit(habit_id):
    """Toggle habit completion for checkbox type"""
    user = get_current_user()
    habit = Habit.query.filter_by(id=habit_id, user_id=user.id).first_or_404()
    
    log = habit.get_today_log()
    log.value = 1 if log.value == 0 else 0
    log.updated_at = datetime.utcnow()
    db.session.commit()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({
            'success': True,
            'completed': bool(log.value),
            'streak': habit.calculate_current_streak()
        })
    
    flash('Habit updated!', 'success')
    return redirect(url_for('habit.dashboard'))


@habit_bp.route('/habit/update-value/<int:habit_id>', methods=['POST'])
@login_required
def update_habit_value(habit_id):
    """Update habit value for numeric/duration/liter types"""
    user = get_current_user()
    habit = Habit.query.filter_by(id=habit_id, user_id=user.id).first_or_404()
    
    if habit.habit_type == 'checkbox':
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'error': 'Checkbox habit does not accept numeric values.'}), 400
        flash('Invalid update type for checkbox habit.', 'error')
        return redirect(url_for('habit.dashboard'))

    try:
        raw_value = _safe_float(request.form.get('value'))
        if raw_value is None:
            raise ValueError('Invalid value.')
        if raw_value < 0:
            raise ValueError('Value must be zero or greater.')

        value_in_storage = raw_value
        if habit.habit_type == 'duration':
            value_in_storage = Habit.convert_to_minutes(raw_value, habit.duration_unit or 'minutes')

        log = habit.get_today_log()
        log.value = value_in_storage
        log.updated_at = datetime.utcnow()
        db.session.commit()

        display_value = habit.get_log_display_value(log)
        target_met = habit._is_log_completed(log)
        if habit.habit_type == 'duration':
            target_display = habit.target_value
        else:
            target_display = habit.target

        progress_text = None
        if target_display:
            if habit.habit_type == 'duration':
                progress_text = f"{_format_number(display_value)} / {_format_number(target_display)} {habit.duration_unit or 'minutes'}"
            elif habit.habit_type == 'liter':
                progress_text = f"{_format_number(display_value)} / {_format_number(target_display)} L"
            else:
                progress_text = f"{_format_number(display_value)} / {_format_number(target_display)}"
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({
                'success': True,
                'value': _format_number(display_value),
                'streak': habit.calculate_current_streak(),
                'target_met': target_met,
                'progress_percentage': round(habit.get_progress_percentage(log), 1),
                'progress_text': progress_text,
            })
        
        flash('Progress updated!', 'success')
    except ValueError:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': False, 'error': 'Invalid value'}), 400
        flash('Invalid value entered.', 'error')
    
    return redirect(url_for('habit.dashboard'))


@habit_bp.route('/habit/add-duration/<int:habit_id>', methods=['POST'])
@login_required
def add_duration_session(habit_id):
    """Add a tracked duration session (in minutes) to today's duration log."""
    user = get_current_user()
    habit = Habit.query.filter_by(id=habit_id, user_id=user.id).first_or_404()

    if habit.habit_type != 'duration':
        return jsonify({'success': False, 'error': 'Only duration habits support timer tracking.'}), 400

    raw_minutes = _safe_float(request.form.get('duration_minutes'))
    if raw_minutes is None or raw_minutes < 0:
        return jsonify({'success': False, 'error': 'Invalid duration value.'}), 400

    try:
        log = habit.get_today_log()
        log.value = float(log.value or 0) + raw_minutes
        log.updated_at = datetime.utcnow()
        db.session.commit()

        display_value = habit.get_log_display_value(log)
        target_display = habit.target_value
        progress_text = None
        if target_display:
            progress_text = f"{_format_number(display_value)} / {_format_number(target_display)} {habit.duration_unit or 'minutes'}"

        return jsonify({
            'success': True,
            'value': _format_number(display_value),
            'value_minutes': round(float(log.value or 0), 2),
            'streak': habit.calculate_current_streak(),
            'target_met': habit._is_log_completed(log),
            'progress_percentage': round(habit.get_progress_percentage(log), 1),
            'progress_text': progress_text,
        })
    except Exception:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Failed to save duration session.'}), 500


@habit_bp.route('/add-habit', methods=['GET', 'POST'])
@login_required
def add_habit():
    """Add new habit"""
    user = get_current_user()

    def _render_add_habit(form_values=None):
        categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
        categories = [cat[0] for cat in categories]
        form_data = _build_habit_form_data(form_data=form_values) or {}
        return render_template(
            'add_habit.html',
            categories=categories,
            form_data=form_data
        )
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        habit_type = request.form.get('type', 'checkbox')
        target = request.form.get('target', '').strip()
        target_value_input = request.form.get('target_value', '').strip()
        duration_unit = request.form.get('duration_unit', 'minutes').strip().lower()
        category = request.form.get('category', 'General').strip()

        form_data = request.form.to_dict()
        
        # Validation
        if not name:
            flash('Please enter a habit name.', 'error')
            return _render_add_habit(form_data)
        
        if len(name) > 100:
            flash('Habit name is too long (max 100 characters).', 'error')
            return _render_add_habit(form_data)

        if habit_type not in ALLOWED_HABIT_TYPES:
            flash('Invalid habit type selected.', 'error')
            return _render_add_habit(form_data)

        numeric_target = None
        duration_target_value = None
        duration_target_minutes = None
        liter_target = None

        if habit_type == 'numeric' and target:
            numeric_target = _safe_float(target)
            if numeric_target is None or numeric_target <= 0:
                flash('Numeric target must be greater than 0.', 'error')
                return _render_add_habit(form_data)

        if habit_type == 'duration':
            if duration_unit not in ALLOWED_DURATION_UNITS:
                flash('Invalid duration unit selected.', 'error')
                return _render_add_habit(form_data)

            duration_target_value = _safe_float(target_value_input)
            if duration_target_value is None or duration_target_value <= 0:
                flash('Duration target must be greater than 0.', 'error')
                return _render_add_habit(form_data)

            duration_target_minutes = Habit.convert_to_minutes(duration_target_value, duration_unit)

        if habit_type == 'liter':
            liter_target = _safe_float(target_value_input)
            if liter_target is None or liter_target <= 0:
                flash('Liter target must be greater than 0.', 'error')
                return _render_add_habit(form_data)
        
        # Create habit
        try:
            habit = Habit(
                user_id=user.id,
                name=name,
                habit_type=habit_type,
                target=(
                    duration_target_minutes
                    if habit_type == 'duration'
                    else liter_target if habit_type == 'liter' else numeric_target
                ),
                target_value=duration_target_value if habit_type == 'duration' else None,
                duration_unit=duration_unit if habit_type == 'duration' else None,
                unit='L' if habit_type == 'liter' else None,
                category=category if category else 'General'
            )
            db.session.add(habit)
            db.session.commit()
            
            # Create today's log
            habit.get_today_log()
            
            flash('Habit created successfully!', 'success')
            return redirect(url_for('habit.dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred. Please try again.', 'error')
            return _render_add_habit(form_data)

    return _render_add_habit()


@habit_bp.route('/edit-habit/<int:habit_id>', methods=['GET', 'POST'])
@login_required
def edit_habit(habit_id):
    """Edit existing habit"""
    user = get_current_user()
    habit = Habit.query.filter_by(id=habit_id, user_id=user.id).first_or_404()
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        habit_type = request.form.get('type', 'checkbox')
        target = request.form.get('target', '').strip()
        target_value_input = request.form.get('target_value', '').strip()
        duration_unit = request.form.get('duration_unit', 'minutes').strip().lower()
        category = request.form.get('category', 'General').strip()
        is_active = request.form.get('is_active') == 'on'
        form_data = request.form.to_dict()
        
        # Validation
        if not name:
            flash('Please enter a habit name.', 'error')
            categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
            categories = [cat[0] for cat in categories]
            return render_template('add_habit.html', habit=habit, edit=True, categories=categories, form_data=_build_habit_form_data(habit=habit, form_data=form_data))

        if habit_type not in ALLOWED_HABIT_TYPES:
            flash('Invalid habit type selected.', 'error')
            categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
            categories = [cat[0] for cat in categories]
            return render_template('add_habit.html', habit=habit, edit=True, categories=categories, form_data=_build_habit_form_data(habit=habit, form_data=form_data))

        numeric_target = None
        duration_target_value = None
        duration_target_minutes = None
        liter_target = None

        if habit_type == 'numeric' and target:
            numeric_target = _safe_float(target)
            if numeric_target is None or numeric_target <= 0:
                flash('Numeric target must be greater than 0.', 'error')
                categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
                categories = [cat[0] for cat in categories]
                return render_template('add_habit.html', habit=habit, edit=True, categories=categories, form_data=_build_habit_form_data(habit=habit, form_data=form_data))

        if habit_type == 'duration':
            if duration_unit not in ALLOWED_DURATION_UNITS:
                flash('Invalid duration unit selected.', 'error')
                categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
                categories = [cat[0] for cat in categories]
                return render_template('add_habit.html', habit=habit, edit=True, categories=categories, form_data=_build_habit_form_data(habit=habit, form_data=form_data))

            duration_target_value = _safe_float(target_value_input)
            if duration_target_value is None or duration_target_value <= 0:
                flash('Duration target must be greater than 0.', 'error')
                categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
                categories = [cat[0] for cat in categories]
                return render_template('add_habit.html', habit=habit, edit=True, categories=categories, form_data=_build_habit_form_data(habit=habit, form_data=form_data))

            duration_target_minutes = Habit.convert_to_minutes(duration_target_value, duration_unit)

        if habit_type == 'liter':
            liter_target = _safe_float(target_value_input)
            if liter_target is None or liter_target <= 0:
                flash('Liter target must be greater than 0.', 'error')
                categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
                categories = [cat[0] for cat in categories]
                return render_template('add_habit.html', habit=habit, edit=True, categories=categories, form_data=_build_habit_form_data(habit=habit, form_data=form_data))
        
        # Update habit
        try:
            habit.name = name
            habit.habit_type = habit_type
            habit.target = (
                duration_target_minutes
                if habit_type == 'duration'
                else liter_target if habit_type == 'liter' else numeric_target
            )
            habit.target_value = duration_target_value if habit_type == 'duration' else None
            habit.duration_unit = duration_unit if habit_type == 'duration' else None
            habit.unit = 'L' if habit_type == 'liter' else None
            habit.category = category if category else 'General'
            habit.is_active = is_active
            db.session.commit()
            
            flash('Habit updated successfully!', 'success')
            return redirect(url_for('habit.dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred. Please try again.', 'error')
    
    # Get existing categories for dropdown
    categories = db.session.query(Habit.category).filter_by(user_id=user.id).distinct().all()
    categories = [cat[0] for cat in categories]
    
    return render_template('add_habit.html', habit=habit, edit=True, categories=categories, form_data=_build_habit_form_data(habit=habit))


@habit_bp.route('/delete-habit/<int:habit_id>', methods=['POST'])
@login_required
def delete_habit(habit_id):
    """Delete habit"""
    user = get_current_user()
    habit = Habit.query.filter_by(id=habit_id, user_id=user.id).first_or_404()
    
    try:
        db.session.delete(habit)
        db.session.commit()
        flash('Habit deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred. Please try again.', 'error')
    
    return redirect(url_for('habit.dashboard'))


@habit_bp.route('/stats')
@login_required
def stats():
    """Statistics page"""
    user = get_current_user()
    
    habits = Habit.query.filter_by(user_id=user.id, is_active=True).all()
    
    # Overall stats
    total_habits = len(habits)
    total_logs = 0
    total_completed = 0
    
    # Weekly stats
    week_start = date.today() - timedelta(days=6)
    week_logs = 0
    week_completed = 0
    
    # Monthly stats
    month_start = date.today() - timedelta(days=29)
    month_logs = 0
    month_completed = 0
    
    # Per-habit stats for charts
    habit_stats = []
    
    for habit in habits:
        logs = HabitLog.query.filter_by(habit_id=habit.id).all()
        habit_total = len(logs)
        habit_completed = sum(1 for log in logs if habit._is_log_completed(log))
        
        total_logs += habit_total
        total_completed += habit_completed
        
        # Weekly
        week_habit_logs = [log for log in logs if log.date >= week_start]
        week_logs += len(week_habit_logs)
        week_completed += sum(1 for log in week_habit_logs if habit._is_log_completed(log))
        
        # Monthly
        month_habit_logs = [log for log in logs if log.date >= month_start]
        month_logs += len(month_habit_logs)
        month_completed += sum(1 for log in month_habit_logs if habit._is_log_completed(log))
        
        # Chart data
        weekly_data = habit.get_weekly_data()
        
        habit_stats.append({
            'habit': habit,
            'current_streak': habit.calculate_current_streak(),
            'longest_streak': habit.calculate_longest_streak(),
            'completion_rate': habit.get_completion_rate(7),
            'total_completed': habit_completed,
            'weekly_data': weekly_data
        })
    
    # Calculate overall rates
    overall_rate = (total_completed / total_logs * 100) if total_logs > 0 else 0
    weekly_rate = (week_completed / week_logs * 100) if week_logs > 0 else 0
    monthly_rate = (month_completed / month_logs * 100) if month_logs > 0 else 0
    
    # Prepare combined chart data
    combined_labels = habit_stats[0]['weekly_data']['labels'] if habit_stats else []
    combined_data = []
    
    if habit_stats:
        for i in range(7):
            day_total = sum(stat['weekly_data']['data'][i] for stat in habit_stats)
            combined_data.append(round(day_total / len(habit_stats), 1))
    
    return render_template('stats.html',
                         habits=habits,
                         habit_stats=habit_stats,
                         total_habits=total_habits,
                         overall_rate=round(overall_rate, 1),
                         weekly_rate=round(weekly_rate, 1),
                         monthly_rate=round(monthly_rate, 1),
                         total_completed=total_completed,
                         combined_labels=combined_labels,
                         combined_data=combined_data)


@habit_bp.route('/api/habit/<int:habit_id>/history')
@login_required
def habit_history(habit_id):
    """Get habit history for calendar view"""
    user = get_current_user()
    habit = Habit.query.filter_by(id=habit_id, user_id=user.id).first_or_404()
    
    logs = HabitLog.query.filter_by(habit_id=habit.id).order_by(HabitLog.date.desc()).limit(30).all()
    
    history = []
    for log in logs:
        history.append({
            'date': log.date.isoformat(),
            'value': log.value,
            'completed': habit._is_log_completed(log)
        })
    
    return jsonify({'history': history})
