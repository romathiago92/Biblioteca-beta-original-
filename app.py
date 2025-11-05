# app.py
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectMultipleField
from wtforms.validators import DataRequired, Email, EqualTo
from werkzeug.security import generate_password_hash, check_password_hash
from database import init_db, get_db_connection
import os
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from functools import wraps
import requests

app = Flask(__name__)
app.secret_key = os.urandom(24).hex()

try:
    init_db()
except Exception as e:
    print(f"Error DB: {e}")

# ==================== DECORADORES ====================
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Debes iniciar sesión.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'role' not in session or session['role'] != 'admin':
            flash('Acceso solo para admins.', 'error')
            return redirect(url_for('catalog'))
        return f(*args, **kwargs)
    return decorated

# ==================== FORMULARIOS ====================
class RegisterForm(FlaskForm):
    username = StringField('Usuario', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Contraseña', validators=[DataRequired()])
    confirm_password = PasswordField('Confirmar', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Registrarse')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Contraseña', validators=[DataRequired()])
    submit = SubmitField('Iniciar Sesión')

class BookForm(FlaskForm):
    title = StringField('Título', validators=[DataRequired()])
    author = StringField('Autor', validators=[DataRequired()])
    isbn = StringField('ISBN (Opcional)')
    genres = SelectMultipleField('Géneros', coerce=int, validators=[DataRequired()], choices=[])
    submit = SubmitField('Agregar Libro')

# ==================== AUTO-GÉNEROS ====================
def auto_detect_genres(title, author, desc=""):
    text = f"{title} {author} {desc}".lower()
    keywords = {
        1: ['fantasy', 'dragon'], 2: ['sci-fi', 'space'], 3: ['romance', 'love'],
        7: ['classic', 'shakespeare'], 11: ['fiction', 'novel'], 33: ['dystopia']
    }
    detected = []
    for gid, kws in keywords.items():
        if any(kw in text for kw in kws):
            detected.append(gid)
    return detected[:5] or [11, 7]

# ==================== ESTADÍSTICAS ====================
def get_dashboard_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users"); total_users = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM books"); total_books = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM reservations WHERE status = 'returned'"); total_returns = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM reservations WHERE status = 'reserved'"); active_reservations = cursor.fetchone()[0]
    conn.close()
    return {'users': total_users, 'books': total_books, 'returns': total_returns, 'reservations': active_reservations}

# ==================== GRÁFICO ====================
def generate_returns_graph():
    conn = get_db_connection()
    cursor = conn.cursor()
    today = datetime.now().date()
    start = today - timedelta(days=30)
    cursor.execute("""
        SELECT DATE(return_date) as return_date, COUNT(*) as count
        FROM reservations WHERE return_date >= ? AND status = 'returned'
        GROUP BY DATE(return_date) ORDER BY return_date
    """, (start,))
    data = cursor.fetchall()
    conn.close()

    all_dates = [today - timedelta(days=i) for i in range(30)]
    date_counts = {d.strftime('%Y-%m-%d'): 0 for d in all_dates}
    for row in data:
        date_counts[row['return_date']] = row['count']

    dates = sorted(date_counts.keys())
    counts = [date_counts[d] for d in dates]
    max_count = max(counts) if counts else 0
    y_max = max(5, int(max_count * 1.1))

    graph_dir = 'static/graphs'
    os.makedirs(graph_dir, exist_ok=True)
    plt.figure(figsize=(14, 7))
    bars = plt.bar(range(len(dates)), counts, color='skyblue', alpha=0.8)
    plt.ylim(0, y_max)
    plt.title(f'Devoluciones - Últimos 30 Días', fontsize=16, pad=20)
    plt.xlabel('Día')
    plt.ylabel('Libros Devueltos')
    plt.xticks(range(0, 31, 5), [f'{i+1}' for i in range(0, 31, 5)])
    plt.grid(axis='y', alpha=0.3)
    for i, bar in enumerate(bars):
        if counts[i] > 0:
            plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1, str(counts[i]), ha='center', fontweight='bold')
    plt.tight_layout()
    graph_path = os.path.join(graph_dir, 'returns.png')
    try:
        plt.savefig(graph_path, bbox_inches='tight', dpi=150, facecolor='white')
        plt.close()
        return f"/{graph_path}"
    except:
        plt.close()
        return None

