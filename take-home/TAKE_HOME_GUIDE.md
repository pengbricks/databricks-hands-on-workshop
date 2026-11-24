# Take-home guide: build a data-grounded agent on Databricks

This guide takes you through the whole workshop on your own, start to finish. You need a free Databricks account, a GitHub account, and about two and a half hours.

You build three things on public U.S. college admissions data:

| Lab | You build | Time |
|---|---|---|
| 1. Data ingestion | A pipeline that loads the yearly admissions files, joins them to the institution directory, checks data quality, and runs on a schedule | 35 min |
| 2. Genie | A Genie Agent that answers questions in plain language on the tables the pipeline built | 25 min |
| 3. App serving | A chat app on your Genie Agent that saves each question and answer to a Lakebase Postgres database and exposes an API | 40 min |

A short governance walk-through follows: who owns your tables, who can read them, and where their data came from.

Short on time? Each lab has a notebook in `see-it-run/` that does the lab for you. See [The easy button](#the-easy-button-see-it-run).

Everything lives in one public repository: **github.com/pengbricks/databricks-hands-on-workshop**

## The data

The data is a column subset of the public NCES Integrated Postsecondary Education Data System (IPEDS): applicants, admitted, and enrolled students for about 2,000 institutions a year, 2019 to 2023, plus the 2023 institution directory. The files ship in the repository, so you do not download anything. `setup/data/README.md` lists every column.

## Before you start

1. **A Databricks Free Edition account.** Sign up with a personal email at `https://login.databricks.com/?intent=CE_SIGN_UP` and check that you can sign in. Free Edition is for non-commercial use. Do not use it for client work.
2. **A personal GitHub account.** A company-managed account often cannot link to personal repositories.
3. **Optional, for the API step in Lab 3:** the Databricks CLI on your laptop. See `https://docs.databricks.com/aws/en/dev-tools/cli/install`.

### Free Edition limits that matter here

- A daily usage quota. Past it, compute is off until the next day, so spread the labs over two sittings if you hit it.
- One active pipeline per pipeline type, and one SQL warehouse.
- Three apps per account. An app stops 24 hours after its last start or deploy. Restart it from the app page.
- One Lakebase project per account.

---

## Setup (about 35 minutes)

1. Sign in to your Free Edition workspace.
2. Find these in the sidebar: **Catalog**, **SQL Editor**, **Workspace**, **Jobs & Pipelines**, and **Genie Agents**. Find **Databricks Apps** and **Lakebase Postgres** in the app switcher.
3. Link GitHub. Click your user icon, then **Settings** > **Linked accounts** > **Add Git credential**. Choose **GitHub**, select **Link Git account**, click **Link**, then **Authorize Databricks** on the GitHub page. Install the Databricks GitHub app on your account when asked. If this step fails, skip it: the repository is public and clones without a linked account.
4. Go to **Workspace** and click **Create** > **Git folder**. Paste the address below, keep GitHub as the provider, and click **Create Git folder**.

    ```
    https://github.com/pengbricks/databricks-hands-on-workshop.git
    ```

    To keep your own changes, fork the repository to your GitHub account first and paste your fork's address instead. You can push to your fork. A Git folder cloned from this repository can't push back to it.

5. In the Git folder, open `setup/00_create_workshop_data` and click **Run all**. It creates the schema `workspace.workshop` and the volume `raw`, and copies the raw files every lab reads into the volume.
6. Open `setup/01_first_queries` and run it.

**Done when** `01_first_queries` shows four admissions files in the volume and returns rows from them.

---

## Lab 1: Data ingestion (about 35 minutes)

You build a pipeline with Spark Declarative Pipelines on Lakeflow. It produces four datasets from the files in `/Volumes/workspace/workshop/raw/`:

| Layer | Dataset | Type | What it does |
|---|---|---|---|
| Bronze | `admissions_raw` | Streaming table | Loads the admissions files incrementally, one file per survey year |
| Bronze | `institutions` | Materialized view | Loads the institution directory and decodes the control code |
| Silver | `admissions_prepared` | Materialized view | Joins the two, names the columns, adds admit and yield rates, and applies three data quality expectations |
| Gold | `admissions_by_state` | Materialized view | Totals applicants, admitted, and enrolled by state and year |

### Steps

1. In the sidebar, click **New** > **ETL pipeline**. Name it `admissions_pipeline`.
2. Next to the name, set the default catalog to `workspace` and the schema to `workshop`.
3. Open the menu next to **Use sample code** and choose **Add existing source code**. Select `labs/lab1_lakeflow_pipeline/transformations/admissions_pipeline.sql` in your Git folder.
4. Read steps 1 and 2 in the file. Then write steps 3 and 4 where the `TODO` comments are:
    - **Step 3, `admissions_prepared`:** left join `admissions_raw` to `institutions` on `UNITID = unit_id`. Return `unit_id`, `year`, `institution_name`, `state`, `control`, `applicants` (`APPLCN`), `admitted` (`ADMSSN`), and `enrolled` (`ENRLT`). Add `admit_rate = try_divide(ADMSSN, APPLCN)` and `yield_rate = try_divide(ENRLT, ADMSSN)`. The comments in the file list the three expectations.
    - **Step 4, `admissions_by_state`:** one row per state and year from `admissions_prepared`, with a count of institutions, the sums of applicants, admitted, and enrolled, and `admit_rate = try_divide(SUM(admitted), SUM(applicants))`. Leave out rows where `state` is NULL.
5. Click **Run pipeline** and watch the four datasets build in the graph.
6. Click `admissions_prepared` in the graph and read the expectation results. Some institutions reported no applicants, and some that reported in 2019 are no longer in the 2023 directory.
7. Open `labs/lab1_lakeflow_pipeline/explorations/explore_admissions` and run it.
8. Run `setup/02_land_more_files` to land the 2023 file, then run the pipeline again. `admissions_raw` reads only the 1,972 new rows, not all 9,944.
9. In the pipeline editor, click **Schedule**. Keep the default of once a day and click **Create**. Pause the schedule afterwards if you want to save your daily quota.

Optional: change `has_applicants` to `EXPECT (applicants > 0) ON VIOLATION DROP ROW`, run the pipeline, and compare the row count of `admissions_prepared`.

**Done when** `workspace.workshop` holds the four tables and **Jobs & Pipelines** lists a scheduled job.

### If stuck

- **Add existing source code** is not offered: set the `my_transformation` file to **SQL** and paste in the contents of `transformations/admissions_pipeline.sql`.
- Steps 3 and 4 do not run: paste `completed/lab1_lakeflow_pipeline/transformations/admissions_pipeline.sql` over your file.
- The pipeline does not run at all: run `completed/lab1_lakeflow_pipeline/build_tables_without_pipeline`. It builds the same four tables so you can do Labs 2 and 3.

### If you come from an ETL tool

| You are used to | In this lab |
|---|---|
| A mapping that moves and reshapes data | A dataset definition in SQL |
| A lookup that decodes a code | A `CASE` expression or a join in the dataset definition |
| A session or task that runs a mapping | A pipeline update |
| A workflow with a schedule | A Lakeflow Job with a schedule |
| Data quality rules in a separate tool | Expectations in the dataset definition |

Docs: `https://docs.databricks.com/aws/en/getting-started/data-pipeline-get-started`

---

## Lab 2: Genie (about 25 minutes)

Genie Agents were formerly called Genie Spaces.

### Steps

1. Click **Genie Agents** in the sidebar, then **New**.
2. Choose `workspace.workshop.admissions_prepared` and `workspace.workshop.admissions_by_state`, then click **Create**. Read the table descriptions and example queries Genie Code proposes and accept the ones that are right.
3. Ask these three questions and note which answers are wrong or vague:
    1. Which states received the most applications in 2022?
    2. How did the national admit rate change from 2019 to 2022?
    3. Which institutions are the most selective?
4. Open **Configure**. Write an instruction that defines "selective" and says which year to use when a question names none. For this workshop, selective means an admit rate below 25% with at least 5,000 applicants.
5. Add one example query that lists the selective institutions in the latest year.
6. Ask the same three questions again and compare the answers.

**Done when** question 3 gets the same answer every time you ask it.

### If stuck

Copy the instruction from `completed/lab2_genie_agent/instructions.txt` and the query from `completed/lab2_genie_agent/example_queries.sql`.

Docs: `https://docs.databricks.com/aws/en/genie/set-up`

---

## Lab 3: App serving (about 40 minutes)

The app in `labs/lab3_app_lakebase/app/` is a chat window on the Genie Agent you built in Lab 2. It sends each question to the agent, shows the answer with the SQL Genie ran, and saves the question and answer to a Lakebase Postgres table. It has a web page and an API under `/api`.

| File | What it does |
|---|---|
| `app.py` | FastAPI app with two routes, `POST /api/ask` and `GET /api/history`. You write two functions: `ask_genie()` and `save_turn()` |
| `index.html` | The page, with a **Chat** tab and a **Use in an API** tab |
| `app.yaml` | The start command, and two environment variables read from the app's resources |
| `requirements.txt` | Postgres driver, Databricks SDK, FastAPI |

### Create the database and the app

1. Open **Lakebase Postgres** from the app switcher. Select **Autoscaling**, click **New project**, and name it `workshop`. The project comes with a `production` branch and a `databricks_postgres` database.
2. Open **Databricks Apps** from the app switcher. Click **+ Create app** > **Create a custom app** and name it `admissions-chat`.
3. In **App resources**, click **+ Add resource** > **Database**. Pick the `workshop` project, the `production` branch, and the `databricks_postgres` database. Keep the permission **Can connect and create** and the resource key `postgres`.
4. Click **+ Add resource** > **Genie Agent**. Pick the agent from Lab 2. Set the permission to **Can run** and the resource key to `genie`.
5. Create the app. On the app page, click **Deploy** > **From workspace** and set **Source code path** to `labs/lab3_app_lakebase/app` in your Git folder.
6. Let the app read your tables. Genie runs each query as the app's service principal, so the service principal needs the same access you have. Copy its ID from the app page (**Authorization** tab) and run this in the SQL editor, with the ID in place of `<id>`:

    ```sql
    GRANT USE CATALOG ON CATALOG workspace TO `<id>`;
    GRANT USE SCHEMA, SELECT ON SCHEMA workspace.workshop TO `<id>`;
    ```

### Write the two functions

1. Open the app's URL and ask a question. The answer reads `TODO 1`, and the page shows `0 questions saved in Lakebase`.
2. In `app.py`, write `ask_genie()` (TODO 1). The comments in the function give the calls: read the agent's ID from `GENIE_SPACE_ID`, start a conversation (or continue one when a `conversation_id` is passed), and collect the text and query attachments from the answer. Deploy again and ask *Which institutions are the most selective?* The answer uses your Lab 2 definition of selective. Open **SQL Genie ran** to see the query.
3. Ask a follow-up, such as *Only public institutions*. The app sends the conversation's ID, so Genie keeps the context.
4. Write `save_turn()` (TODO 2): insert one row into `workshop_app.chats` with the question, answer, SQL, and conversation ID, and return the new row's ID. Deploy again and ask two more questions. They appear under **questions saved in Lakebase**.
5. In **Lakebase Postgres**, open the SQL Editor on the `production` branch and run `SELECT question, answer FROM workshop_app.chats;`.

### Fork the database

A Lakebase branch is a copy-on-write fork of the database. It starts with the parent's data and schema, and changes on the branch stay on the branch.

1. In the `workshop` project, open **Branches** > **Create branch**. Name it `dev`, keep **Branch data and schema**, set **Auto-delete** to **After 1 day**, and click **Create**.
2. Open the SQL Editor on `dev` and run `SELECT count(*) FROM workshop_app.chats;`. The branch has the history you saved in production.
3. On `dev`, run `DELETE FROM workshop_app.chats;`.
4. Switch the SQL Editor to `production` and count again, then reload the app. Your history is still there.

### Call the app's API

1. Open the **Use in an API** tab and follow it to get a token. Ask a question with curl or Postman, then reload the page. The question you asked through the API is in the history. This step needs the Databricks CLI.

**Done when** the app answers through your Genie Agent, lists your questions from Lakebase, the history survived the delete on `dev`, and the app shows a question you asked through the API.

### If stuck

- TODO 1 or TODO 2 does not work: deploy from `completed/lab3_app_lakebase/app`.
- The app says `Genie did not answer`: check the grant in step 6 of **Create the database and the app**, and that the resource key is `genie`.
- Another error: open the **Logs** tab on the app page. A missing resource key (`postgres` or `genie`) is the usual cause.
- Do not delete the `workshop` Lakebase project. A deleted project keeps its name, and Free Edition allows one project per account.

Docs: `https://docs.databricks.com/aws/en/dev-tools/databricks-apps/genie`, `https://docs.databricks.com/aws/en/dev-tools/databricks-apps/lakebase`, `https://docs.databricks.com/aws/en/dev-tools/databricks-apps/deploy`

---

## Governance (about 10 minutes)

Open `labs/governance/walk_the_governance` and follow it.

1. In **Catalog**, open `workspace` > `workshop` and click `admissions_prepared`.
2. On the **Permissions** tab, read the owner and the grants.
3. On the **Lineage** tab, click **See Lineage Graph**. Follow the table back to `admissions_raw` and `institutions`, and forward to `admissions_by_state`.
4. Run the notebook's SQL cells: `DESCRIBE TABLE EXTENDED` shows the owner, and `SHOW GRANTS` shows who can read the table.

**Done when** you can name the owner of `admissions_prepared`, who can read it, and the pipeline that built it.

---

## The easy button: see it run

Each lab has a notebook in `see-it-run/` that builds the lab for you. Open one in your Git folder and click **Run all**. Run them in order, because each one uses what the one before it built.

| Notebook | What it does | Time |
|---|---|---|
| `01_lab1_see_it_run` | Lands the raw files if needed, creates `admissions_pipeline` from the completed SQL, runs it, lands the 2023 file and runs it again, and adds a daily schedule (paused) | About 5 min |
| `02_lab2_see_it_run` | Creates the Genie Agent **College admissions** with the definition of selective and an example query, then asks it a question | About 2 min |
| `03_lab3_see_it_run` | Creates the Lakebase project `workshop`, creates and deploys `admissions-chat` with the database and the Genie Agent as resources, and grants the app access | About 5 min |

Each notebook is safe to rerun and reuses anything it already created. If you started a lab by hand under a different name, delete your version first, or the two can collide on the same tables.

---

## Clean up

Free Edition stops an app 24 hours after its last start, but a pipeline schedule keeps running. Clean up when you finish:

- **Pipeline schedule:** in **Jobs & Pipelines**, pause or delete the `admissions_pipeline` job.
- **App:** stop `admissions-chat` from its app page, or delete it to free one of your three app slots.
- **Lakebase:** delete the `dev` branch if it is still there. Keep the `workshop` project if you might come back, since a deleted project's name stays taken.
- **Tables:** `DROP SCHEMA workspace.workshop CASCADE;` removes the tables and the volume. Run `setup/00_create_workshop_data` again to start over.

## Keep going

The `reference-guides/` folder holds twelve guides that go further than the labs. They are reference material for a full Databricks workspace, not Free Edition labs:

| Area | Guides |
|---|---|
| After Lab 1 | Transformation patterns, Batch and streaming ingestion, Orchestration patterns |
| After Lab 2 | Genie Agents, Genie Code, Metric views |
| Governance | Access management, Row and column security, Lineage and drift detection |
| Client projects | Workspaces and catalogs across dev, test, stage, and prod; Compute and capacity management; Legacy workload migration |

When a step here does not match what you see, the linked documentation page is the authority. The product changes faster than any guide.
