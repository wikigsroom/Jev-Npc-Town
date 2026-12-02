"""Local SQLite saves and durable event history; explicit atomic checkpoints."""
from __future__ import annotations
import hashlib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from .content import READABLE_SAVE_SCHEMAS


class Storage:
    def __init__(self, data_dir):
        self.root = Path(data_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.on_write_error = None
        self.pending_decisions = {}
        self.pending_decision_bytes = 0
        self.db = sqlite3.connect(str(self.root / "town.sqlite3"), check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS saves(slot TEXT PRIMARY KEY, title TEXT NOT NULL, saved_at REAL NOT NULL,
          schema_version INTEGER NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS backups(id INTEGER PRIMARY KEY AUTOINCREMENT, slot TEXT NOT NULL,
          saved_at REAL NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(world TEXT NOT NULL, event_id TEXT NOT NULL, sim_time REAL NOT NULL,
          kind TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(world,event_id));
        CREATE TABLE IF NOT EXISTS decision_revisions(world TEXT NOT NULL, branch TEXT NOT NULL, revision INTEGER NOT NULL,
          decision TEXT NOT NULL, actor TEXT NOT NULL, sort_order INTEGER NOT NULL, payload TEXT NOT NULL,
          PRIMARY KEY(world,branch,revision));
        CREATE INDEX IF NOT EXISTS decision_actor ON decision_revisions(world,actor,branch,revision);
        """)
        self.db.commit()

    @staticmethod
    def valid_slot(slot):
        if not isinstance(slot,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}",slot):
            raise ValueError("存档编号无效")
        return slot

    def write_decision(self,world,branch,revision,record):
        payload=json.dumps(record,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        row=(world,branch,revision,record['id'],record['actor'],record['order'],payload)
        with self.lock:
            try:
                if self.pending_decisions:
                    raise OSError('Earlier decision records are waiting for a successful save')
                with self.db:self.db.execute('INSERT OR IGNORE INTO decision_revisions VALUES(?,?,?,?,?,?,?)',row)
            except (sqlite3.Error,OSError) as exc:
                if self.on_write_error is None:raise
                # Finish the current world transaction, then pause the service.
                # These exact revisions commit with the next world checkpoint.
                key=(world,branch,revision);size=len(payload.encode('utf-8'))
                old=self.pending_decisions.get(key)
                previous=len(old[-1].encode('utf-8')) if old else 0
                if self.pending_decision_bytes-previous+size>4_000_000:
                    raise OSError('Unwritten decision buffer reached its 4 MB limit') from exc
                self.pending_decisions[key]=row
                self.pending_decision_bytes+=size-previous
                self.on_write_error(exc)

    def decision_page(self,world,actor,*,before=None,decision=None,limit=30):
        limit=max(1,min(50,int(limit)))
        branches=[*world.journal['parents'],{'branch':world.journal['branch'],'until':world.journal['clock']}]
        values=','.join('(?,?,?)' for _ in branches)
        parameters=[v for depth,b in enumerate(branches) for v in (b['branch'],b['until'],depth)]
        parameters.extend([world.id,actor])
        where='';
        if before is not None:where+=' AND sort_order < ?';parameters.append(int(before))
        if decision is not None:where+=' AND decision = ?';parameters.append(str(decision))
        parameters.append(limit+1)
        sql=f'''WITH allowed(branch,cutoff,depth) AS (VALUES {values}), ranked AS (
          SELECT d.*,ROW_NUMBER() OVER (PARTITION BY decision ORDER BY a.depth DESC,d.revision DESC) AS rank
          FROM decision_revisions d JOIN allowed a ON a.branch=d.branch AND d.revision<=a.cutoff
          WHERE d.world=? AND d.actor=?)
          SELECT payload FROM ranked WHERE rank=1 {where} ORDER BY sort_order DESC LIMIT ?'''
        with self.lock:rows=[json.loads(r[0]) for r in self.db.execute(sql,parameters).fetchall()]
        more=len(rows)>limit;rows=rows[:limit]
        return {'actor':actor,'records':rows,'next_before':rows[-1]['order'] if more else None,
                'revision':world.journal['clock'],'scope':'当前存档及它继承的历史；读档之后的另一条历史不会混入。'}

    def save(self, slot, title, state):
        slot = self.valid_slot(slot)
        self.validate_schema(state)
        text = json.dumps(state,ensure_ascii=False,separators=(",",":"),allow_nan=False)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with self.lock:
            with self.db:
                self.db.executemany('INSERT OR IGNORE INTO decision_revisions VALUES(?,?,?,?,?,?,?)',self.pending_decisions.values())
                old = self.db.execute("SELECT digest,state FROM saves WHERE slot=?",(slot,)).fetchone()
                if old:
                    self.db.execute("INSERT INTO backups(slot,saved_at,digest,state) VALUES(?,?,?,?)",
                                    (slot,time.time(),old[0],old[1]))
                    self.db.execute("DELETE FROM backups WHERE slot=? AND id NOT IN (SELECT id FROM backups WHERE slot=? ORDER BY id DESC LIMIT 3)",(slot,slot))
                self.db.execute("INSERT OR REPLACE INTO saves VALUES(?,?,?,?,?,?)",
                                (slot,str(title)[:64],time.time(),state["schema"],digest,text))
                self.db.executemany("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)",
                    [(state["id"],e["id"],e["time"],e["kind"],json.dumps(e,ensure_ascii=False)) for e in state.get("events",[])])
            self.pending_decisions.clear()
            self.pending_decision_bytes=0
        return {"slot":slot,"digest":digest,"bytes":len(text.encode("utf-8"))}

    def load(self, slot):
        with self.lock:
            row = self.db.execute("SELECT digest,state FROM saves WHERE slot=?",(self.valid_slot(slot),)).fetchone()
        if row is None:
            raise ValueError("没有找到这个存档")
        if hashlib.sha256(row[1].encode("utf-8")).hexdigest() != row[0]:
            raise ValueError("存档校验失败，可从最近备份恢复")
        state = json.loads(row[1])
        self.validate_schema(state)
        return state

    @staticmethod
    def validate_schema(state):
        if not isinstance(state,dict) or type(state.get('schema')) is not int or state.get('schema') not in READABLE_SAVE_SCHEMAS:
            raise ValueError('不支持此存档版本；原文件已保留')

    def list(self):
        with self.lock:
            rows = self.db.execute("SELECT slot,title,saved_at,schema_version,LENGTH(state) FROM saves ORDER BY saved_at DESC").fetchall()
        return [{"slot":r[0],"title":r[1],"saved_at":r[2],"schema":r[3],"size":r[4]} for r in rows]

    def restore_backup(self, slot, index=0):
        slot = self.valid_slot(slot)
        if not isinstance(index,int) or not 0 <= index < 3:
            raise ValueError("备份编号无效")
        with self.lock:
            row = self.db.execute("SELECT digest,state FROM backups WHERE slot=? ORDER BY id DESC LIMIT 1 OFFSET ?",(slot,index)).fetchone()
        if not row or hashlib.sha256(row[1].encode("utf-8")).hexdigest() != row[0]:
            raise ValueError("备份不存在或已损坏")
        state=json.loads(row[1]);self.validate_schema(state)
        return state

    def remove(self, slot):
        slot = self.valid_slot(slot)
        with self.lock,self.db:
            row = self.db.execute("SELECT digest,state FROM saves WHERE slot=?",(slot,)).fetchone()
            if row:
                self.db.execute("INSERT INTO backups(slot,saved_at,digest,state) VALUES(?,?,?,?)",(slot,time.time(),*row))
                self.db.execute("DELETE FROM saves WHERE slot=?",(slot,))

    def close(self):
        with self.lock:
            self.db.close()
