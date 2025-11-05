# database.py
import sqlite3
import os
from werkzeug.security import generate_password_hash

DB_PATH = 'library.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if os.path.exists(DB_PATH):
        print("Base de datos ya existe. Bórrala si quieres recrear.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # USUARIOS
    cursor.execute('''
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        email TEXT UNIQUE,
        password TEXT,
        role TEXT DEFAULT 'user'
    )
    ''')

    # GÉNEROS
    cursor.execute('CREATE TABLE genres (id INTEGER PRIMARY KEY, name TEXT UNIQUE)')

    # LIBROS (CON COPIAS)
    cursor.execute('''
    CREATE TABLE books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        copies INTEGER DEFAULT 1,
        available INTEGER DEFAULT 1
    )
    ''')

    # RELACIÓN LIBRO-GÉNERO
    cursor.execute('CREATE TABLE book_genres (book_id INTEGER, genre_id INTEGER)')

    # FAVORITOS
    cursor.execute('CREATE TABLE favorites (user_id INTEGER, book_id INTEGER)')

    # RESERVAS
    cursor.execute('''
    CREATE TABLE reservations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        book_id INTEGER,
        status TEXT DEFAULT 'reserved',
        loan_date TEXT,
        due_date TEXT,
        return_date TEXT
    )
    ''')

    # 50 GÉNEROS
    genres = [
        'Fantasía', 'Ciencia Ficción', 'Romance', 'Terror', 'Misterio',
        'Juvenil', 'Clásico', 'Infantil', 'Historia', 'Poesía',
        'Ficción', 'No Ficción', 'Aventura', 'Detective', 'Thriller',
        'Drama', 'Comedia', 'Biografía', 'Memorias', 'Ensayo',
        'Filosofía', 'Psicología', 'Autoayuda', 'Cocina', 'Viajes',
        'Arte', 'Fotografía', 'Música', 'Teatro', 'Crimen',
        'Policial', 'Histórica', 'Distopía', 'Utopía', 'Magia Realista',
        'Gótico', 'Paranormal', 'Western', 'Piratas', 'Espías',
        'Deportes', 'Negocios', 'Ciencia', 'Matemáticas', 'Tecnología',
        'Mitología', 'Cuentos de Hadas', 'Leyendas', 'Folclore', 'Épica'
    ]
    for i, name in enumerate(genres, 1):
        cursor.execute('INSERT INTO genres (id, name) VALUES (?, ?)', (i, name))

    # ADMIN
    cursor.execute('INSERT INTO users (username, email, password, role) VALUES (?, ?, ?, ?)',
                   ('alfbiblio', 'alfbiblio@gmail.com', generate_password_hash('alfredo123'), 'admin'))

    conn.commit()
    conn.close()
    print("Base de datos creada.")
    print("Admin: alfbiblio@gmail.com / alfredo123")