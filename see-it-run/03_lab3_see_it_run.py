# Databricks notebook source
# MAGIC %pip install -q "databricks-sdk>=0.81" "psycopg[binary]>=3.1"

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %md
# MAGIC # See it run: Lab 3, a Genie chat app on Lakebase
# MAGIC
# MAGIC Run this notebook instead of building the app by hand. It:
# MAGIC
# MAGIC 1. Creates the Lakebase project `workshop`, or reuses it, and makes sure its database is awake.
# MAGIC 2. Creates the app `admissions-chat` with two resources, the database and the Genie Agent from Lab 2, or updates it.
# MAGIC 3. Grants the app's service principal read access to the Lab 1 tables, and access to the chat schema in Postgres.
# MAGIC 4. Deploys the completed app from your Git folder and prints its URL.
# MAGIC
# MAGIC Click **Run all**. It takes a few minutes. Then open the app and ask it a question.

# COMMAND ----------

import json, time
import psycopg
from databricks.sdk import WorkspaceClient
from databricks.sdk.service import apps, postgres
from databricks.sdk.service.postgres import FieldMask

w = WorkspaceClient()
CATALOG, SCHEMA, APP, PROJECT, GENIE_TITLE = "workspace", "workshop", "admissions-chat", "workshop", "College admissions"
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
repo = notebook_path.rsplit("/see-it-run/", 1)[0]
source = f"/Workspace{repo}/completed/lab3_app_lakebase/app"

# COMMAND ----------

# MAGIC %md ## 1. The Lakebase project

# COMMAND ----------

project_name = f"projects/{PROJECT}"
try:
    w.postgres.get_project(project_name)
    print(f"Reusing Lakebase project {PROJECT}")
except Exception:
    print(f"Creating Lakebase project {PROJECT} ...")
    w.postgres.create_project(postgres.Project(spec=postgres.ProjectSpec(display_name=PROJECT)), project_id=PROJECT).wait()

branch = f"{project_name}/branches/production"
endpoint = next(iter(w.postgres.list_endpoints(branch)))
if endpoint.status and endpoint.status.disabled:
    print("Waking the database endpoint ...")
    w.postgres.update_endpoint(endpoint.name, postgres.Endpoint(spec=postgres.EndpointSpec(disabled=False)),
                               update_mask=FieldMask(field_mask=["spec.disabled"])).wait()
database = next(iter(w.postgres.list_databases(branch))).name
print("Branch:", branch, "| database:", database)

# COMMAND ----------

# MAGIC %md ## 2. The app and its two resources

# COMMAND ----------

def genie_space_id():
    page = w.api_client.do("GET", "/api/2.0/genie/spaces")
    for s in page.get("spaces", []):
        if s.get("title") == GENIE_TITLE:
            return s["space_id"]
    raise RuntimeError(f"No Genie Agent named {GENIE_TITLE}. Run see-it-run/02_lab2_see_it_run first.")

resources = [
    apps.AppResource(name="postgres", postgres=apps.AppResourcePostgres(
        branch=branch, database=database, permission=apps.AppResourcePostgresPostgresPermission.CAN_CONNECT_AND_CREATE)),
    apps.AppResource(name="genie", genie_space=apps.AppResourceGenieSpace(
        name=GENIE_TITLE, space_id=genie_space_id(), permission=apps.AppResourceGenieSpaceGenieSpacePermission.CAN_RUN)),
]
try:
    app = w.apps.get(APP)
    app = w.apps.update(APP, apps.App(name=APP, resources=resources))
    print(f"Updated app {APP}")
except Exception as error:
    if "does not exist" not in str(error).lower() and "not found" not in str(error).lower():
        raise
    print(f"Creating app {APP} ... (this takes a minute or two)")
    app = w.apps.create(apps.App(name=APP, resources=resources)).result()
sp = app.service_principal_client_id
print("App service principal:", sp)

# COMMAND ----------

# MAGIC %md ## 3. Grants for the app's service principal

# COMMAND ----------

spark.sql(f"GRANT USE CATALOG ON CATALOG {CATALOG} TO `{sp}`")
spark.sql(f"GRANT USE SCHEMA, SELECT ON SCHEMA {CATALOG}.{SCHEMA} TO `{sp}`")
print(f"Granted read access on {CATALOG}.{SCHEMA}")

# If an earlier app created the chat schema, let this app use it too.
host = w.postgres.get_endpoint(endpoint.name).status.hosts.host
token = w.postgres.generate_database_credential(endpoint=endpoint.name).token
with psycopg.connect(host=host, port=5432, dbname="databricks_postgres", user=w.current_user.me().user_name,
                     password=token, sslmode="require", autocommit=True) as conn:
    if conn.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'workshop_app'").fetchone():
        conn.execute(f'GRANT USAGE, CREATE ON SCHEMA workshop_app TO "{sp}"')
        conn.execute(f'GRANT ALL ON ALL TABLES IN SCHEMA workshop_app TO "{sp}"')
        print("Granted the app access to the existing workshop_app schema")
    else:
        print("The app creates the workshop_app schema on first use")

# COMMAND ----------

# MAGIC %md ## 4. Deploy the completed app

# COMMAND ----------

# Free Edition stops idle apps. A stopped app has to be started before it takes a deployment.
compute = w.apps.get(APP).compute_status
state = compute.state if compute else None
if state == apps.ComputeState.STARTING:
    print("The app's compute is starting ...")
    w.apps.wait_get_app_active(APP)
elif state != apps.ComputeState.ACTIVE:
    print("Starting the app's compute ... (a minute or two)")
    w.apps.start(APP).result()

# Starting an app redeploys its last version. Wait for that, or any other deployment, to finish first.
def deployment_in_progress():
    a = w.apps.get(APP)
    for d in (a.pending_deployment, a.active_deployment):
        if d and d.status and d.status.state == apps.AppDeploymentState.IN_PROGRESS:
            return True
    return False

for _ in range(60):
    if not deployment_in_progress():
        break
    print("Waiting for a deployment already in progress ...")
    time.sleep(10)

print("Deploying from", source, "...")
deployment = w.apps.deploy(APP, apps.AppDeployment(source_code_path=source)).result()
print("Deployment:", deployment.status.state.value, "-", deployment.status.message)
url = w.apps.get(APP).url
displayHTML(f'<p>Done. <a href="{url}" target="_blank">Open {APP}</a> and ask: <em>Which institutions are the most selective?</em></p>')
