
import os
import psycopg2
import matplotlib.pyplot as plt
import numpy as np

from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


# ============================================================
# 1. DATABASE CONFIGURATION
# ============================================================

DB_NAME = os.getenv("DB_NAME", "piscineds")
DB_USER = os.getenv("DB_USER", "bcaumont")
DB_PASSWORD = os.getenv("DB_PASSWORD", "mysecretpassword")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")


# ============================================================
# 2. SQL QUERY
# ============================================================

query = """
WITH purchase_data AS (
    SELECT
        user_id,
        COUNT(*) AS frequency,
        SUM(price) AS monetary,
        MAX(event_time) AS last_purchase,
        MIN(event_time) AS first_purchase,
        COUNT(
            DISTINCT DATE_TRUNC('month', event_time)
        ) AS purchase_months
    FROM customers
    WHERE event_type = 'purchase'
    GROUP BY user_id
),

reference_date AS (
    SELECT MAX(event_time) AS max_date
    FROM customers
    WHERE event_type = 'purchase'
),

customer_data AS (
    SELECT
        p.user_id,
        p.frequency,
        p.monetary,
        p.purchase_months,

        EXTRACT(MONTH FROM p.first_purchase) AS first_purchase_month,

        EXTRACT(
            EPOCH FROM (r.max_date - p.last_purchase)
        ) / 86400.0 AS recency_days

    FROM purchase_data p
    CROSS JOIN reference_date r
)

SELECT
    user_id,
    frequency,
    monetary,
    purchase_months,
    recency_days,

    CASE
        WHEN purchase_months = 5 THEN 'loyal platinum'
        WHEN purchase_months = 4 THEN 'loyal gold'
        WHEN purchase_months = 3 THEN 'loyal silver'
        WHEN purchase_months = 2 THEN 'new customer'

        WHEN purchase_months = 1
            AND first_purchase_month NOT IN (1, 2)
            THEN 'inactive'

        WHEN purchase_months = 1 THEN 'new customer'

    END AS customer_category

FROM customer_data
ORDER BY user_id;
"""


# ============================================================
# 3. DATABASE CONNECTION AND DATA RETRIEVAL
# ============================================================

try:

    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT
    )

    print("Connected to PostgreSQL!")

    cursor = conn.cursor()

    cursor.execute(query)

    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    print("Customer data retrieved!")
    print("Database connection closed!")

except Exception as error:

    print(f"Database error: {error}")
    raise SystemExit(1)


# ============================================================
# 4. PREPARING CUSTOMER DATA
# ============================================================

user_ids = np.array([row[0] for row in rows])

frequency = np.array(
    [float(row[1]) for row in rows]
)

monetary = np.array(
    [float(row[2]) for row in rows]
)

purchase_months = np.array(
    [int(row[3]) for row in rows]
)

recency_days = np.array(
    [float(row[4]) for row in rows]
)

categories = np.array(
    [row[5] for row in rows]
)

print(f"Number of customers: {len(user_ids)}")


# ============================================================
# 5. GRAPH 1 - CUSTOMER SEGMENTATION
# ============================================================

category_names = [
    "loyal customers",
    "new customers",
    "inactive"
]

category_counts = [
    np.sum(np.isin(categories, [
        "loyal platinum",
        "loyal gold",
        "loyal silver"
    ])),

    np.sum(categories == "new customer"),

    np.sum(categories == "inactive")
]

bar_colors = [
    "#F4D6A0",
    "#B5C8DF",
    "#72BCA8"
]

fig, ax = plt.subplots(figsize=(10, 6))

bars = ax.barh(
    category_names,
    category_counts,
    color=bar_colors,
    alpha=0.9
)

for bar, count in zip(bars, category_counts):

    ax.text(
        count + 500,
        bar.get_y() + bar.get_height() / 2,
        str(count),
        va="center",
        fontsize=9
    )

ax.set_xlabel("number of customers")
ax.set_title("Customer Segmentation")

ax.set_xlim(
    0,
    max(category_counts) * 1.15
)

ax.grid(False)

plt.tight_layout()
plt.show()


# ============================================================
# 6. GRAPH 2 - CUSTOMER GROUPS VISUALIZATION
# ============================================================

group_names = [
    "loyal customers",
    "new customers",
    "inactive"
]

group_colors = [
    "#F4D6A0",
    "#B5C8DF",
    "#72BCA8"
]

group_x = []
group_y = []
group_sizes = []
group_labels = []

for group in group_names:

    mask = categories == group

    if group == "loyal customers":
        mask = np.isin(categories, [
            "loyal platinum",
            "loyal gold",
            "loyal silver"
        ])

    if not np.any(mask):
        continue

    median_recency = np.median(recency_days[mask]) / 30.4375

    median_frequency = np.median(frequency[mask])

    average_monetary = np.mean(monetary[mask])

    group_x.append(median_recency)
    group_y.append(median_frequency)

    group_sizes.append(average_monetary)
    group_labels.append(group)

