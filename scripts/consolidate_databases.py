#!/usr/bin/env python3
"""
Database consolidation script for IFC Walls application.
Merges unique data from multiple database instances into a canonical database.
"""

import sqlite3
import os
import sys
from datetime import datetime

def connect_database(path):
    """Connect to a SQLite database."""
    if not os.path.exists(path):
        print(f"Database not found: {path}")
        return None
    return sqlite3.connect(path)

def get_table_data(conn, table_name):
    """Get all data from a table."""
    if not conn:
        return []
    
    cursor = conn.cursor()
    try:
        cursor.execute(f"SELECT * FROM {table_name}")
        columns = [description[0] for description in cursor.description]
        rows = cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    except sqlite3.Error as e:
        print(f"Error reading {table_name}: {e}")
        return []

def merge_users(canonical_conn, source_databases):
    """Merge unique users from source databases."""
    canonical_users = get_table_data(canonical_conn, 'users')
    canonical_usernames = {user['username'] for user in canonical_users}
    canonical_emails = {user['email'] for user in canonical_users}
    
    print(f"Canonical database has {len(canonical_users)} users")
    
    for db_name, source_conn in source_databases.items():
        source_users = get_table_data(source_conn, 'users')
        print(f"Source database {db_name} has {len(source_users)} users")
        
        for user in source_users:
            # Skip if username or email already exists
            if user['username'] in canonical_usernames or user['email'] in canonical_emails:
                print(f"  Skipping duplicate user: {user['username']}")
                continue
            
            # Insert unique user
            cursor = canonical_conn.cursor()
            try:
                cursor.execute("""
                    INSERT INTO users (username, email, password_hash, full_name, 
                                     organization, role, created_at, last_login, 
                                     updated_at, is_active, is_verified)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    user['username'], user['email'], user['password_hash'],
                    user['full_name'], user['organization'], user['role'],
                    user['created_at'], user['last_login'], user['updated_at'],
                    user['is_active'], user['is_verified']
                ))
                canonical_conn.commit()
                canonical_usernames.add(user['username'])
                canonical_emails.add(user['email'])
                print(f"  Added user: {user['username']}")
            except sqlite3.Error as e:
                print(f"  Error adding user {user['username']}: {e}")

def consolidate_databases():
    """Main consolidation function."""
    print("=== IFC Walls Database Consolidation ===")
    print(f"Started at: {datetime.now()}")
    
    # Database paths
    canonical_path = "/Users/rafaellang/ifc-walls/ifc_walls.db"
    source_paths = {
        "root_instance": "/Users/rafaellang/ifc-walls/instance/ifc_walls.db",
        "database_instance": "/Users/rafaellang/ifc-walls/src/database/instance/ifc_walls.db"
    }
    
    # Connect to canonical database
    canonical_conn = connect_database(canonical_path)
    if not canonical_conn:
        print("Failed to connect to canonical database")
        return False
    
    # Connect to source databases
    source_databases = {}
    for name, path in source_paths.items():
        conn = connect_database(path)
        if conn:
            source_databases[name] = conn
        else:
            print(f"Skipping {name} - not found or inaccessible")
    
    if not source_databases:
        print("No source databases found to merge")
        canonical_conn.close()
        return True
    
    try:
        # Merge users (projects, files, and analyses are user-specific and may have dependencies)
        merge_users(canonical_conn, source_databases)
        
        print("\n=== Consolidation Summary ===")
        cursor = canonical_conn.cursor()
        
        # Final counts
        tables = ['users', 'projects', 'ifc_files', 'analyses', 'export_records']
        for table in tables:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                print(f"Final {table} count: {count}")
            except sqlite3.Error as e:
                print(f"Error counting {table}: {e}")
        
        print(f"\nConsolidation completed successfully!")
        print(f"Canonical database: {canonical_path}")
        
    except Exception as e:
        print(f"Error during consolidation: {e}")
        return False
    
    finally:
        # Close all connections
        canonical_conn.close()
        for conn in source_databases.values():
            conn.close()
    
    return True

if __name__ == "__main__":
    success = consolidate_databases()
    sys.exit(0 if success else 1)