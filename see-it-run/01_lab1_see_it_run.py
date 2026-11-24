# Databricks notebook source
# MAGIC %md
# MAGIC # See it run: Lab 1, data ingestion
# MAGIC
# MAGIC Run this notebook instead of building the pipeline by hand. It does every Lab 1 step for you:
# MAGIC
# MAGIC 1. Checks that the setup notebook has landed the raw files, and runs it if not.
# MAGIC 2. Creates the Lakeflow pipeline `admissions_pipeline` from the completed SQL file, or reuses it.
# MAGIC 3. Runs the pipeline and shows the row counts of the four tables.
# MAGIC 4. Lands the 2023 file and runs the pipeline again, so you can see only the new rows arrive.
# MAGIC 5. Creates a daily schedule for the pipeline, paused so it does not use your quota.
# MAGIC
# MAGIC Click **Run all**. It takes a few minutes. When it finishes, open **Jobs & Pipelines** to see the pipeline graph and its expectation results.

# COMMAND ----------

import time
from databricks.sdk import WorkspaceClient
from databricks.sdk.service import jobs, pipelines

w = WorkspaceClient()
CATALOG, SCHEMA, NAME = "workspace", "workshop", "admissions_pipeline"

# The Git folder this notebook lives in, for example /Users/you@example.com/databricks-hands-on-workshop
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
repo = notebook_path.rsplit("/see-it-run/", 1)[0]
sql_file = f"{repo}/completed/lab1_lakeflow_pipeline/transformations/admissions_pipeline.sql"
print("Git folder:", repo)

# COMMAND ----------

# MAGIC %md ## 1. Make sure the raw files are in the volume

# COMMAND ----------

def admissions_files():
    try:
        return sorted(f.name for f in dbutils.fs.ls(f"/Volumes/{CATALOG}/{SCHEMA}/raw/admissions/"))
    except Exception:
        return []

if not admissions_files():
    print("No raw files yet. Running setup/00_create_workshop_data ...")
    dbutils.notebook.run(f"{repo}/setup/00_create_workshop_data", 1800)
print("Admissions files in the volume:", admissions_files())

# COMMAND ----------

# MAGIC %md ## 2. Create the pipeline, or reuse it

# COMMAND ----------

existing = [p for p in w.pipelines.list_pipelines(filter=f"name LIKE '{NAME}'") if p.name == NAME]
if existing:
    pipeline_id = existing[0].pipeline_id
    print(f"Reusing pipeline {NAME}: {pipeline_id}")
else:
    pipeline_id = w.pipelines.create(
        name=NAME,
        catalog=CATALOG,
        schema=SCHEMA,
        serverless=True,
        development=True,
        libraries=[pipelines.PipelineLibrary(file=pipelines.FileLibrary(path=sql_file))],
    ).pipeline_id
    print(f"Created pipeline {NAME}: {pipeline_id}")

# COMMAND ----------

def run_pipeline(label):
    update_id = w.pipelines.start_update(pipeline_id).update_id
    print(f"{label}: update {update_id} started")
    while True:
        state = w.pipelines.get_update(pipeline_id, update_id).update.state.value
        if state in ("COMPLETED", "FAILED", "CANCELED"):
            break
        time.sleep(10)
    print(f"{label}: {state}")
    if state != "COMPLETED":
        raise RuntimeError(f"The pipeline update ended in {state}. Open Jobs & Pipelines to see why.")

def counts():
    return {t: spark.table(f"{CATALOG}.{SCHEMA}.{t}").count()
            for t in ["admissions_raw", "institutions", "admissions_prepared", "admissions_by_state"]}

# COMMAND ----------

# MAGIC %md ## 3. Run the pipeline

# COMMAND ----------

run_pipeline("First run")
before = counts()
display(spark.createDataFrame(list(before.items()), "table string, rows long"))

# COMMAND ----------

# MAGIC %md ## 4. Land the 2023 file and run again
# MAGIC
# MAGIC The streaming table reads only the new file, so `admissions_raw` grows by about 2,000 rows instead of being rebuilt.

# COMMAND ----------

if "adm2023.csv" not in admissions_files():
    dbutils.notebook.run(f"{repo}/setup/02_land_more_files", 900)
run_pipeline("Second run")
after = counts()
display(spark.createDataFrame([(t, before[t], after[t]) for t in after], "table string, rows_before long, rows_after long"))

# COMMAND ----------

# MAGIC %md ## 5. Schedule it
# MAGIC
# MAGIC A Lakeflow Job runs the pipeline once a day. The schedule is created **paused** so it does not use your Free Edition quota; unpause it in **Jobs & Pipelines** if you want it to run.

# COMMAND ----------

JOB = f"{NAME} daily"
job = next((j for j in w.jobs.list(name=JOB)), None)
if job is None:
    job_id = w.jobs.create(
        name=JOB,
        tasks=[jobs.Task(task_key="refresh", pipeline_task=jobs.PipelineTask(pipeline_id=pipeline_id))],
        schedule=jobs.CronSchedule(quartz_cron_expression="0 0 6 * * ?", timezone_id="America/Denver",
                                   pause_status=jobs.PauseStatus.PAUSED),
    ).job_id
    print(f"Created job {JOB}: {job_id}")
else:
    job_id = job.job_id
    print(f"Reusing job {JOB}: {job_id}")

host = w.config.host.rstrip("/")
displayHTML(f'<p>Done. <a href="{host}/pipelines/{pipeline_id}" target="_blank">Open the pipeline</a> · '
            f'<a href="{host}/jobs/{job_id}" target="_blank">Open the daily job</a></p>')
