
import psycopg2
import matplotlib.pyplot as plt
import numpy as np
from sklearn.cluster import KMeans


dbname = "piscineds"
user = "bcaumont"
password = "mysecretpassword"
host = "localhost"
port = "5432"

try:
    conn = psycopg2.connect(
        dbname=dbname,
        user=user,
        password=password,
        host=host,
        port=port
    )

    print("Connected to PostgreSQL!")

    cursor = conn.cursor()

    query_purchase = """
        SELECT
            user_id,
            COUNT(*) AS purchases
        FROM customers
        WHERE event_type = 'purchase'
        GROUP BY user_id
        HAVING COUNT(*) < 30
        ORDER BY purchases DESC;
    """

    cursor.execute(query_purchase)
    data = cursor.fetchall()

    print("Query has completed!")

    cursor.close()
    conn.close()

    # Extraction de la fréquence d'achat uniquement
    data_for_clustering = [[row[1]] for row in data]

    # Calcul du WSS pour chaque nombre de clusters
    wss = []

    for k in range(1, 11):

        kmeans = KMeans(
            n_clusters=k,
            random_state=0,
            n_init=10
        )

        kmeans.fit(data_for_clustering)

        wss.append(kmeans.inertia_)

    # Affichage du graphique Elbow
    plt.figure(figsize=(10, 6))

    plt.plot(range(1, 11), wss)

    plt.xlabel("Number of clusters")
    plt.ylabel("WSS")
    plt.title("The Elbow Method")

    plt.xticks(range(2, 11,2))
    plt.ticklabel_format(axis='y', style='plain')
    plt.ylim(bottom=50000)

    plt.grid(True)
    plt.tight_layout()
    plt.show()

except Exception as e:
    print(f"Error: {e}")
