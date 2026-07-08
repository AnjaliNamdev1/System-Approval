import os


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'linked_secret_key')

    DB_NAME = "approval_system"
    DB_USER = "odoo"
    DB_PASSWORD = "odoo"
    DB_HOST = "localhost"
    DB_PORT = "5432"

    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USE_SSL = False
    MAIL_USERNAME = 'anjalipersonal695@gmail.com'
    MAIL_PASSWORD = 'ocnm ethg kgqu cumi'
    MAIL_DEFAULT_SENDER = 'anjalipersonal695@gmail.com'
