import os
import time
from datetime import timedelta
from pathlib import Path
from typing import Optional

import psycopg
from databricks.sdk import WorkspaceClient
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="Admissions chat")

# The app runs as its own service principal. The SDK picks up its credentials.
w = WorkspaceClient()

MAX_ROWS = 50

_token = {"value": None, "expires": 0.0}


def database_token():
    """A Postgres password for the service principal. Valid for one hour, reused for 45 minutes."""
    if time.time() > _token["expires"]:
        credential = w.postgres.generate_database_credential(endpoint=os.environ["LAKEBASE_ENDPOINT"])
        _token.update(value=credential.token, expires=time.time() + 2700)
    return _token["value"]


def connect():
    # PGHOST, PGPORT, PGDATABASE, PGUSER, and PGSSLMODE come from the Database resource.
    return psycopg.connect(
        host=os.environ["PGHOST"],
        port=os.environ.get("PGPORT", "5432"),
        dbname=os.environ["PGDATABASE"],
        user=os.environ["PGUSER"],
        password=database_token(),
        sslmode=os.environ.get("PGSSLMODE", "require"),
        autocommit=True,
    )


def read_history():
    with connect() as conn:
        conn.execute("CREATE SCHEMA IF NOT EXISTS workshop_app")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS workshop_app.chats (
                id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                sql_text TEXT,
                conversation_id TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        rows = conn.execute(
            "SELECT id, question, answer, sql_text, conversation_id, created_at "
            "FROM workshop_app.chats ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
    return [
        {"id": i, "question": q, "answer": a, "sql": s, "conversation_id": c, "created_at": t.isoformat()}
        for i, q, a, s, c, t in rows
    ]


def ask_genie(question, conversation_id=None):
    """Ask the Genie Agent one question. Pass conversation_id to ask a follow-up."""
    result = {"answer": "", "sql": None, "columns": [], "rows": [], "conversation_id": conversation_id}

    # TODO 1: ask the Genie Agent and fill in result.
    # 1. Read the agent's ID: space_id = os.environ["GENIE_SPACE_ID"]
    # 2. Send the question and wait for the answer:
    #        wait = timedelta(seconds=120)
    #        if conversation_id:
    #            message = w.genie.create_message_and_wait(space_id, conversation_id, question, timeout=wait)
    #        else:
    #            message = w.genie.start_conversation_and_wait(space_id, question, timeout=wait)
    #        result["conversation_id"] = message.conversation_id
    # 3. Genie answers with attachments: text, or a SQL query with its result.
    #    One message can hold several texts: the answer, then a clarifying question.
    #        texts = []
    #        for attachment in message.attachments or []:
    #            if attachment.text and attachment.text.content:
    #                texts.append(attachment.text.content)
    #            if attachment.query and attachment.query.query:
    #                result["sql"] = attachment.query.query
    #                data = w.genie.get_message_attachment_query_result(
    #                    space_id, message.conversation_id, message.message_id, attachment.attachment_id
    #                ).statement_response
    #                result["columns"] = [column.name for column in data.manifest.schema.columns]
    #                result["rows"] = (data.result.data_array or [])[:MAX_ROWS]
    #        result["answer"] = "\n\n".join(texts)
    #    Then delete the TODO line below.
    result["answer"] = "TODO 1: ask_genie() does not call the Genie Agent yet."
    return result


def save_turn(question, result):
    """Save one question and its answer to Lakebase and return the new row's id."""
    # TODO 2: insert one row into workshop_app.chats and return its id.
    # Use connect() the way read_history() does, and pass the values as parameters:
    #     row = conn.execute(
    #         "INSERT INTO workshop_app.chats (question, answer, sql_text, conversation_id) "
    #         "VALUES (%s, %s, %s, %s) RETURNING id",
    #         (question, result["answer"], result["sql"], result["conversation_id"]),
    #     ).fetchone()
    # Return row[0].
    return None


class Question(BaseModel):
    question: str
    conversation_id: Optional[str] = None


@app.get("/", response_class=HTMLResponse)
def page():
    return (Path(__file__).parent / "index.html").read_text()


@app.get("/api/info")
def api_info():
    return {"workspace_host": w.config.host}


@app.get("/api/history")
def api_history():
    return read_history()


@app.post("/api/ask")
def api_ask(new: Question):
    try:
        result = ask_genie(new.question, new.conversation_id)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(502, f"Genie did not answer: {error}")
    result["id"] = save_turn(new.question, result)
    return result
