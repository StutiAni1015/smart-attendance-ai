from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash
from utils.db import query_db, execute_db
from utils.helpers import login_required
import logging

auth_bp = Blueprint('auth', __name__)
logger = logging.getLogger(__name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'admin_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not email or not password:
            flash('Email and password are required.', 'danger')
            return render_template('login.html')

        admin = query_db(
            "SELECT * FROM admins WHERE email = %s AND is_active = TRUE",
            (email,), one=True
        )

        if admin and check_password_hash(admin['password_hash'], password):
            session.permanent = True
            session['admin_id']    = admin['id']
            session['admin_name']  = admin['name']
            session['admin_email'] = admin['email']
            session['admin_role']  = admin['role']

            execute_db(
                "UPDATE admins SET last_login = NOW() WHERE id = %s",
                (admin['id'],)
            )

            logger.info(f"Admin login: {email}")
            flash(f"Welcome back, {admin['name']}!", 'success')
            return redirect(url_for('dashboard.index'))

        flash('Invalid email or password.', 'danger')
        logger.warning(f"Failed login attempt for: {email}")

    return render_template('login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    name = session.get('admin_name', 'Admin')
    session.clear()
    flash(f'You have been logged out, {name}.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    admin = query_db("SELECT * FROM admins WHERE id = %s", (session['admin_id'],), one=True)

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'update_profile':
            name = request.form.get('name', '').strip()
            if name:
                execute_db("UPDATE admins SET name = %s WHERE id = %s",
                           (name, session['admin_id']))
                session['admin_name'] = name
                flash('Profile updated.', 'success')

        elif action == 'change_password':
            current = request.form.get('current_password', '')
            new_pw  = request.form.get('new_password', '')
            confirm = request.form.get('confirm_password', '')

            if not check_password_hash(admin['password_hash'], current):
                flash('Current password is incorrect.', 'danger')
            elif len(new_pw) < 8:
                flash('New password must be at least 8 characters.', 'danger')
            elif new_pw != confirm:
                flash('Passwords do not match.', 'danger')
            else:
                hashed = generate_password_hash(new_pw)
                execute_db("UPDATE admins SET password_hash = %s WHERE id = %s",
                           (hashed, session['admin_id']))
                flash('Password changed successfully.', 'success')

        return redirect(url_for('auth.profile'))

    return render_template('profile.html', admin=admin)
