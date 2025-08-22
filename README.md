# Interactive COVID-19 Analytics Dashboard

This project is a comprehensive, full-stack data analytics application designed to visualize and analyze the global COVID-19 pandemic.

## Key Features

*   **Global KPI Dashboard:** At-a-glance summary of the worldwide pandemic status.
*   **Country-Specific Analysis:** A multi-tab interface to explore detailed metrics for any selected country, including time-series charts, predictive forecasts, and pattern recognition.
*   **Global Cluster Analysis:** A choropleth world map that groups countries into clusters based on the similarity of their pandemic outcomes.
*   **Data Augmentation:** The primary Snowflake dataset is augmented with demographic data from an external source (Kaggle), which is automatically loaded into Snowflake on first run.
*   **Interactive Annotations:** Users can click on data points to add comments, which are stored in a MongoDB database.

## Technologies Used

*   **Data Warehouse:** Snowflake
*   **Backend & API:** Python with **FastAPI**
*   **Frontend Dashboard:** Python with **Dash by Plotly** & **Dash Bootstrap Components**
*   **NoSQL Database:** **MongoDB**
*   **Data Analysis & ML:** Pandas, Scikit-learn, Statsmodels
*   **Containerization:** **Docker** & **Docker Compose**

---

##  Prerequisites

Before you begin, ensure you have the following installed and configured on your system (local machine or virtual machine):

1.  **Docker & Docker Compose:** The application runs in containers. [Install Docker Desktop](https://www.docker.com/products/docker-desktop/) is the easiest way to get both.
2.  **A Snowflake Account:** The application requires a live connection to a Snowflake account. A [30-day free trial](https://signup.snowflake.com/) is available.
3.  **A MongoDB Atlas Account:** The annotation feature requires a connection to a MongoDB cluster. A [free M0 cluster](https://www.mongodb.com/cloud/atlas/register) is sufficient.

---

## 🚀 How to Run the Project

This application is distributed as a set of configuration files that pull a pre-built image from Docker Hub. No source code compilation is required.

### 1. Download and Prepare Project Files

1.  Clone this repository (or download and unzip the archive).
2.  Navigate into the unzipped folder. You should see the following files:
    *   `docker-compose.yml`
    *   `Dockerfile` (for API and dashboard services)
    *   `.env.example`
    *   `world-countries-2023.csv`
    *   `README.md` (this file)

### 2. Configure Your Environment Variables

This is the most important step for connecting the application to your databases.

1.  Make a copy of the `.env.example` file and rename it to `.env`.
2.  Open the `.env` file with a text editor and fill in your **own credentials** for Snowflake and MongoDB.

    ```env
    # .env file

    # --- Snowflake Credentials ---
    SNOWFLAKE_USER="your_snowflake_username"
    SNOWFLAKE_PASSWORD="your_snowflake_password"
    SNOWFLAKE_ACCOUNT="your_account_identifier" # e.g., xy12345-abc26561
    SNOWFLAKE_WAREHOUSE="warehouse_name"
    SNOWFLAKE_DATABASE="your_covid19_database_name" COVID19 Epidemiological database from Starschema name here default (COVID19-EPIDEMIOLOGICAL-DATA)
    SNOWFLAKE_DEMOGRAPHICS_DATABASE="your_demographics_database_name" (if I have shared it with you put the shared database name here otherwise it will load from "world-data-2023.csv"

    # --- MongoDB Credentials ---
    # Paste your full connection string from MongoDB Atlas.
    # IMPORTANT: Remember to replace <password> with your actual database user password.
    MONGODB_CONNECTION_STRING="mongodb+srv://your_user:<password>@your_cluster_url..."
    ```

### 3. Initial Data Setup on Snowflake

You only need to do this once per Snowflake account.

*   Log in to your Snowflake account.
*   Navigate to the **Marketplace**.
*   Search for and "Get" the **"Starschema COVID-19 Epidemiological Data"** dataset.
*   Put the database name in .env file next to SNOWFLAKE_DATABASE

If you have shared demographics database, put its name next to SNOWFLAKE_DEMOGRAPHICS_DATABASE

### 4. Build and Run the Application

With Docker running and your `.env` file configured, you can start the entire application.

1.  Open a terminal in the directory containing the `docker-compose.yml` file.
2.  Run the following command to build the image and run the application in the background:

    ```bash
    docker-compose up --build
    ```

**What this command does:**
1.  Builds images for services.
2.  Starts a temporary `db-loader` container that uses the image to run a script, creating a demographics database in your Snowflake account if you don't have one and uploading the demographic data from `world-countries-2023.csv`.
3.  Once the loader finishes, it starts the `api` and `dashboard` containers.

---

## Accessing the Application

*   **Interactive Dashboard:**
    *   Open your web browser and navigate to: **`http://localhost:8050`**
    *   (If running on a remote VM, replace `localhost` with the VM's public IP address).

*   **API Documentation (Swagger UI):**
    *   To explore the backend API, navigate to: **`http://localhost:8000/docs`**

## Managing the Application

*   **To view the live logs** from all running containers:
    ```bash
    docker-compose logs -f
    ```
    (Press `Ctrl+C` to stop viewing the logs; the application will keep running).

*   **To stop and remove** all application containers and networks:
    ```bash
    docker-compose down
    ```
