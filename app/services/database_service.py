from app.database.db import init_db


def initialize_database():
    """
    Initialize database tables only.

    Product and customer-history imports must be performed
    explicitly, not every time the application starts.
    """
    init_db()
    print("Database initialized successfully!")