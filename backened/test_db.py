
from database import get_connection, get_db_backend

try:
    connection = get_connection()

    if connection.is_connected():
        backend = get_db_backend()
        cursor = connection.cursor()
        if backend == "mysql":
            cursor.execute("SELECT DATABASE()")
        else:
            cursor.execute("SELECT 'cropcare_local.db'")
        print(f"Database connected ({backend}):", cursor.fetchone()[0])

        cursor.close()
        connection.close()

except Exception as e:
    print("Connection failed:", e)
