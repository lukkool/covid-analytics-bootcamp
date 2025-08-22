# app/main.py
from dash import Dash
import dash_bootstrap_components as dbc # <-- Import Bootstrap
from app.dashboard import layout, callbacks

# --- THIS IS THE FIX ---
# Initialize the app with the Bootstrap theme and suppress exceptions
app = Dash(
    __name__,
    suppress_callback_exceptions=True,
    external_stylesheets=[dbc.themes.FLATLY] # <-- Add a clean stylesheet
)

app.title = "COVID-19 Analytics"
app.layout = layout.layout
server = app.server



if __name__ == '__main__':
    app.run(debug=True)