# scripts/load_demographics.py
import os
import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas
from dotenv import load_dotenv
from app.core.config import settings

CSV_FILE_PATH = 'world-data-2023.csv'
SNOWFLAKE_DEMOGRAPHICS_DB_NAME = settings.SNOWFLAKE_DEMOGRAPHICS_DATABASE
SNOWFLAKE_TABLE_NAME = 'COUNTRY_DEMOGRAPHICS'


def setup_augmented_data():
    """
    Connects to Snowflake, creates a new database if needed, fetches the
    official list of country names, cleans a local CSV to match those names,
    and uploads the clean population data.
    """
    print("--- Starting Snowflake Data Augmentation Script ---")

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    load_dotenv(os.path.join(project_root, '.env'))

    conn = None
    try:
        print("Connecting to Snowflake account...")
        conn = snowflake.connector.connect(
            user=os.getenv("SNOWFLAKE_USER"),
            password=os.getenv("SNOWFLAKE_PASSWORD"),
            account=os.getenv("SNOWFLAKE_ACCOUNT"),
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE")
        )
        cursor = conn.cursor()
        print("Connection successful.")

        print(f"Ensuring database '{SNOWFLAKE_DEMOGRAPHICS_DB_NAME}' exists...")
        # "IF NOT EXISTS" makes this command safe to re-run
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {SNOWFLAKE_DEMOGRAPHICS_DB_NAME}")
        cursor.execute(f"USE DATABASE {SNOWFLAKE_DEMOGRAPHICS_DB_NAME}")
        cursor.execute("USE SCHEMA PUBLIC")
        print(f"Using database '{SNOWFLAKE_DEMOGRAPHICS_DB_NAME}'.")

        print("Fetching official country names from JHU table...")
        cursor.execute(f"""
                       SELECT DISTINCT COUNTRY_REGION
                       FROM {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
                       """)

        official_country_names = {row[0] for row in cursor.fetchall()}
        print(f"Found {len(official_country_names)} unique country names in Snowflake.")


        print(f"Reading data from '{CSV_FILE_PATH}'...")
        csv_path = os.path.join(project_root, CSV_FILE_PATH)
        df_kaggle = pd.read_csv(csv_path)

        df_clean = df_kaggle[['Country', 'Population']].copy()
        df_clean.rename(columns={'Country': 'COUNTRY_NAME', 'Population': 'POPULATION'}, inplace=True)

        df_clean['POPULATION'] = df_clean['POPULATION'].replace({',': ''}, regex=True)
        df_clean['POPULATION'] = pd.to_numeric(df_clean['POPULATION'], errors='coerce').fillna(0).astype(int)

        print("Standardizing country names to match Snowflake source...")

        name_mapping = {
            'United States': 'US',
            'United Kingdom': 'UK',
            'South Korea': 'Korea, South',
            'North Korea': 'Korea, North',
            "Russia": "Russian Federation"
        }
        df_clean['COUNTRY_NAME'] = df_clean['COUNTRY_NAME'].replace(name_mapping)

        # Filter the Kaggle data to only include countries that are in the official list
        df_final = df_clean[df_clean['COUNTRY_NAME'].isin(official_country_names)].copy()

        print(f"Matched {len(df_final)} countries between Kaggle data and Snowflake.")
        print("Sample of final data to be uploaded:")
        print(df_final.head())

        # --- 6. Upload the Final, Cleaned Data to Snowflake ---
        print(f"Uploading {len(df_final)} rows to table '{SNOWFLAKE_TABLE_NAME}'...")
        write_pandas(
            conn=conn,
            df=df_final,
            table_name=SNOWFLAKE_TABLE_NAME.upper(),
            auto_create_table=True,
            overwrite=True
        )
        print("--- Data Upload Successful! ---")

    except FileNotFoundError:
        print(f"FATAL ERROR: The file '{CSV_FILE_PATH}' was not found in the project root.")
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        if 'conn' in locals() and conn:
            cursor.close()
            conn.close()
            print("Snowflake connection closed.")


if __name__ == "__main__":
    setup_augmented_data()