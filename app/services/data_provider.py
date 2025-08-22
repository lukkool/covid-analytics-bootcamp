import snowflake.connector
import pandas as pd
from app.core.config import settings
from functools import cache
from pymongo import MongoClient
from datetime import datetime


def get_snowflake_data(query: str, params: dict = None) -> pd.DataFrame:
    """
    Connects to Snowflake and runs a parameterized query to prevent SQL injection.
    """
    try:
        conn = snowflake.connector.connect(
            user=settings.SNOWFLAKE_USER,
            password=settings.SNOWFLAKE_PASSWORD,
            account=settings.SNOWFLAKE_ACCOUNT,
            warehouse=settings.SNOWFLAKE_WAREHOUSE
        )
        cursor = conn.cursor()
        cursor.execute(query, params)

        df = cursor.fetch_pandas_all()
        return df
    except Exception as e:
        print(f"Error connecting to Snowflake: {e}")
        return pd.DataFrame()
    finally:
        if 'conn' in locals() and conn:
            cursor.close()
            conn.close()


@cache
def get_country_list():
    print(settings.SNOWFLAKE_DATABASE)
    """Fetches a list of countries that exist in both the JHU and demographics tables."""
    query = f"""
            SELECT DISTINCT COUNTRY_REGION
            FROM {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
            ORDER BY COUNTRY_REGION; \
            """
    df = get_snowflake_data(query)

    if df.empty or 'COUNTRY_REGION' not in df.columns:
        return []

    return df['COUNTRY_REGION'].tolist()


@cache
def get_summary_stats(country_name: str = None):
    """
    Calculates summary statistics (total cases, deaths...).
    - if country_name is None - calculates global totals.
    - if country_name is provided - calculates totals for that specific country
    """

    base_query = f"""
        WITH PivotedData AS (
            SELECT *
            FROM {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
            PIVOT(SUM(CASES) FOR CASE_TYPE IN ('Confirmed', 'Deaths', 'Recovered', 'Active'))
        ),
        CombinedData AS (
            SELECT 
                COUNTRY_REGION,
                DATE,
                SUM(ZEROIFNULL("'Confirmed'")) AS CASES,
                SUM(ZEROIFNULL("'Deaths'")) AS DEATHS,
                SUM(ZEROIFNULL("'Recovered'")) AS RECOVERED,
                SUM(ZEROIFNULL("'Active'")) AS ACTIVE
            FROM PivotedData
            GROUP BY COUNTRY_REGION, DATE
        ),
        LatestData AS (
            SELECT *
            FROM CombinedData
            QUALIFY ROW_NUMBER() OVER (PARTITION BY COUNTRY_REGION ORDER BY DATE DESC) = 1
        )
    """

    params = {}

    if country_name:
        query = base_query + """
                             SELECT CASES     AS total_cases, \
                                    DEATHS    AS total_deaths, \
                                    RECOVERED AS total_recovered, \
                                    ACTIVE    AS total_active
                             FROM LatestData
                             WHERE COUNTRY_REGION = %(country)s; \
                             """
        params['country'] = country_name
    else:
        query = base_query + """
                             SELECT SUM(CASES)     AS total_cases, \
                                    SUM(DEATHS)    AS total_deaths, \
                                    SUM(RECOVERED) AS total_recovered, \
                                    SUM(ACTIVE)    AS total_active
                             FROM LatestData; \
                             """

    df = get_snowflake_data(query, params)

    if df.empty or pd.isna(df['TOTAL_CASES'].iloc[0]):
        return None

    cases = float(df['TOTAL_CASES'].iloc[0])
    deaths = float(df['TOTAL_DEATHS'].iloc[0])
    recovered = float(df['TOTAL_RECOVERED'].fillna(0).iloc[0])
    active = float(df['TOTAL_ACTIVE'].fillna(0).iloc[0])

    mortality_rate = (deaths / cases) * 100 if cases > 0 else 0

    return {
        "total_cases": int(cases),
        "total_deaths": int(deaths),
        "total_recovered": int(recovered),
        "total_active": int(active),
        "mortality_rate": round(mortality_rate, 4)
    }


