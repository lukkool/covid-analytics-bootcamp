from dash import callback, Output, Input, State, html, dcc, dash_table, no_update, ctx, ALL
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import requests
import os
import dash_bootstrap_components as dbc


API_BASE_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")


# initial page load
@callback(
    Output('global-cases-box', 'children'),
    Output('global-deaths-box', 'children'),
    Output('global-mortality-rate-box', 'children'),
    Output('country-dropdown', 'options'),
    Input('header-title', 'id')
)
def load_initial_data(_):
    """Fetches global data and the country list on page load."""
    try:
        summary_res = requests.get(f"{API_BASE_URL}/covid/summary", timeout=10)
        summary_data = summary_res.json()
        cases_box = [html.H3("Global Confirmed Cases"), html.P(f"{summary_data.get('total_cases', 0):,}")]
        deaths_box = [html.H3("Global Deaths"), html.P(f"{summary_data.get('total_deaths', 0):,}")]
        mortality_box = [html.H3("Global Mortality Rate"), html.P(f"{summary_data.get('mortality_rate', 0):.2f}%")]
    except Exception as e:
        error_message = "Could not load global data"
        cases_box, deaths_box, mortality_box = error_message, error_message, error_message

    try:
        countries_res = requests.get(f"{API_BASE_URL}/countries", timeout=10)
        countries = countries_res.json()
        country_options = [{'label': c, 'value': c} for c in countries]
    except Exception as e:
        country_options = []

    return cases_box, deaths_box, mortality_box, country_options


@callback(
    Output('global-visualization-area', 'children'),
    Input('global-analysis-tabs', 'value')
)
def update_global_visuals(active_tab):
    if active_tab == 'tab-cluster':
        try:
            cluster_res = requests.get(f"{API_BASE_URL}/covid/clustering", timeout=30)
            cluster_res.raise_for_status()
            cluster_data = cluster_res.json()

            df = pd.DataFrame.from_records(cluster_data)
            if df.empty: return html.P("Not enough data for clusters.")

            fig = px.choropleth(
                df, locations="country", locationmode="country names", color="cluster",
                color_discrete_sequence=px.colors.qualitative.Plotly,
                hover_name="country", hover_data={'total_cases': ':,', 'total_deaths': ':,'},
                title="Country clusters based on pandemic outcomes"
            )
            fig.update_layout(margin={"r": 0, "t": 40, "l": 0, "b": 0})
            return dcc.Graph(figure=fig)
        except Exception as e:
            return html.P(f"Error creating cluster map: {e}")

    return html.P("An error occurred in the global analysis section.")


