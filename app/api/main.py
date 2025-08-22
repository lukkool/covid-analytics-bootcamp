from typing import List, Optional
from enum import Enum
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import ORJSONResponse
from pydantic import BaseModel, Field

# It's cleaner to import the entire service module and access functions through it.
from app.services import data_provider, forecasting, clustering

app = FastAPI(title="COVID-19 Data API")


class SummaryStats(BaseModel):
    total_cases: int
    total_deaths: int
    total_recovered: int
    total_active: int
    mortality_rate: float


class ForecastMetric(str, Enum):
    cases = "CASES"
    deaths = "DEATHS"

class Annotation(BaseModel):
    country: str = Field(..., example="Lithuania")
    date: str = Field(..., example="2021-05-10", description="The date of the data point in YYYY-MM-DD format.")
    metric: str = Field(..., example="CASES")
    comment: str = Field(..., min_length=1, example="Reporting correction on this day.")


#  API Endpoints
@app.get("/", tags=["Root"])
def read_root():
    return {"message": "API is running. Go to /docs for documentation."}


@app.get("/countries", tags=["Data"], response_model=List[str])
def list_countries():
    return data_provider.get_country_list()


@app.get("/covid/summary", tags=["COVID Data"], response_model=SummaryStats)
def get_summary(
        country: Optional[str] = Query(None,
                                       description="Optional: Specify a country to get its summary. If omitted, returns global summary.")
):
    """
    Provides all-time summary statistics.
    - Returns GLOBAL totals if no country is specified
    - Returns totals for a specific COUNTRY if the 'country' parameter is used
    """
    # The 'country' parameter from the URL is passed directly to our data function
    summary_data = data_provider.get_summary_stats(country_name=country)

    if not summary_data:
        location = country if country else "Global"
        raise HTTPException(status_code=404, detail=f"Summary data could not be calculated for {location}.")

    return summary_data


@app.get("/covid/timeseries", tags=["COVID Data"])
def get_timeseries(
        country: str = Query(...,
                             description="Specify the country to get its time-series data (e.g., 'US', 'Lithuania'). This field is required."),
        start_date: Optional[str] = Query(None, description="Optional: Start date in YYYY-MM-DD format."),
        end_date: Optional[str] = Query(None, description="Optional: End date in YYYY-MM-DD format.")
):
    """
    Provides the full timeseries of cumulative cases and deaths for a specific country.
    Allows for optional filtering by a date range.
    """
    df = data_provider.get_timeseries_data(
        country_name=country,
        start_date=start_date,
        end_date=end_date
    )

    if df.empty:
        raise HTTPException(status_code=444,
                            detail=f"No time-series data found for '{country}' with the specified criteria.")

    df['DATE'] = df['DATE'].astype(str)
    return df.to_dict(orient='records')


@app.get("/covid/forecast", tags=["Analysis"], response_class=ORJSONResponse)
def get_forecast(
        country: str = Query(..., description="Specify the country for the forecast. Required."),
        metric: ForecastMetric = Query(..., description="The metric to forecast."),
        days: int = Query(180, description="Number of future days to predict.", ge=7, le=180)
):
    """
    Provides a forecast using a SARIMA model.
    """
    historical_df = data_provider.get_timeseries_data(country_name=country)
    if historical_df.empty:
        raise HTTPException(status_code=404, detail=f"Historical data not found for {country}.")

    forecast_df = forecasting.predict_future_rates(historical_df, metric_to_forecast=metric.value, steps=days)
    if forecast_df.empty:
        raise HTTPException(status_code=400, detail="Could not generate forecast.")

    forecast_df['date'] = forecast_df['date'].astype(str)

    return forecast_df.to_dict(orient='records')


@app.post("/annotations", tags=["Annotations"], status_code=201)
def create_annotation(payload: Annotation):
    """
    Creates a new annotation for a specific data point (country, date, metric).
    """
    success = data_provider.save_annotation(
        country=payload.country,
        date=payload.date,
        metric=payload.metric,
        comment=payload.comment
    )
    if not success:
        raise HTTPException(status_code=500, detail="Failed to save annotation to database.")
    return {"message": "Annotation created successfully"}


@app.get("/annotations/{country}", tags=["Annotations"])
def get_annotations(country: str):
    """
    Retrieves all annotations for a given country
    """
    annotations = data_provider.get_annotations_for_country(country)
    return annotations


@app.get("/covid/clustering", tags=["Analysis"])
def get_clusters(
    num_clusters: int = Query(
        default=4,
        description="The number of clusters to group countries into.",
        ge=2,
        le=10
    )
):
    """
    Groups countries into clusters based on their pandemic outcomes
    using the K-Means algorithm.
    """
    clustering_data_df = data_provider.get_data_for_clustering()
    if clustering_data_df.empty:
        raise HTTPException(status_code=404, detail="Could not retrieve data for clustering.")

    clustered_df = clustering.perform_clustering(clustering_data_df, num_clusters=num_clusters)
    if clustered_df.empty:
        raise HTTPException(status_code=400, detail="Clustering process failed.")

    return clustered_df.to_dict(orient='records')



@app.get("/analysis/patterns/{country}", tags=["Analysis"])
def get_patterns_for_country(country: str):
    """
    Uses Snowflake's MATCH_RECOGNIZE feature to identify predefined patterns
    (e.g., "Surge", "Spike & Dip") in the daily case data for a country.
    """
    patterns_df = data_provider.find_patterns(country)

    if patterns_df.empty:
        return {"message": f"No predefined patterns found for {country}."}

    # Convert date columns to string for JSON compatibility
    patterns_df['START_OF_PATTERN'] = patterns_df['START_OF_PATTERN'].astype(str)
    patterns_df['END_OF_PATTERN'] = patterns_df['END_OF_PATTERN'].astype(str)

    return patterns_df.to_dict(orient='records')


@app.get("/covid/metrics/{country}", tags=["COVID Data"])
def get_country_metrics(country: str):
    """
    Provides key calculated metrics for country
    """
    metrics = data_provider.get_calculated_metrics_for_country(country_name=country)
    if not metrics:
        raise HTTPException(status_code=404, detail=f"Could not calculate metrics for {country}.")

    return metrics


@app.get("/covid/per-capita-metrics/{country}", tags=["COVID Data"])
def get_per_capita_country_metrics(country: str):
    """
    Provides key calculated per-capita metrics (cases/deaths per 100k)
    for a single, specified country.
    """
    metrics = data_provider.get_per_capita_metrics(country_name=country)

    if not metrics:
        return {}

    return metrics