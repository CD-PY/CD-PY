import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

const metricFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });

export class AiCrmDashboard extends Component {
    static template = "cdpy_crm_automation.AiCrmDashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            data: null, loading: false, error: "",
            start: "", end: "", eventId: "",
        });
        onWillStart(() => this.load());
    }

    async load() {
        if (this.state.loading) {
            return;
        }
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("cdpy.crm.ai.dashboard", "get_metrics", [], {
                date_from: this.state.start || null,
                date_to: this.state.end || null,
                event_id: this.state.eventId ? Number(this.state.eventId) : null,
            });
            this.state.data = data;
            this.state.start = data.date_from;
            this.state.end = data.date_to;
        } catch (error) {
            this.state.data = null;
            this.state.error = error.data?.message || _t("Chưa tải được báo cáo. Vui lòng thử lại.");
        } finally {
            this.state.loading = false;
        }
    }

    reset() {
        Object.assign(this.state, { start: "", end: "", eventId: "" });
        return this.load();
    }

    format(value) {
        return value === null ? "—" : metricFormat.format(value);
    }
}

registry.category("actions").add("cdpy_crm_automation.ai_crm_dashboard", AiCrmDashboard);