@cache
def get_timeseries_data(country_name: str, start_date: str = None, end_date: str = None):
    """
    Fetches the full time-series data for a specific country, with optional date filters
    """

    params = {'country': country_name}

    date_filters = []
    if start_date:
        date_filters.append('"DATE" >= %(start_date)s')
        params['start_date'] = start_date
    if end_date:
        date_filters.append('"DATE" <= %(end_date)s')
        params['end_date'] = end_date

    date_filter_sql = (" AND " + " AND ".join(date_filters)) if date_filters else ""

    query = f"""
        WITH PivotedData AS (
            SELECT *
            FROM {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
            PIVOT(SUM(CASES) FOR CASE_TYPE IN ('Confirmed', 'Deaths'))
        ),
        CombinedData AS (
            SELECT 
                "COUNTRY_REGION",
                "DATE",
                SUM(ZEROIFNULL("'Confirmed'")) AS CASES,
                SUM(ZEROIFNULL("'Deaths'")) AS DEATHS
            FROM PivotedData
            GROUP BY "COUNTRY_REGION", "DATE"
        )
        SELECT 
            "DATE",
            CASES,
            DEATHS
        FROM CombinedData
        WHERE "COUNTRY_REGION" = %(country)s {date_filter_sql}
        ORDER BY "DATE";
    """
    return get_snowflake_data(query, params)


def save_annotation(country: str, date: str, metric: str, comment: str):
    """Saves a new annotation to the MongoDB database."""
    try:
        annotation_date = pd.to_datetime(date).to_pydatetime()

        client = MongoClient(settings.MONGODB_CONNECTION_STRING)
        db = client.covid_db
        collection = db.annotations

        doc_to_insert = {
            "country": country,
            "date": annotation_date,
            "metric": metric,
            "comment": comment,
            "user_id": "anonymous",
            "timestamp": datetime.now()
        }
        collection.insert_one(doc_to_insert)
        return True
    except Exception as e:
        print(f"Error saving annotation: {e}")
        return False
    finally:
        if 'client' in locals() and client:
            client.close()


def get_annotations_for_country(country_name: str):
    """Retrieves all annotations for a specific country from MongoDB."""
    try:
        client = MongoClient(settings.MONGODB_CONNECTION_STRING)
        db = client.covid_db
        collection = db.annotations

        documents = list(collection.find({"country": country_name}).sort("date", 1))

        for doc in documents:
            doc["_id"] = str(doc["_id"])
            # Format the date back to a simple 'YYYY-MM-DD' string
            doc["date"] = doc["date"].strftime('%Y-%m-%d')
            doc["timestamp"] = doc["timestamp"].strftime('%Y-%m-%dT%H:%M:%SZ')

        return documents
    except Exception as e:
        print(f"Error fetching annotations: {e}")
        return []
    finally:
        if 'client' in locals() and client:
            client.close()


@cache
def get_data_for_clustering():
    """
    Prepares a dataset for clustering
    """

    # This query pre-aggregates the data to the country level, removing province/state issues.
    query = f"""
            WITH CountryLevelData AS (
                SELECT COUNTRY_REGION,
                DATE \
               , CASE_TYPE \
               , SUM (CASES) AS total_daily_cases
            FROM
                {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
            GROUP BY
                COUNTRY_REGION, DATE, CASE_TYPE
                ),
                PivotedData AS (
            SELECT *
            FROM CountryLevelData
            PIVOT(SUM(total_daily_cases) FOR CASE_TYPE IN ('Confirmed', 'Deaths'))
                AS p(COUNTRY_REGION, DATE, "Confirmed", "Deaths") 
        ),
        CountryTotals AS (
            SELECT 
                COUNTRY_REGION,
                MAX(ZEROIFNULL("Confirmed")) AS total_cases,
                MAX(ZEROIFNULL("Deaths")) AS total_deaths 
            FROM PivotedData
            GROUP BY COUNTRY_REGION
        )
        SELECT *  
        FROM CountryTotals
        WHERE total_cases > 0; \
            """
    return get_snowflake_data(query)


@cache
def get_full_dataset():
    """
    gets full dataset with cumulative values
    """

    query = f"""
            WITH MaxCountryData AS (
                SELECT COUNTRY_REGION, \
                       CASE_TYPE, \
                       MAX(CASES) AS max_cases
                FROM {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
                GROUP BY COUNTRY_REGION, CASE_TYPE)
            SELECT COUNTRY_REGION            as country, \
                   ZEROIFNULL("'Confirmed'") AS total_cases, \
                   ZEROIFNULL("'Deaths'")    AS total_deaths, \
                   ZEROIFNULL("'Active'")    AS total_active, \
                   ZEROIFNULL("'Recovered'") AS total_recovered
            FROM MaxCountryData PIVOT(SUM(max_cases) FOR CASE_TYPE IN ('Confirmed', 'Deaths', 'Active', 'Recovered')); \
            """
    return get_snowflake_data(query)

