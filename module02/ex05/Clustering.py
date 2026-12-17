
import psycopg2
import matplotlib.pyplot as plt
import numpy as np


# ============================================================
# 1. CONFIGURATION POSTGRESQL
# ============================================================

dbname = "piscineds"
user = "TON_UTILISATEUR"
password = "TON_MOT_DE_PASSE"
host = "localhost"
port = "5432"


# ============================================================
# 2. REQUETE SQL : SEGMENTATION DES CLIENTS
# ============================================================

query_purchase = """
SELECT
    CASE
        WHEN purchase_months = 5 THEN 'loyal platinum'
        WHEN purchase_months = 4 THEN 'loyal gold'
        WHEN purchase_months = 3 THEN 'loyal silver'
        WHEN purchase_months = 2 THEN 'new customer'
        WHEN purchase_months = 1
            AND purchase_month NOT IN (1, 2) THEN 'inactive'
        WHEN purchase_months = 1 THEN 'new customer'
    END AS purchase_months_category,
    COUNT(DISTINCT user_id) AS customer_count
FROM (
    SELECT
        user_id,
        COUNT(DISTINCT EXTRACT(MONTH FROM event_time))
            AS purchase_months,
        EXTRACT(MONTH FROM MIN(event_time)) AS purchase_month
    FROM customers
    WHERE event_type = 'purchase'
    GROUP BY user_id
) AS purchase_counts
GROUP BY purchase_months_category
ORDER BY customer_count;
"""


# ============================================================
# 3. REQUETE SQL : STATISTIQUES DES GROUPES
# ============================================================

query_groups = """
SELECT
    purchase_months_category,
    COUNT(DISTINCT user_id) AS customer_count,
    AVG(purchase_months) AS avg_purchase_months,
    AVG(purchase_frequency) AS avg_purchase_frequency
FROM (
    SELECT
        user_id,

        CASE
            WHEN purchase_months = 5 THEN 'loyal platinum'
            WHEN purchase_months = 4 THEN 'loyal gold'
            WHEN purchase_months = 3 THEN 'loyal silver'
            WHEN purchase_months = 2 THEN 'new customer'
            WHEN purchase_months = 1
                AND purchase_month NOT IN (1, 2) THEN 'inactive'
            WHEN purchase_months = 1 THEN 'new customer'
        END AS purchase_months_category,

        purchase_months,
        purchase_count AS purchase_frequency

    FROM (
        SELECT
            user_id,
            COUNT(DISTINCT EXTRACT(MONTH FROM event_time))
                AS purchase_months,
            COUNT(*) AS purchase_count,
            EXTRACT(MONTH FROM MIN(event_time)) AS purchase_month
        FROM customers
        WHERE event_type = 'purchase'
        GROUP BY user_id
    ) AS purchase_counts
) AS customer_statistics

GROUP BY purchase_months_category
ORDER BY customer_count;
"""


# ============================================================
# 4. CONNEXION ET EXECUTION DES REQUETES
# ============================================================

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

    # Première requête
    cursor.execute(query_purchase)
    data_purchase = cursor.fetchall()

    print("Customer segmentation retrieved!")

    # Deuxième requête
    cursor.execute(query_groups)
    data_groups = cursor.fetchall()

    print("Customer statistics retrieved!")

    cursor.close()
    conn.close()

    print("Database connection closed!")


    # ========================================================
    # 5. GRAPHIQUE 1 : SEGMENTATION DES CLIENTS
    # ========================================================

    categories = [row[0] for row in data_purchase]
    user_counts = [row[1] for row in data_purchase]

    sorted_indices = np.argsort(user_counts)

    plt.figure(figsize=(10, 6))

    colors = plt.cm.viridis(
        np.linspace(0, 1, len(categories))
    )

    for i, idx in enumerate(sorted_indices):
        plt.barh(
            i,
            user_counts[idx],
            color=colors[i],
            alpha=0.7
        )

        plt.text(
            user_counts[idx] + 0.8,
            i,
            categories[idx],
            ha='left',
            va='center',
            fontsize=10,
            weight='bold'
        )

    plt.ylabel("Customer Groups")
    plt.xlabel("Number of Customers")
    plt.title("Customer Segmentation")
    plt.yticks(
        range(len(categories)),
        [f"Group {i+1}" for i in range(len(categories))]
    )
    plt.grid(True, axis='x')
    plt.tight_layout()
    plt.show()


    # ========================================================
    # 6. GRAPHIQUE 2 : STATISTIQUES DES GROUPES
    # ========================================================

    categories = [row[0] for row in data_groups]
    user_counts = [int(row[1]) for row in data_groups]

    months_purchased = [
        float(row[2]) for row in data_groups
    ]

    avg_purchase_frequency = [
        float(row[3]) for row in data_groups
    ]

    circle_sizes = [
        count / max(user_counts) * 300
        for count in user_counts
    ]

    unique_colors = plt.cm.tab20(
        np.linspace(0, 1, len(categories))
    )

    plt.figure(figsize=(10, 6))

    for i, category in enumerate(categories):

        plt.scatter(
            months_purchased[i],
            avg_purchase_frequency[i],
            s=circle_sizes[i],
            c=[unique_colors[i]],
            alpha=0.7
        )

        plt.annotate(
            f"{category}\n{user_counts[i]} users",
            (
                months_purchased[i] - 0.1,
                avg_purchase_frequency[i] - 0.1
            ),
            fontsize=10,
            ha='center'
        )

    plt.xlabel("Average Months Purchased")
    plt.ylabel("Average Purchase Frequency")
    plt.title("Customer Groups Visualization")

    plt.grid(True)
    plt.tight_layout()
    plt.show()


except Exception as e:
    print(f"Error: {e}")
