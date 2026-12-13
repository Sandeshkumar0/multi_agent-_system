"""Persistent, presentation-independent records for ResearchMind runs."""
import json
import os
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path

WORKFLOW = (
    ("search", "Search agent", "Find relevant sources", ()),
    ("reader", "Reader agent", "Read a relevant source", ("search",)),
    ("writer", "Writer", "Draft a research report", ("search", "reader")),
    ("critic", "Critic", "Review the report", ("writer",)),
)


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path=None):
        self.path = str(path or os.getenv("RESEARCH_DB_PATH", "researchmind.sqlite3"))
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, query TEXT NOT NULL, status TEXT NOT NULL, started_at TEXT NOT NULL, completed_at TEXT);
                CREATE TABLE IF NOT EXISTS nodes (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, stage TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL, dependencies TEXT NOT NULL, status TEXT NOT NULL, input TEXT, output TEXT, error TEXT, started_at TEXT, completed_at TEXT, duration_ms INTEGER, UNIQUE(run_id, stage));
                CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, node_id TEXT, type TEXT NOT NULL, timestamp TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS events_by_run ON events(run_id, id);
            ''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self, query):
        query = query.strip()
        if not query or len(query) > 2000:
            raise ValueError("Research topics must contain between 1 and 2,000 characters.")
        run_id = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            duplicate = db.execute("SELECT id FROM runs WHERE query=? AND status IN ('running', 'cancelling') LIMIT 1", (query,)).fetchone()
            if duplicate:
                raise ValueError('This research query is already running.')
            db.execute("INSERT INTO runs VALUES (?, ?, 'running', ?, NULL)", (run_id, query, now()))
            for stage, name, description, deps in WORKFLOW:
                db.execute("INSERT INTO nodes (id,run_id,stage,name,description,dependencies,status) VALUES (?,?,?,?,?,?,'pending')", (uuid.uuid4().hex, run_id, stage, name, description, json.dumps(deps)))
            self._event(db, run_id, None, "RUN_STARTED", {})
        return run_id

    @staticmethod
    def _event(db, run_id, node_id, kind, payload):
        db.execute("INSERT INTO events(run_id,node_id,type,timestamp,payload) VALUES (?,?,?,?,?)", (run_id, node_id, kind, now(), json.dumps(payload)))

    def start_node(self, run_id, stage, value):
        with self.connect() as db:
            node = db.execute("SELECT id FROM nodes WHERE run_id=? AND stage=?", (run_id, stage)).fetchone()
            changed = db.execute("UPDATE nodes SET status='running', input=?, started_at=? WHERE id=? AND EXISTS (SELECT 1 FROM runs WHERE id=? AND status='running')", (json.dumps(value), now(), node['id'], run_id))
            if changed.rowcount == 0:
                return False
            self._event(db, run_id, node['id'], 'AGENT_STARTED', {})
            return True

    def record_tools(self, run_id, stage, observations):
        with self.connect() as db:
            node = db.execute("SELECT id FROM nodes WHERE run_id=? AND stage=?", (run_id, stage)).fetchone()
            for observation in observations:
                self._event(db, run_id, node['id'], observation.get('event_type', 'TOOL_COMPLETED'), observation)

    def finish_node(self, run_id, stage, output, elapsed):
        with self.connect() as db:
            node = db.execute("SELECT id FROM nodes WHERE run_id=? AND stage=?", (run_id, stage)).fetchone()
            db.execute("UPDATE nodes SET status='completed', output=?, completed_at=?, duration_ms=? WHERE id=?", (json.dumps(output), now(), round(elapsed * 1000), node['id']))
            self._event(db, run_id, node['id'], 'AGENT_COMPLETED', {})

    def fail_node(self, run_id, stage, error, elapsed):
        # Never persist raw provider exceptions, which can include sensitive values.
        error_type = type(error).__name__
        if isinstance(error, RuntimeError) and str(error).startswith(('OPENROUTER_API_KEY is not configured', 'TAVILY_API_KEY is not configured')):
            message = str(error).split('.', 1)[0] + '. Set it in the local .env file.'
        elif error_type in ('RateLimitError', 'TooManyRequestsError') or getattr(error, 'status_code', None) == 429:
            message = 'Provider rate limit reached. Wait and try again.'
        elif 'Timeout' in error_type:
            message = 'The provider request timed out. Try again.'
        elif error_type in ('AuthenticationError', 'PermissionDeniedError'):
            message = 'Provider authentication failed. Check the configured API key and account access.'
        else:
            message = f'{error_type}: The stage failed. Check provider configuration, limits, and network access.'
        with self.connect() as db:
            node = db.execute("SELECT id FROM nodes WHERE run_id=? AND stage=?", (run_id, stage)).fetchone()
            db.execute("UPDATE nodes SET status='failed', error=?, completed_at=?, duration_ms=? WHERE id=?", (message, now(), round(elapsed * 1000), node['id']))
            db.execute("UPDATE nodes SET status='skipped' WHERE run_id=? AND status='pending'", (run_id,))
            db.execute("UPDATE runs SET status='failed', completed_at=? WHERE id=?", (now(), run_id))
            self._event(db, run_id, node['id'], 'AGENT_FAILED', {'error': message})
            self._event(db, run_id, None, 'RUN_FAILED', {})

    def complete(self, run_id):
        with self.connect() as db:
            current = db.execute("SELECT status FROM runs WHERE id=?", (run_id,)).fetchone()
            if current['status'] == 'cancelling':
                db.execute("UPDATE nodes SET status='cancelled', completed_at=? WHERE run_id=? AND status='pending'", (now(), run_id))
                db.execute("UPDATE runs SET status='cancelled', completed_at=? WHERE id=?", (now(), run_id))
                self._event(db, run_id, None, 'RUN_CANCELLED', {})
            elif current['status'] == 'running':
                db.execute("UPDATE runs SET status='completed', completed_at=? WHERE id=?", (now(), run_id))
                self._event(db, run_id, None, 'RUN_COMPLETED', {})

    def request_cancel(self, run_id):
        with self.connect() as db:
            current = db.execute("SELECT status FROM runs WHERE id=?", (run_id,)).fetchone()
            if current is None:
                raise KeyError(run_id)
            if current['status'] == 'running':
                db.execute("UPDATE runs SET status='cancelling' WHERE id=?", (run_id,))
                self._event(db, run_id, None, 'RUN_CANCELLATION_REQUESTED', {})
                return True
            return False

    def cancellation_requested(self, run_id):
        with self.connect() as db:
            row = db.execute("SELECT status FROM runs WHERE id=?", (run_id,)).fetchone()
            return row is not None and row['status'] == 'cancelling'

    def cancel(self, run_id):
        with self.connect() as db:
            db.execute("UPDATE nodes SET status='cancelled', completed_at=? WHERE run_id=? AND status='pending'", (now(), run_id))
            db.execute("UPDATE runs SET status='cancelled', completed_at=? WHERE id=? AND status='cancelling'", (now(), run_id))
            self._event(db, run_id, None, 'RUN_CANCELLED', {})

    def list_runs(self, query=''):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM runs WHERE instr(lower(query), lower(?)) > 0 OR ? = '' ORDER BY started_at DESC LIMIT 200", (query, query))]

    def get(self, run_id):
        with self.connect() as db:
            run = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            if run is None:
                raise KeyError(run_id)
            nodes = [dict(r) for r in db.execute("SELECT * FROM nodes WHERE run_id=? ORDER BY rowid", (run_id,))]
            events = [dict(r) for r in db.execute("SELECT * FROM events WHERE run_id=? ORDER BY id", (run_id,))]
        for node in nodes:
            for key in ('dependencies', 'input', 'output'):
                if node[key] is not None:
                    node[key] = json.loads(node[key])
        for event in events:
            event['payload'] = json.loads(event['payload'])
        return {'run': dict(run), 'nodes': nodes, 'events': events}