max_size = max(group_sizes)

fig, ax = plt.subplots(figsize=(10, 7))

for i, group in enumerate(group_labels):

    bubble_size = (
        group_sizes[i] / max_size
    ) * 700

    ax.scatter(
        group_x[i],
        group_y[i],
        s=bubble_size,
        color=group_colors[i],
        alpha=0.8
    )

    ax.annotate(
        f'Average "{group}": {group_sizes[i]:.2f}$',
        (
            group_x[i] + 0.05,
            group_y[i] + 0.5
        ),
        fontsize=10
    )

ax.set_xlabel("Median Recency (month)")
ax.set_ylabel("Median Frequency")

ax.set_xlim(left=0)
ax.set_ylim(bottom=0)

ax.grid(False)

plt.tight_layout()
plt.show()


# ============================================================
# 7. K-MEANS - CUSTOMER CLUSTERING
# ============================================================

# We use Recency and Frequency for clustering.

X = np.column_stack((
    recency_days,
    frequency
))

# Standardization is necessary because the two features
# have different scales.

scaler = StandardScaler()

X_scaled = scaler.fit_transform(X)

# Five clusters, as shown in the subject.

kmeans = KMeans(
    n_clusters=5,
    random_state=42,
    n_init=10
)

cluster_labels = kmeans.fit_predict(X_scaled)

centroids_scaled = kmeans.cluster_centers_

# Convert centroids back to their original values.

centroids = scaler.inverse_transform(
    centroids_scaled
)

print("K-Means clustering completed!")


# ============================================================
# 8. GRAPH 3 - CLUSTERS
# ============================================================

cluster_colors = [
    "#C51B29",
    "#E69F00",
    "#238B45",
    "#8064A2",
    "#2878A5"
]

fig, ax = plt.subplots(figsize=(10, 6))

# Display a sample of customers to keep the graph readable.

rng = np.random.default_rng(42)

sample_size = min(1500, len(X))

sample_indices = rng.choice(
    len(X),
    size=sample_size,
    replace=False
)

for cluster in range(5):

    mask = (
        cluster_labels[sample_indices] == cluster
    )

    points = sample_indices[mask]

    ax.scatter(
        X[points, 0],
        X[points, 1],
        color=cluster_colors[cluster],
        s=10,
        alpha=0.8
    )

# Display the five centroids.

ax.scatter(
    centroids[:, 0],
    centroids[:, 1],
    color="yellow",
    edgecolors="none",
    s=180,
    zorder=5
)

ax.set_title("Clusters")

ax.set_xlabel("Recency (days)")
ax.set_ylabel("Frequency")

ax.grid(False)

plt.tight_layout()
plt.show()


# ============================================================
# 9. GRAPH 4 - CLUSTER DECISION REGIONS
# ============================================================

# The decision regions are calculated in the standardized
# feature space used by the K-Means model.

x_min = -1
x_max = 5

y_min = -2
y_max = 5

step = 0.02

xx, yy = np.meshgrid(
    np.arange(x_min, x_max, step),
    np.arange(y_min, y_max, step)
)

mesh_points = np.column_stack((
    xx.ravel(),
    yy.ravel()
))

Z = kmeans.predict(mesh_points)

Z = Z.reshape(xx.shape)

region_colors = [
    "#E60000",
    "#0000CC",
    "#008000",
    "#00FFFF",
    "#E000E0"
]

fig, ax = plt.subplots(figsize=(10, 6))

# Draw the decision regions.

ax.contourf(
    xx,
    yy,
    Z,
    levels=np.arange(-0.5, 5.5, 1),
    colors=region_colors,
    alpha=1
)

# Display a sample of customers in the standardized space.

for cluster in range(5):

    mask = (
        cluster_labels[sample_indices] == cluster
    )

    points = sample_indices[mask]

    ax.scatter(
        X_scaled[points, 0],
        X_scaled[points, 1],
        color=region_colors[cluster],
        s=12,
        edgecolors="none",
        label=f"Cluster {cluster + 1}"
    )

# Display the centroids.

ax.scatter(
    centroids_scaled[:, 0],
    centroids_scaled[:, 1],
    color="yellow",
    edgecolors="none",
    s=180,
    label="Centroids",
    zorder=5
)

ax.set_title("Clusters of customers")

ax.set_xlim(x_min, x_max)
ax.set_ylim(y_min, y_max)

ax.set_xlabel("Recency (standardized)")
ax.set_ylabel("Frequency (standardized)")

ax.legend(
    loc="lower right",
    framealpha=0.9
)

ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.show()
