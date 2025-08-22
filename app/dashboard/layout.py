from dash import html, dcc
import dash_bootstrap_components as dbc

layout = html.Div(className='dashboard-container', children=[
    # Hidden Storage Components
    dcc.Store(id='store-selected-point'),
    dcc.Store(id='store-annotations-trigger', data=0),

    # Header
    html.Div(className='header', children=[
        html.H1("COVID-19 Global Analytics Dashboard", id='header-title')
    ]),

    html.Div(
        id='toast-container',
        style={"position": "fixed", "top": 20, "right": 20, "zIndex": 1000}
    ),

    #  Global data section
    html.Div(className='kpi-container', children=[
        html.Div(id='global-cases-box', className='kpi-box'),
        html.Div(id='global-deaths-box', className='kpi-box'),
        html.Div(id='global-mortality-rate-box', className='kpi-box')
    ]),

    # Global Analysis section
    html.Div(className='section-container', children=[
        html.H2("Global Analysis"),
        dcc.Tabs(id='global-analysis-tabs', value='tab-cluster', children=[
            dcc.Tab(label='Country Clusters', value='tab-cluster')
        ]),
        dcc.Loading(id="loading-global", type="circle", children=[
            html.Div(id='global-visualization-area')
        ])
    ]),

    # Country analysis section
    html.Div(className='section-container', children=[
        html.H2("Country-Specific Analysis"),
        html.Div(className='control-panel', children=[
            dcc.Dropdown(
                id='country-dropdown',
                options=[],
                value=None,
                placeholder="Select a country..."
            ),

            html.Div([
                html.Label("Select Date range for timeseries (Optional):"),
                dcc.DatePickerRange(
                    id='date-picker-range',
                    min_date_allowed='2020-01-22',
                    max_date_allowed='2023-03-09',
                    start_date=None,
                    end_date=None,
                    display_format='YYYY-MM-DD',
                ),
                dbc.Button("Clear", id="clear-dates-button", color="secondary", className="ms-2", size="sm")
            ], style={'marginTop': '15px', 'display': 'flex', 'alignItems': 'center'})
        ]),

        dcc.Tabs(id='country-analysis-tabs', value='tab-summary', children=[
            dcc.Tab(label='Summary', value='tab-summary'),
            dcc.Tab(label='Time-Series', value='tab-timeseries'),
            dcc.Tab(label='Forecast', value='tab-forecast'),
            dcc.Tab(label='Patterns', value='tab-patterns'),
        ]),
        dcc.Loading(id="loading-country", type="circle", children=[
            html.Div(id='country-visualization-area')
        ])
    ]),

    # Hidden divs and modal
    html.Div(id='annotation-confirmation-message'),

    dbc.Modal(
        id='annotation-modal',
        is_open=False,
        size="lg",
        centered=True,
        children=[
            dbc.ModalHeader(dbc.ModalTitle("Add Annotation")),
            dbc.ModalBody([
                html.P(id='annotation-modal-context'),
                dcc.Textarea(
                    id='annotation-text-area',
                    placeholder="Enter your comment here...",
                    style={'width': '100%', 'height': 100}
                )
            ]),
            dbc.ModalFooter([
                dbc.Button("Save Comment", id='save-annotation-button', className="ms-auto", n_clicks=0),
                dbc.Button("Cancel", id='cancel-annotation-button', color="secondary", n_clicks=0)
            ])
        ]
    )
])