# ==================== RUTAS ====================
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password, email, role) VALUES (?, ?, ?, 'user')",
                          (form.username.data, generate_password_hash(form.password.data), form.email.data))
            conn.commit()
            flash('¡Registro exitoso!', 'success')
            return redirect(url_for('login'))
        except:
            flash('Email o usuario ya existe.', 'error')
        finally:
            conn.close()
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (form.email.data,))
        user = cursor.fetchone()
        conn.close()
        if user and check_password_hash(user['password'], form.password.data):
            session['user_id'] = user['id']
            session['role'] = user['role']
            flash('¡Bienvenido!', 'success')
            return redirect(url_for('admin_dashboard' if user['role'] == 'admin' else 'catalog'))
        flash('Credenciales inválidas.', 'error')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    session.clear()
    flash('Sesión cerrada.', 'info')
    return redirect(url_for('login'))

@app.route('/catalog', methods=['GET', 'POST'])
@login_required
def catalog():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM genres ORDER BY name")
    genres = cursor.fetchall()
    selected_genres = request.form.getlist('genres')
    search = request.form.get('search', '')
    query = """
        SELECT DISTINCT b.*,
               GROUP_CONCAT(g.name, ', ') as genre_names
        FROM books b
        LEFT JOIN book_genres bg ON b.id = bg.book_id
        LEFT JOIN genres g ON bg.genre_id = g.id
    """
    params = []
    if selected_genres:
        placeholders = ','.join(['?' for _ in selected_genres])
        query += f" WHERE bg.genre_id IN ({placeholders})"
        params.extend(selected_genres)
    if search:
        if selected_genres: query += " AND"
        else: query += " WHERE"
        query += " (b.title LIKE ? OR b.author LIKE ?)"
        params.extend([f'%{search}%', f'%{search}%'])
    query += " GROUP BY b.id ORDER BY b.title"
    cursor.execute(query, params)
    books = cursor.fetchall()
    conn.close()
    return render_template('catalog.html', books=books, genres=genres, selected_genres=selected_genres, search=search)

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    stats = get_dashboard_stats()
    graph_path = generate_returns_graph()
    return render_template('admin_dashboard.html', stats=stats, graph_path=graph_path)

