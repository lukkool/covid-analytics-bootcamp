import pandas as pd
import statsmodels.api as sm
from pandas.errors import EmptyDataError


def predict_future_rates(historical_df: pd.DataFrame, metric_to_forecast: str, steps: int = 30):
    """
    Predicts future values using a SARIMA timeseries model.
    """
    if historical_df.empty or metric_to_forecast not in historical_df.columns:
        return pd.DataFrame()

    try:
        historical_df['DATE'] = pd.to_datetime(historical_df['DATE'])
        ts_data = historical_df.set_index('DATE')[metric_to_forecast].dropna()
        ts_data = ts_data.asfreq('D').ffill()
        ts_data = pd.to_numeric(ts_data, errors='coerce').fillna(0)

    except (TypeError, EmptyDataError):
        return pd.DataFrame()

    if len(ts_data) < 50:
        print(f"Warning: Not enough data points ({len(ts_data)}) to create a reliable forecast.")
        return pd.DataFrame()

    print(f"Training SARIMA model for {metric_to_forecast}...")
    model = sm.tsa.statespace.SARIMAX(
        ts_data,
        order=(1, 1, 1),
        seasonal_order=(1, 1, 0, 7),
        enforce_stationarity=False,
        enforce_invertibility=False
    )
    results = model.fit(disp=False)
    print("Model training complete.")

    forecast = results.get_forecast(steps=steps)
    forecast_summary = forecast.summary_frame(alpha=0.10)

    historical_output = ts_data.reset_index()
    historical_output.columns = ['date', 'actual']

    forecast_output = forecast_summary[['mean', 'mean_ci_lower', 'mean_ci_upper']].reset_index(drop=True)
    forecast_output['date'] = pd.date_range(start=ts_data.index[-1] + pd.Timedelta(days=1), periods=steps)

    final_df = pd.merge(historical_output, forecast_output, on='date', how='outer')
    final_df.rename(columns={'mean': 'predicted'}, inplace=True)

    return final_df