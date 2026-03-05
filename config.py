import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-fallback-key')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///pdftokindle.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.getenv('UPLOAD_FOLDER', 'uploads'))
    OUTPUT_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output')
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', 104857600))  # 100MB
    SUPERADMIN_EMAIL = os.getenv('SUPERADMIN_EMAIL', 'marciomedrado@gmail.com')
    SUPERADMIN_PASSWORD = os.getenv('SUPERADMIN_PASSWORD', 'superadmin')
    CREDIT_COST_PER_PAGE = float(os.getenv('CREDIT_COST_PER_PAGE', 0.10))
    INITIAL_CREDITS = float(os.getenv('INITIAL_CREDITS', 10))