@app.route('/admin/users')
@login_required
@admin_required
def admin_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT u.id, u.username, u.email,
               COALESCE((SELECT COUNT(*) FROM reservations r WHERE r.user_id = u.id AND r.status = 'returned'), 0) as returned,
               COALESCE((SELECT COUNT(*) FROM reservations r WHERE r.user_id = u.id AND r.status = 'reserved'), 0) as reserved,
               COALESCE((SELECT COUNT(*) FROM reservations r WHERE r.user_id = u.id AND r.status = 'pending'), 0) as pending,
               COALESCE((SELECT AVG(CASE 
                   WHEN r.status = 'returned' AND r.due_date IS NOT NULL AND r.return_date IS NOT NULL 
                   THEN (julianday(r.return_date) - julianday(r.due_date)) * -1 
                   ELSE 0 END) 
                   FROM reservations r WHERE r.user_id = u.id), 0) as responsibility_score
        FROM users u ORDER BY u.username
    """)
    users = cursor.fetchall()
    conn.close()
    return render_template('admin_users.html', users=users)

# ==================== ADMIN BOOKS (COMPLETO) ====================
@app.route('/admin/books', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_books():
    form = BookForm()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM genres ORDER BY name")
    genres = cursor.fetchall()
    form.genres.choices = [(g['id'], g['name']) for g in genres]

    # ELIMINAR MÚLTIPLE
    if request.form.get('action') == 'delete_selected':
        selected_ids = request.form.getlist('selected_books')
        if selected_ids:
            placeholders = ','.join('?' for _ in selected_ids)
            cursor.execute(f"DELETE FROM books WHERE id IN ({placeholders})", selected_ids)
            cursor.execute(f"DELETE FROM book_genres WHERE book_id IN ({placeholders})", selected_ids)
            conn.commit()
            flash(f'{len(selected_ids)} libro(s) eliminado(s).', 'success')
            return redirect(url_for('admin_books'))

    # AGREGAR LIBRO
    if form.validate_on_submit():
        title = form.title.data
        author = form.author.data
        isbn = form.isbn.data.strip()

        if isbn:
            try:
                clean_isbn = isbn.replace('-', '')
                url = f"https://www.googleapis.com/books/v1/volumes?q=isbn:{clean_isbn}"
                r = requests.get(url, timeout=10)
                if r.status_code == 200 and r.json().get('items'):
                    b = r.json()['items'][0]['volumeInfo']
                    title = b.get('title', title)
                    author = ', '.join(b.get('authors', [author]))
                    if not form.genres.data:
                        form.genres.data = auto_detect_genres(title, author)
                    flash(f'Libro encontrado: {title}', 'info')
            except:
                flash('ISBN no encontrado.', 'warning')

        cursor.execute("INSERT INTO books (title, author, copies, available) VALUES (?, ?, 1, 1)",
                      (title, author))
        book_id = cursor.lastrowid
        for gid in form.genres.data:
            cursor.execute("INSERT INTO book_genres (book_id, genre_id) VALUES (?, ?)", (book_id, gid))
        conn.commit()
        flash(f'Libro "{title}" agregado (1 copia).', 'success')
        return redirect(url_for('admin_books'))

    # LISTAR CON CANTIDAD
    cursor.execute("""
    SELECT 
        MIN(b.id) as id,
        b.title, 
        b.author,
        COUNT(b.id) as total_copies,
        SUM(b.available) as available_copies,
        GROUP_CONCAT(g.name, ', ') as genre_names
    FROM books b
    LEFT JOIN book_genres bg ON b.id = bg.book_id
    LEFT JOIN genres g ON bg.genre_id = g.id
    GROUP BY b.title, b.author
    ORDER BY b.title
    """)
    
    books = cursor.fetchall()
    conn.close()

    return render_template('admin_books.html', form=form, books=books)

# ==================== ESCÁNER ====================
@app.route('/admin/scan_isbn')
@login_required
@admin_required
def scan_isbn():
    return render_template('admin_scan_isbn.html')

@app.route('/admin/process_isbn', methods=['POST'])
@login_required
@admin_required
def process_isbn():
    isbn = request.form.get('isbn', '').replace('-', '').strip().upper()
    if not isbn or len(isbn) < 10:
        flash('ISBN inválido.', 'error')
        return redirect(url_for('scan_isbn'))

    try:
        url = f"https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}"
        r = requests.get(url, timeout=15)
        if r.status_code == 200 and r.json().get('items'):
            item = r.json()['items'][0]['volumeInfo']
            title = item.get('title', 'Sin título')
            author = ', '.join(item.get('authors', ['Sin autor']))
            desc = item.get('description', '')[:500]
            genres = auto_detect_genres(title, author, desc)

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM genres ORDER BY name")
            all_genres = cursor.fetchall()
            conn.close()

            return render_template('admin_add_isbn.html',
                                 book={'title': title, 'author': author, 'isbn': isbn, 'genres': genres},
                                 all_genres=all_genres)
    except Exception as e:
        flash(f'Error: {e}', 'danger')

    flash('Libro no encontrado.', 'warning')
    return redirect(url_for('scan_isbn'))

@app.route('/admin/add_from_scan', methods=['POST'])
@login_required
@admin_required
def add_from_scan():
    title = request.form.get('title')
    author = request.form.get('author')
    selected_genres = request.form.getlist('genres')
    if not title or not author or not selected_genres:
        flash('Faltan datos.', 'error')
        return redirect(url_for('admin_books'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO books (title, author, copies, available) VALUES (?, ?, 1, 1)", (title, author))
    book_id = cursor.lastrowid
    for gid in selected_genres:
        cursor.execute("INSERT INTO book_genres (book_id, genre_id) VALUES (?, ?)", (book_id, gid))
    conn.commit()
    conn.close()
    flash(f'Libro "{title}" agregado.', 'success')
    return redirect(url_for('admin_books'))

if __name__ == '__main__':
    app.run(debug=True)