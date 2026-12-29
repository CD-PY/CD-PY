from odoo import api, fields, models
from odoo.sql_db import Cursor


class CDAIRateLimit(models.Model):
    _name = "cdpy.ai.rate.limit"
    _description = "CD-PY private AI rate counter"
    _log_access = False

    session_hash = fields.Char(required=True, size=64)
    recent_hits = fields.Json(required=True)
    last_hit = fields.Float(required=True)
    _session_unique = models.Constraint("UNIQUE(session_hash)", "Duplicate session bucket.")

    @api.model
    def _reserve(self, session_hash, limit):
        # Independent, short transaction: committed before HTTP, shared across Odoo
        # workers, and not refunded if the caller rolls back. No business ORM access.
        with self.env.registry.cursor() as cr:
            if isinstance(cr, Cursor):
                # UPSERT must see the winning row after a concurrent commit.
                # Odoo's TestCursor wraps the existing test transaction.
                cr.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cr.execute("SET LOCAL statement_timeout = '500ms'")
            cr.execute("""
                INSERT INTO cdpy_ai_rate_limit AS bucket (session_hash, recent_hits, last_hit)
                SELECT %s, jsonb_build_array(ts), ts
                FROM (SELECT extract(epoch FROM clock_timestamp())::double precision AS ts) AS reservation
                ON CONFLICT (session_hash) DO UPDATE
                  SET recent_hits = jsonb_path_query_array(
                        bucket.recent_hits, '$[*] ? (@ > $cutoff)',
                        jsonb_build_object('cutoff', GREATEST(bucket.last_hit, EXCLUDED.last_hit) - 60))
                        || jsonb_build_array(GREATEST(bucket.last_hit, EXCLUDED.last_hit)),
                      last_hit = GREATEST(bucket.last_hit, EXCLUDED.last_hit)
                WHERE jsonb_array_length(jsonb_path_query_array(
                        bucket.recent_hits, '$[*] ? (@ > $cutoff)',
                        jsonb_build_object('cutoff', GREATEST(bucket.last_hit, EXCLUDED.last_hit) - 60)))
                      < %s
                RETURNING id
            """, (session_hash, max(1, min(10, limit))))
            return cr.fetchone() is not None

    @api.autovacuum
    def _gc_old_buckets(self):
        # Use creation-independent activity time since a session row is reused.
        self.env.cr.execute("""
            DELETE FROM cdpy_ai_rate_limit
            WHERE last_hit < extract(epoch FROM clock_timestamp()) - 86400
        """)