# Country visualization update
@callback(
    Output('country-visualization-area', 'children'),
    Input('country-dropdown', 'value'),
    Input('country-analysis-tabs', 'value'),
    Input('date-picker-range', 'start_date'),
    Input('date-picker-range', 'end_date'),
    Input('store-annotations-trigger', 'data')
)
def update_country_visuals(country, active_tab, start_date, end_date, annotation_trigger):
    """
    Updates visuals for countries data in the bottom section and is triggered by
    country dropdown or country tabs
    """

    trigger_id = ctx.triggered_id
    if not country:
        return html.P("Select a country to view analysis")

    try:
        if active_tab == 'tab-summary':

            # pie chart data
            summary_res = requests.get(f"{API_BASE_URL}/covid/summary?country={country}", timeout=10)
            summary_data = summary_res.json()
            cases, deaths = summary_data.get('total_cases', 0), summary_data.get('total_deaths', 0)
            pie_fig = px.pie(names=['Survived / Other', 'Deaths'], values=[cases - deaths, deaths],
                             title="All-Time Outcome Summary", hole=.3, color_discrete_sequence=["#00b0f0", "#c00000"])
            pie_fig.update_layout(
                                  legend_title_text='Outcome')  # Or remove template for light theme
            pie_chart_component = dcc.Graph(figure=pie_fig)

            # key metrics data
            metrics_res = requests.get(f"{API_BASE_URL}/covid/metrics/{country}", timeout=15)
            metrics_data = metrics_res.json()

            per_capita_res = requests.get(f"{API_BASE_URL}/covid/per-capita-metrics/{country}", timeout=15)
            per_capita_data = per_capita_res.json()

            per_capita_card = None
            if per_capita_data:
                per_capita_card = dbc.Card([
                    dbc.CardHeader("Per-Capita Metrics (per 100,000 people)"),
                    dbc.CardBody([
                        html.P(f"Cases per 100k: {per_capita_data.get('CASES_PER_100K', 0):,.2f}",
                               className="card-text"),
                        html.P(f"Deaths per 100k: {per_capita_data.get('DEATHS_PER_100K', 0):,.2f}",
                               className="card-text"),
                    ])
                ], color="light", className="mt-3")  # mt-3 adds a margin-top

            metrics_card = dbc.Card([
                dbc.CardHeader("Key Analytical Metrics"),
                dbc.CardBody([
                    html.H5("Cumulative Totals", className="card-title"),
                    html.P(f"Cases: {metrics_data.get('cumulative_cases', 0):,}", className="card-text"),
                    html.P(f"Deaths: {metrics_data.get('cumulative_deaths', 0):,}", className="card-text"),
                    #html.P(f"Recoveries: {metrics_data.get('cumulative_recoveries', 0):,}", className="card-text"),
                    html.Hr(),
                    html.H5("Calculated Rates", className="card-title"),
                    html.P(f"Case Fatality Rate: {metrics_data.get('case_fatality_rate_percent', 0):.2f}%",
                           className="card-text"),
                    #html.P(f"Recovery Rate: {metrics_data.get('recovery_rate_percent', 0):.2f}%",
                    #       className="card-text"),
                    #html.P(f"Death-to-Recovery Ratio: {metrics_data.get('death_to_recovery_ratio', 0):.2f}",
                    #       className="card-text"),
                ])
            ], inverse=False)

            return dbc.Row([
                dbc.Col(pie_chart_component, width=4),
                dbc.Col(metrics_card, width=4),
                dbc.Col(per_capita_card, width=4) if per_capita_card else dbc.Col(width=4)
            ], align="center")




        elif active_tab == 'tab-timeseries':

            api_url = f"{API_BASE_URL}/covid/timeseries?country={country}"
            if start_date: api_url += f"&start_date={start_date}"
            if end_date: api_url += f"&end_date={end_date}"

            timeseries_res = requests.get(api_url, timeout=15)
            timeseries_res.raise_for_status()

            df = pd.DataFrame(timeseries_res.json())

            if df.empty: return html.P("No time-series data for this date range.")
            df['DATE'] = pd.to_datetime(df['DATE'])
            fig = px.line(df, x='DATE', y=['CASES', 'DEATHS'], title=f"Time-Series for {country}")

            try:
                annotations_res = requests.get(f"{API_BASE_URL}/annotations/{country}", timeout=10)
                annotations_data = annotations_res.json()

                if annotations_data:
                    anno_df = pd.DataFrame(annotations_data)
                    anno_df['date'] = pd.to_datetime(anno_df['date'])
                    aggregated_annos = anno_df.groupby('date')['comment'].apply(
                        lambda comments: '<br>'.join(f'• {c}' for c in comments)
                    ).reset_index()

                    merged_df = pd.merge(aggregated_annos, df, left_on='date', right_on='DATE', how='inner')

                    if not merged_df.empty:
                        fig.add_trace(go.Scatter(
                            x=merged_df['date'],
                            y=merged_df['CASES'],
                            mode='markers',
                            marker=dict(size=12, color='red', symbol='diamond-open'),
                            name='Annotations',
                            hovertext=merged_df['comment'],
                            hoverinfo='text'
                        ))
            except Exception as e:
                print(f"Could not load or plot annotations: {e}")

            return dcc.Graph(figure=fig, id={'type': 'timeseries-graph', 'country': country})

        elif active_tab == 'tab-forecast':
            res = requests.get(f"{API_BASE_URL}/covid/forecast?country={country}&metric=CASES", timeout=30)
            df = pd.DataFrame(res.json())
            fig = px.line(df, x='date', y='actual', title=f"180-Day Case Forecast for {country}")
            fig.add_trace(
                go.Scatter(x=df['date'], y=df['predicted'], mode='lines', name='Predicted', line=dict(dash='dash')))
            return dcc.Graph(figure=fig)

        elif active_tab == 'tab-patterns':
            res = requests.get(f"{API_BASE_URL}/analysis/patterns/{country}", timeout=15)
            data = res.json()
            if isinstance(data, dict): return html.P("No patterns found.")
            return dash_table.DataTable(columns=[{"name": k, "id": k} for k in data[0].keys()], data=data)

    except Exception as e:
        return html.P(f"Error rendering visualization: {e}")

    return html.P("Select a country-specific analysis.")


