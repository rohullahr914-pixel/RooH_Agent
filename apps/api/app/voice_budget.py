"""Persistent Realtime usage tracking in integer microdollars."""
from contextlib import contextmanager
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def usage_cost(usage):
    """Use provider response.done usage, including cached audio/text discounts."""
    ins = usage.get('input_token_details', {})
    outs = usage.get('output_token_details', {})
    cached = ins.get('cached_tokens_details', {})
    audio = ins.get('audio_tokens', 0)
    text = ins.get('text_tokens', max(0, usage.get('input_tokens', 0) - audio))
    ca, ct = cached.get('audio_tokens', 0), cached.get('text_tokens', 0)
    oa = outs.get('audio_tokens', 0)
    ot = outs.get('text_tokens', max(0, usage.get('output_tokens', 0) - oa))
    # Missing breakdowns deliberately use the more expensive audio rate.
    if not ins:
        audio, text = usage.get('input_tokens', 0), 0
    if not outs:
        oa, ot = usage.get('output_tokens', 0), 0
    import math
    return math.ceil((audio-ca)*10 + ca*.3 + (text-ct)*.6 + ct*.06 + oa*20 + ot*2.4)


class Ledger:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.db() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS voice_sessions (
                    id TEXT PRIMARY KEY, day TEXT, month TEXT, reserved INTEGER,
                    spent INTEGER DEFAULT 0, closed INTEGER DEFAULT 0,
                    call_id TEXT, reason TEXT);
                CREATE TABLE IF NOT EXISTS voice_responses (
                    session_id TEXT, response_id TEXT, cost INTEGER, usage TEXT,
                    PRIMARY KEY(session_id, response_id));
            ''')

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def start_session(self):
        now = datetime.now(timezone.utc)
        sid = uuid4().hex
        with self.db() as db:
            db.execute('INSERT INTO voice_sessions(id,day,month,reserved) VALUES(?,?,?,0)',
                       (sid, now.strftime('%Y-%m-%d'), now.strftime('%Y-%m')))
        return sid

    def attach(self, sid, call_id):
        with self.db() as db:
            db.execute('UPDATE voice_sessions SET call_id=? WHERE id=?', (call_id, sid))

    def record(self, sid, response):
        usage = response.get('usage')
        if not usage:
            return False
        cost = usage_cost(usage)
        with self.db() as db:
            result = db.execute('INSERT OR IGNORE INTO voice_responses VALUES(?,?,?,?)',
                                (sid,response['id'],cost,json.dumps(usage)))
            if result.rowcount:
                db.execute('UPDATE voice_sessions SET spent=spent+? WHERE id=?', (cost,sid))
        return True

    def finish(self, sid, reason):
        with self.db() as db:
            db.execute('UPDATE voice_sessions SET closed=1, reason=? WHERE id=? AND closed=0',
                       (reason, sid))

    def summary(self):
        now = datetime.now(timezone.utc)
        with self.db() as db:
            def total(column, value):
                # Legacy session totals may include an unverified reservation.
                cost = db.execute(
                    f"""SELECT COALESCE(SUM(r.cost),0)
                        FROM voice_responses r JOIN voice_sessions s ON s.id=r.session_id
                        WHERE s.{column}=?""", (value,)).fetchone()[0]
                return {'estimated_usd': cost / 1e6}

            return {'day': total('day', now.strftime('%Y-%m-%d')),
                    'month': total('month', now.strftime('%Y-%m')),
                    'timezone': 'UTC', 'source': 'OpenAI response.done token usage'}