@cache
def find_patterns(country_name: str):
    """
    Detects COVID-19 case surges
    """

    query = f"""
        WITH daily_new AS (
            SELECT
                DATE,
                ZEROIFNULL(CASES - LAG(CASES, 1, 0) OVER (PARTITION BY COUNTRY_REGION ORDER BY DATE)) AS new_cases
            FROM {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
            WHERE COUNTRY_REGION = %(country)s
              AND CASE_TYPE = 'Confirmed'
        ),
        growth_flags AS (
            SELECT
                DATE,
                new_cases,
                CASE 
                    WHEN new_cases > LAG(new_cases, 1, 0) OVER (ORDER BY DATE) THEN 1 
                    ELSE 0 
                END AS is_growing
            FROM daily_new
        ),
        streaks AS (
            SELECT
                DATE,
                is_growing,
                SUM(CASE WHEN is_growing = 0 THEN 1 ELSE 0 END) 
                    OVER (ORDER BY DATE ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS grp
            FROM growth_flags
        )
                SELECT 
            MIN(DATE) AS START_OF_PATTERN,
            MAX(DATE) AS END_OF_PATTERN,
            COUNT(*) AS NUM_DAYS
        FROM streaks
        WHERE is_growing = 1
        GROUP BY grp
        HAVING COUNT(*) >= 5
        ORDER BY START_OF_PATTERN;

    """

    params = {'country': country_name}
    return get_snowflake_data(query, params)


def get_calculated_metrics_for_country(country_name: str):
    """
    Fetches the latest cumulative totals for a country using the existing
    get_summary_stats function, and then calculates key rates and ratios.
    """
    summary_data = get_summary_stats(country_name=country_name)

    if not summary_data:
        return None

    cases = summary_data.get('total_cases', 0)
    deaths = summary_data.get('total_deaths', 0)
    recovered = summary_data.get('total_recovered', 0)

    case_fatality_rate = (deaths / cases) * 100 if cases > 0 else 0
    recovery_rate = (recovered / cases) * 100 if cases > 0 and recovered > 0 else 0
    death_to_recovery_ratio = (deaths / recovered) if recovered > 0 else 0

    return {
        "cumulative_cases": cases,
        "cumulative_deaths": deaths,
        "cumulative_recoveries": recovered,
        "case_fatality_rate_percent": round(case_fatality_rate, 4),
        "recovery_rate_percent": round(recovery_rate, 4),
        "death_to_recovery_ratio": round(death_to_recovery_ratio, 4)
    }


def get_per_capita_metrics(country_name: str):
    """
    Calculates per-capita metrics (cases, deaths per 100k) for a country
    by joining the JHU data with the custom COUNTRY_DEMOGRAPHICS table.
    """
    query = f"""
        WITH CountryTotals AS (
            SELECT
                COUNTRY_REGION,
                CASE_TYPE,
                MAX(CASES) AS total_cases
            FROM {settings.SNOWFLAKE_DATABASE}.PUBLIC.JHU_COVID_19
            WHERE COUNTRY_REGION = %(country)s AND CASE_TYPE IN ('Confirmed', 'Deaths')
            GROUP BY COUNTRY_REGION, CASE_TYPE
        ),
        PivotedTotals AS (
            SELECT
                COUNTRY_REGION,
                ZEROIFNULL("'Confirmed'") AS total_cases,
                ZEROIFNULL("'Deaths'") AS total_deaths
            FROM CountryTotals
            PIVOT(SUM(total_cases) FOR CASE_TYPE IN ('Confirmed', 'Deaths'))
        )
        SELECT
            p.total_cases,
            p.total_deaths,
            d.POPULATION,
            DIV0(p.total_cases, d.POPULATION) * 100000 AS cases_per_100k,
            DIV0(p.total_deaths, d.POPULATION) * 100000 AS deaths_per_100k
        FROM PivotedTotals p
        INNER JOIN {settings.SNOWFLAKE_DEMOGRAPHICS_DATABASE}.PUBLIC.COUNTRY_DEMOGRAPHICS d
            ON p.COUNTRY_REGION = d.COUNTRY_NAME;
    """
    params = {'country': country_name}
    df = get_snowflake_data(query, params)

    if df.empty:
        return None

    return df.to_dict(orient='records')[0]