# annotations modal
@callback(
    Output('annotation-modal', 'is_open'),
    Output('annotation-modal-context', 'children'),
    Output('store-selected-point', 'data'),
    Output('toast-container', 'children'),
    Output('store-annotations-trigger', 'data'),
    Output('annotation-text-area', 'value'),

    Input({'type': 'timeseries-graph', 'country': ALL}, 'clickData'),
    Input('save-annotation-button', 'n_clicks'),
    Input('cancel-annotation-button', 'n_clicks'),

    State('store-selected-point', 'data'),
    State('annotation-text-area', 'value'),
    State('country-dropdown', 'value'),
    State('store-annotations-trigger', 'data'),
    prevent_initial_call=True
)
def handle_annotation_modal(click_data_list, save_clicks, cancel_clicks, point_data, text_value, country,
                            trigger_count):
    """Handles annotations saving on data point"""

    trigger_id = ctx.triggered_id

    if trigger_id and isinstance(trigger_id, dict) and trigger_id.get('type') == 'timeseries-graph':

        active_click_data = next((item for item in click_data_list if item is not None), None)
        if not active_click_data: return no_update

        point = active_click_data['points'][0]
        date = point['x']
        metric = 'CASES' if point['curveNumber'] == 0 else 'DEATHS'
        context_text = f"Adding comment for {metric} in {country} on {date}"
        new_point_data = {'country': country, 'date': date, 'metric': metric}

        return True, context_text, new_point_data, no_update, no_update, ""

    elif trigger_id == 'save-annotation-button':
        if not text_value:
            error_toast = dbc.Toast("Comment cannot be empty.", header="Error", icon="danger", duration=4000)
            return True, no_update, no_update, error_toast, no_update, no_update

        payload = {
            "country": point_data['country'], "date": point_data['date'],
            "metric": point_data['metric'], "comment": text_value
        }
        try:
            requests.post(f"{API_BASE_URL}/annotations", json=payload).raise_for_status()
            success_toast = dbc.Toast("Annotation saved!", header="Success", icon="success", duration=4000)
            return False, "", {}, success_toast, trigger_count + 1, ""

        except Exception as e:
            error_toast = dbc.Toast(f"Error: Could not save. {e}", header="API Error", icon="danger", duration=4000)
            return True, no_update, no_update, error_toast, no_update, no_update

    elif trigger_id == 'cancel-annotation-button':
        return False, "", {}, no_update, no_update, ""

    return no_update, no_update, no_update, no_update, no_update, no_update


# date picker modal
@callback(
    Output('date-picker-range', 'start_date'),
    Output('date-picker-range', 'end_date'),
    Input('clear-dates-button', 'n_clicks'),
    prevent_initial_call=True
)
def clear_date_picker(_):
    """
    Resets date picker
    """
    return None, None