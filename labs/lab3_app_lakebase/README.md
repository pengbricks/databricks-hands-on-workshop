# Lab 3: Databricks App serving: a Genie chat app on Lakebase

**Time:** 40 minutes

The app in `app/` is a chat window on the Genie Agent you built in Lab 2. It sends each question to the agent, shows the answer with the SQL Genie ran, and saves the question and answer to a Lakebase Postgres table. It has a web page and an API under `/api`.

| File | What it does |
|---|---|
| `app/app.py` | FastAPI app with two routes: `POST /api/ask` and `GET /api/history`. Two functions are left for you: `ask_genie()` and `save_turn()` |
| `app/index.html` | The page, with a **Chat** tab and a **Use in an API** tab |
| `app/app.yaml` | Start command, and two environment variables read from the app's resources |
| `app/requirements.txt` | Postgres driver, Databricks SDK, FastAPI |


> **Short on time?** Run `see-it-run/03_lab3_see_it_run` instead. It does every step of this lab for you. See [see-it-run](../../see-it-run/README.md).

## Steps

1. Open **Lakebase Postgres** from the app switcher. Select **Autoscaling**, click **New project**, and name it `workshop`. The project comes with a `production` branch and a `databricks_postgres` database.
2. Open **Databricks Apps** from the app switcher. Click **+ Create app** > **Create a custom app** and name it `admissions-chat`.
3. In **App resources**, click **+ Add resource** > **Database**. Pick the `workshop` project, the `production` branch, and the `databricks_postgres` database. Keep the permission **Can connect and create** and the resource key `postgres`.
4. Click **+ Add resource** > **Genie Agent**. Pick the agent you created in Lab 2. Set the permission to **Can run** and the resource key to `genie`.
5. Create the app. On the app page, click **Deploy** > **From workspace** and set **Source code path** to `labs/lab3_app_lakebase/app` in your Git folder.
6. Let the app read your tables. Genie runs each query as the app's service principal, so the service principal needs the same access you have. Copy the service principal's ID from the app page (**Authorization** tab), then run this in the SQL editor with the ID in place of `<id>`:

   ```sql
   GRANT USE CATALOG ON CATALOG workspace TO `<id>`;
   GRANT USE SCHEMA, SELECT ON SCHEMA workspace.workshop TO `<id>`;
   ```

7. Open the app's URL and ask a question. The answer is `TODO 1`, and the page shows `0 questions saved in Lakebase`.
8. In `app/app.py`, write `ask_genie()` (TODO 1). Deploy again and ask *Which institutions are the most selective?* The answer uses the definition of "selective" you gave the agent in Lab 2. Open **SQL Genie ran** to see the query.
9. Ask a follow-up, such as *Only public institutions*. The app sends the conversation's ID, so Genie keeps the context.
10. Write `save_turn()` (TODO 2). Deploy again and ask two more questions. The page now lists them under **questions saved in Lakebase**.
11. In **Lakebase Postgres**, open the SQL Editor on the `production` branch and run `SELECT question, answer FROM workshop_app.chats;`.

### Fork the database

A Lakebase branch is a copy-on-write fork of the database. It starts with the parent's data and schema, and changes on the branch stay on the branch.

12. In **Lakebase Postgres**, open the `workshop` project, then **Branches** > **Create branch**. Name it `dev`, keep **Branch data and schema**, set **Auto-delete** to **After 1 day**, and click **Create**.
13. Open the SQL Editor on the `dev` branch. Run `SELECT count(*) FROM workshop_app.chats;`. The branch has the history you saved in production.
14. On `dev`, run `DELETE FROM workshop_app.chats;`.
15. Switch the SQL Editor to `production` and run the count again. Reload the app. Your history is still there.

### Call the app's API

16. Open the **Use in an API** tab. Follow it to get a token, then ask a question with curl or Postman and reload the page. The question you asked through the API is in the history. This step needs the Databricks CLI on your laptop.

## Done when

The app answers a question through your Genie Agent, lists your questions from Lakebase, the history survived the delete on `dev`, and the app shows a question you asked through the API.

## If stuck

- TODO 1 or TODO 2 does not work: deploy from `completed/lab3_app_lakebase/app`.
- The app says `Genie did not answer`: check the grant in step 6, and that the resource key is `genie`.
- Do not delete the `workshop` project during the session. A deleted project keeps its name, and Free Edition allows one project per account.
- The app shows another error: open the **Logs** tab on the app page. A missing resource key (`postgres` or `genie`) is the usual cause.

## How the app reaches each resource

| Resource | Key | What the app gets | Used in |
|---|---|---|---|
| Lakebase database | `postgres` | `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGSSLMODE`, and `LAKEBASE_ENDPOINT` through `valueFrom` | `connect()` |
| Genie Agent | `genie` | `GENIE_SPACE_ID` through `valueFrom`, the agent's ID | `ask_genie()` |

The app runs as its own service principal. Adding a resource grants the service principal access to that resource only. The tables the agent queries are a separate grant, which is step 6.

Free Edition allows three apps and one Lakebase project per account, and stops an app 24 hours after its last start or deploy. Restart it from the app page.

A call to the API needs a Databricks OAuth token and **Can use** permission on the app. You have both as the app's creator.

Docs: [Add a Genie Agent resource to an app](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/genie), [Add a Lakebase resource to an app](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/lakebase), [Connect to an app's API with a token](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/connect-local), [Deploy an app](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/deploy)
