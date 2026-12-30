import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

function formatDots(num) {
    if (num === null || num === undefined || num === "" || Number.isNaN(Number(num))) {
        return "0";
    }
    const n = Math.round(Number(num));
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

export class CdpyVndNumberField extends Component {
    static template = "cdpy_crm_automation.CdpyVndNumberField";
    static props = { ...standardFieldProps };

    get isPercentMode() {
        return (
            this.props.name === "discount_value" &&
            this.props.record?.data?.discount_type === "percent"
        );
    }

    get numericValue() {
        const v = this.props.record.data[this.props.name];
        return typeof v === "number" && !Number.isNaN(v) ? v : 0;
    }

    get displayValue() {
        if (this.isPercentMode) {
            return String(this.numericValue);
        }
        return formatDots(this.numericValue);
    }

    get readonlyLabel() {
        if (this.isPercentMode) {
            return `${this.numericValue}%`;
        }
        return `${formatDots(this.numericValue)} đ`;
    }

    onInput(ev) {
        const input = ev.target;
        const raw = String(input.value || "");

        if (this.isPercentMode) {
            const cleaned = raw.replace(/[^0-9.,]/g, "").replace(",", ".");
            const parsed = parseFloat(cleaned);
            if (!Number.isNaN(parsed)) {
                this.props.record.update({ [this.props.name]: parsed });
            } else if (cleaned === "") {
                this.props.record.update({ [this.props.name]: 0 });
            }
            return;
        }

        const caret = input.selectionStart ?? raw.length;
        const digitsBeforeCaret = raw.slice(0, caret).replace(/\D/g, "").length;
        const digitsOnly = raw.replace(/\D/g, "");
        const num = digitsOnly ? parseInt(digitsOnly, 10) : 0;
        const formatted = formatDots(num);

        input.value = formatted;

        // Restore caret position right after the same count of digits
        let newPos = 0;
        let seenDigits = 0;
        while (newPos < formatted.length && seenDigits < digitsBeforeCaret) {
            if (/\d/.test(formatted[newPos])) {
                seenDigits += 1;
            }
            newPos += 1;
        }
        try {
            input.setSelectionRange(newPos, newPos);
        } catch (_e) {
            // Ignore on browsers/elements that disallow setSelectionRange
        }

        this.props.record.update({ [this.props.name]: num });
    }
}

export const cdpyVndNumberField = {
    component: CdpyVndNumberField,
    supportedTypes: ["float", "integer"],
};

registry.category("fields").add("cdpy_vnd_number", cdpyVndNumberField);
