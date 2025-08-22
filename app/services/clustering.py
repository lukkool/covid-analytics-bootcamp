import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans


def perform_clustering(df: pd.DataFrame, num_clusters: int = 4):
    """
    Performs K-Means clustering on the log-transformed total cases and deaths.
    """
    if df.empty or len(df) < num_clusters:
        return pd.DataFrame()

    df.columns = [col.lower() for col in df.columns]

    df['total_cases'] = df['total_cases'].astype(float)
    df['total_deaths'] = df['total_deaths'].astype(float)

    df['log_total_cases'] = np.log(df['total_cases'] + 1)
    df['log_total_deaths'] = np.log(df['total_deaths'] + 1)

    features = df[['log_total_cases', 'log_total_deaths']]
    features = features.fillna(0)

    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(features)

    kmeans = KMeans(n_clusters=num_clusters, random_state=42, n_init='auto')
    kmeans.fit(scaled_features)

    df['cluster'] = kmeans.labels_

    print("Clustering complete.")
    df.rename(columns={'country_region': 'country'}, inplace=True)

    return df