def execute(store, run_id, invoke):
    """Execute the workflow with an injectable stage runner; persist every transition."""
    record = store.get(run_id)
    state = {}
    for stage, *_ in WORKFLOW:
        if store.cancellation_requested(run_id):
            store.cancel(run_id)
            return
        value = {'query': record['run']['query'], 'previous_outputs': dict(state)}
        if not store.start_node(run_id, stage, value):
            if store.cancellation_requested(run_id):
                store.cancel(run_id)
            return
        start = time.monotonic()
        try:
            if getattr(invoke, 'supports_events', False):
                result = invoke(stage, record['run']['query'], state, on_event=lambda event: store.record_tools(run_id, stage, [event]))
            else:
                result = invoke(stage, record['run']['query'], state)
            observations = []
            if isinstance(result, tuple):
                result, observations = result
            if not isinstance(result, str) or not result.strip():
                raise ValueError('Stage returned empty output')
            state[stage] = result
            if observations:
                store.record_tools(run_id, stage, observations)
            store.finish_node(run_id, stage, result, time.monotonic() - start)
        except Exception as error:
            store.fail_node(run_id, stage, error, time.monotonic() - start)
            return
    if store.cancellation_requested(run_id):
        store.cancel(run_id)
    else:
        store.complete(run_id)
