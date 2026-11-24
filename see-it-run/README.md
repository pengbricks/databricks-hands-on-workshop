# See it run

Short on time? Each notebook here does one lab for you, so you can watch it work instead of building it by hand. Open a notebook in your Git folder and click **Run all**. Run them in order; each one uses what the one before it built.

| Notebook | Does | Time |
|---|---|---|
| `01_lab1_see_it_run` | Lands the raw files if needed, creates the Lakeflow pipeline `admissions_pipeline` from the completed SQL, runs it, lands the 2023 file and runs it again, and adds a daily schedule (paused) | About 5 minutes |
| `02_lab2_see_it_run` | Creates the Genie Agent **College admissions** with the definition of *selective* and an example query, then asks it a question | About 2 minutes |
| `03_lab3_see_it_run` | Creates the Lakebase project `workshop`, creates and deploys the app `admissions-chat` with the database and the Genie Agent as resources, and grants the app access | About 5 minutes |

Each notebook is safe to rerun. It reuses anything it already created.

If you started a lab by hand and then switch to the notebook, it reuses objects with the same names (`admissions_pipeline`, `College admissions`, `workshop`, `admissions-chat`). If you gave yours a different name, delete it first or the two can collide on the same tables.

The daily schedule is created paused so it does not use your Free Edition quota. Unpause it in **Jobs & Pipelines** if you want it to run.
