import psycopg2
from config import Config


def get_db_connection():
    conn = psycopg2.connect(
        dbname=Config.DB_NAME,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        host=Config.DB_HOST,
        port=Config.DB_PORT
    )
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS web_users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password VARCHAR(100) NOT NULL,
            role VARCHAR(50) NOT NULL
        );
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS web_requests (
            id SERIAL PRIMARY KEY,
            title VARCHAR(150) NOT NULL,
            description TEXT,
            amount NUMERIC(12, 2) NOT NULL,
            date VARCHAR(30) NOT NULL,
            status VARCHAR(40) NOT NULL,
            employee_id INTEGER REFERENCES web_users(id) ON DELETE CASCADE
        );
    ''')

    conn.commit()
    cursor.close()
    conn.close()
    print("PostgreSQL structural initialization sequence completed successfully.")
