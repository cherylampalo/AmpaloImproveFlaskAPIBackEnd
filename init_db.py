"""
Database initialization script for Subject Management System
Run this script to create the required tables with correct schema
"""

import MySQLdb

# Database connection
db = MySQLdb.connect(
    host="localhost",
    user="root",
    password="",
    database="subjectdb"
)

cursor = db.cursor()

# Create users table
users_table = """
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    is_verified BOOLEAN DEFAULT FALSE,
    profile_pic VARCHAR(255)
);
"""

# Create subjects table
subjects_table = """
CREATE TABLE IF NOT EXISTS subjects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    section_code VARCHAR(20) NOT NULL,
    description TEXT,
    units INT,
    image VARCHAR(255)
);
"""

try:
    cursor.execute(users_table)
    print("✓ Users table created/verified")
    
    # Check and add email column if it doesn't exist
    cursor.execute("DESCRIBE users")
    columns = [col[0] for col in cursor.fetchall()]
    
    if 'email' not in columns:
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN email VARCHAR(100) UNIQUE")
            print("✓ Email column added to users table")
        except MySQLdb.Error:
            print("→ Email column already exists or error adding it")
    
    cursor.execute(subjects_table)
    print("✓ Subjects table created/verified")
    
    db.commit()
    print("\n✓ Database initialized successfully!")
    
except MySQLdb.Error as e:
    print(f"✗ Error: {e}")
    db.rollback()

finally:
    cursor.close()
    db.close()
