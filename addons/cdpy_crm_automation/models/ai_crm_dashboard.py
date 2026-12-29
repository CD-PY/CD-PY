"""Read-only, session-based Live Chat metrics for CRM managers (ODOO-45)."""
from datetime import date, datetime, time, timedelta

import pytz

from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError


_COUNTERS = ("sessions", "converted", "leads", "handed_off", "negative")


def _rate(counts):
    if not counts["sessions"]:
        return None
    return round(100 * counts["converted"] / counts["sessions"], 2)


def _date_range(start, end, zone, translate):
    """Compare Odoo's UTC timestamps with the two local midnight boundaries."""
    try:
        last = date.fromisoformat(end) if end is not None else datetime.now(zone).date()
        first = date.fromisoformat(start) if start is not None else last - timedelta(days=29)
        if first > last:
            raise ValidationError(translate("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."))

        def midnight(day):
            local = zone.localize(datetime.combine(day, time.min))
            return local.astimezone(pytz.utc).replace(tzinfo=None)

        return first, last, midnight(first), midnight(last + timedelta(days=1))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValidationError(translate("Vui lòng chọn khoảng ngày hợp lệ.")) from exc


class AiCrmDashboard(models.AbstractModel):
    _name = "cdpy.crm.ai.dashboard"
    _description = "Hiệu quả AI và CRM theo sự kiện"

    @api.model
    def get_metrics(self, date_from=None, date_to=None, event_id=None):
        user = self.env.user
        if not user.has_group("base.group_user") or not user.has_group("sales_team.group_sale_manager"):
            raise AccessError(_("Chỉ quản lý Sales được xem báo cáo AI và CRM."))
        if event_id is not None and (type(event_id) is not int or event_id <= 0):
            raise ValidationError(_("Sự kiện không hợp lệ."))

        zone = pytz.timezone(user.tz or "UTC")
        first, last, start, stop = _date_range(date_from, date_to, zone, self.env._)
        company_domain = [("company_id", "in", [False, *self.env.companies.ids])]
        # Each model is queried under its own ACLs and record rules, even on direct RPC.
        channels = self.env["discuss.channel"]
        leads = self.env["crm.lead"].with_context(active_test=False)
        channels.check_access("read")
        leads.check_access("read")
        events = self.env["event.event"].search_fetch(company_domain, ["name"], order="name, id")
        options = {event.id: event.name for event in events}
        if event_id and event_id not in options:
            raise AccessError(_("Không thể xem sự kiện này."))

        groups = channels._read_group([
            ("channel_type", "=", "livechat"),
            ("cdpy_event_id", "in", [event_id] if event_id else list(options)),
            ("create_date", ">=", start),
            ("create_date", "<", stop),
        ], ["cdpy_event_id", "cdpy_ai_mode", "cdpy_sentiment_label"], ["id:array_agg"])
        rows = {}
        session_events = {}
        for event, mode, sentiment, ids in groups:
            row = rows.setdefault(event.id, dict.fromkeys(_COUNTERS, 0))
            row["sessions"] += len(ids)
            if mode == "handed_off":
                row["handed_off"] += len(ids)
            if sentiment == "negative":
                row["negative"] += len(ids)
            session_events.update(dict.fromkeys(ids, event.id))

        if session_events:
            # A session may have multiple leads, or have been rebound to another event.
            matched = leads._read_group(company_domain + [
                ("cdpy_ai_qualified", "=", True),
                ("cdpy_event_id", "in", list(rows)),
                ("cdpy_livechat_channel_id", "in", list(session_events)),
            ], ["cdpy_event_id", "cdpy_livechat_channel_id"], ["__count"])
            for event, channel, count in matched:
                if session_events[channel.id] == event.id:
                    rows[event.id]["leads"] += count
                    rows[event.id]["converted"] += 1

        total = {key: sum(row[key] for row in rows.values()) for key in _COUNTERS}
        return {
            "date_from": first.isoformat(),
            "date_to": last.isoformat(),
            "timezone": zone.zone,
            "events": [{"id": eid, "name": name} for eid, name in options.items()],
            "total": {**total, "rate": _rate(total)},
            "rows": [
                {"id": eid, "name": options[eid], **counts, "rate": _rate(counts)}
                for eid, counts in sorted(rows.items(), key=lambda item: (-item[1]["sessions"], item[0]))
            ],
        }
