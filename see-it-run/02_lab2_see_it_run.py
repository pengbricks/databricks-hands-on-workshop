# Databricks notebook source
# MAGIC %md
# MAGIC # See it run: Lab 2, Genie Agent
# MAGIC
# MAGIC Run this notebook instead of building the Genie Agent by hand. It:
# MAGIC
# MAGIC 1. Checks that the Lab 1 tables exist.
# MAGIC 2. Creates the Genie Agent **College admissions** on `admissions_prepared` and `admissions_by_state`, or updates it, with the completed instruction (the definition of *selective*), an example query, and the starter questions.
# MAGIC 3. Asks it *Which institutions are the most selective?* and shows the answer and the SQL it ran.
# MAGIC
# MAGIC Click **Run all**. Then open the agent from the link at the bottom and ask your own questions.

# COMMAND ----------

import json, time, uuid
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
CATALOG, SCHEMA, TITLE = "workspace", "workshop", "College admissions"
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
repo = notebook_path.rsplit("/see-it-run/", 1)[0]

def read(path):
    return open(f"/Workspace{repo}/{path}").read()

# COMMAND ----------

# MAGIC %md ## 1. Check the Lab 1 tables

# COMMAND ----------

for t in ["admissions_prepared", "admissions_by_state"]:
    if not spark.catalog.tableExists(f"{CATALOG}.{SCHEMA}.{t}"):
        raise RuntimeError(f"{CATALOG}.{SCHEMA}.{t} does not exist yet. Run see-it-run/01_lab1_see_it_run first.")
print("Lab 1 tables are in place.")

# COMMAND ----------

# MAGIC %md ## 2. Create or update the Genie Agent

# COMMAND ----------

def sid(*parts):
    return uuid.uuid5(uuid.NAMESPACE_URL, "|".join(parts)).hex

def sql_lines(sql):
    lines = sql.strip().split("\n")
    return [line + "\n" for line in lines[:-1]] + [lines[-1]]

instruction = read("completed/lab2_genie_agent/instructions.txt").strip()
example_sql = "\n".join(l for l in read("completed/lab2_genie_agent/example_queries.sql").splitlines() if not l.startswith("--")).strip().rstrip(";")
starters = ["Which states received the most applications in 2022?",
            "How did the national admit rate change from 2019 to 2022?",
            "Which institutions are the most selective?"]
question = "Which institutions are the most selective?"

space = {
    "version": 2,
    "config": {"sample_questions": sorted([{"id": sid("sample", q), "question": [q]} for q in starters], key=lambda x: x["id"])},
    "data_sources": {"tables": [{"identifier": f"{CATALOG}.{SCHEMA}.{t}"} for t in sorted(["admissions_by_state", "admissions_prepared"])]},
    "instructions": {
        "text_instructions": [{"id": sid("text", instruction), "content": [instruction]}],
        "example_question_sqls": [{"id": sid("example", question), "question": [question], "sql": sql_lines(example_sql)}],
    },
}

warehouse_id = next(iter(w.warehouses.list())).id
body = {"title": TITLE, "description": "IPEDS admissions, 2019 to 2023, from the Lab 1 pipeline.",
        "warehouse_id": warehouse_id, "serialized_space": json.dumps(space)}

def spaces():
    out, token = [], None
    while True:
        page = w.api_client.do("GET", "/api/2.0/genie/spaces", query={"page_token": token} if token else None)
        out += page.get("spaces", [])
        token = page.get("next_page_token")
        if not token:
            return out

match = [s for s in spaces() if s.get("title") == TITLE]
if match:
    space_id = match[0]["space_id"]
    w.api_client.do("PATCH", f"/api/2.0/genie/spaces/{space_id}", body=body)
    print(f"Updated Genie Agent {TITLE}: {space_id}")
else:
    space_id = w.api_client.do("POST", "/api/2.0/genie/spaces", body=body)["space_id"]
    print(f"Created Genie Agent {TITLE}: {space_id}")

# COMMAND ----------

# MAGIC %md ## 3. Ask it a question

# COMMAND ----------

start = w.api_client.do("POST", f"/api/2.0/genie/spaces/{space_id}/start-conversation", body={"content": question})
conv, msg = start["conversation_id"], start["message_id"]
for _ in range(60):
    m = w.api_client.do("GET", f"/api/2.0/genie/spaces/{space_id}/conversations/{conv}/messages/{msg}")
    if m.get("status") in ("COMPLETED", "FAILED", "CANCELLED"):
        break
    time.sleep(3)
print("Status:", m.get("status"))
for a in m.get("attachments", []):
    if a.get("text"):
        print("\nAnswer:", a["text"].get("content"))
    if a.get("query"):
        print("\nSQL Genie ran:\n" + a["query"].get("query", ""))

host = w.config.host.rstrip("/")
displayHTML(f'<p>Done. <a href="{host}/genie/rooms/{space_id}" target="_blank">Open the Genie Agent</a> and ask your own question.</p>')
