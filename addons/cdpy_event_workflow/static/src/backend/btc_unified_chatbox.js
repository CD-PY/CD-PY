import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
const GATE_STEPS = ["G1", "G2", "G3", "G4", "G5"];

export class CdpyBtcUnifiedChatbox extends Component {
    static template = "cdpy_event_workflow.BtcUnifiedChatbox";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");

        this.feedRef = useRef("chatFeed");
        this.fileInputRef = useRef("fileInput");

        this.state = useState({
            loading: true,
            sending: false,
            uploading: false,
            errorMsg: "",
            sessions: [],
            activeSession: null,
            isGateApprover: false,
            userName: "",
            draftText: "",
            sidebarOpen: true,
            previewExpanded: true,
            previewTab: "gates", // "gates" | "tickets" | "calendar"
            showTemplateMenu: false,
            isFullscreen: false,
            boxWidth: 0, // 0 = auto 100%
            boxHeight: 0, // 0 = auto calc
        });

        this._resizeState = null;
        this._onPointerMove = this._handlePointerMove.bind(this);
        this._onPointerUp = this._handlePointerUp.bind(this);

        onWillStart(async () => {
            await this.loadInitialData();
        });

        onMounted(() => {
            this.scrollToBottom();
        });

        onWillUnmount(() => {
            window.removeEventListener("pointermove", this._onPointerMove);
            window.removeEventListener("pointerup", this._onPointerUp);
        });
    }

    get gateSteps() {
        return GATE_STEPS;
    }

    get boxInlineStyle() {
        if (this.state.isFullscreen) {
            return "";
        }
        const styles = [];
        if (this.state.boxWidth > 0) {
            styles.push(`width: ${this.state.boxWidth}px; max-width: 100%;`);
        }
        if (this.state.boxHeight > 0) {
            styles.push(`height: ${this.state.boxHeight}px;`);
        }
        return styles.join(" ");
    }

    async loadInitialData() {
        this.state.loading = true;
        this.state.errorMsg = "";
        try {
            const listRes = await this.orm.call("cdpy.btc.chat.session", "api_list_sessions", []);
            this.state.isGateApprover = Boolean(listRes.is_gate_approver);
            this.state.userName = listRes.user_name || "BTC";
            this.state.sessions = listRes.sessions || [];

            if (this.state.sessions.length > 0) {
                await this.selectSession(this.state.sessions[0].id);
            } else {
                await this.createNewSession();
            }
        } catch (err) {
            this.state.errorMsg = this._extractErrorMessage(err);
        } finally {
            this.state.loading = false;
        }
    }

    async refreshSessionList() {
        const listRes = await this.orm.call("cdpy.btc.chat.session", "api_list_sessions", []);
        this.state.sessions = listRes.sessions || [];
        this.state.isGateApprover = Boolean(listRes.is_gate_approver);
    }

    async selectSession(sessionId) {
        this.state.errorMsg = "";
        this.state.showTemplateMenu = false;
        try {
            const detail = await this.orm.call(
                "cdpy.btc.chat.session",
                "api_get_session_state",
                [[sessionId]]
            );
            this.state.activeSession = detail;
            this.state.previewTab = "gates";
            setTimeout(() => this.scrollToBottom(), 50);
        } catch (err) {
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        }
    }

    async createNewSession() {
        this.state.errorMsg = "";
        this.state.showTemplateMenu = false;
        try {
            const detail = await this.orm.call("cdpy.btc.chat.session", "api_create_session", []);
            this.state.activeSession = detail;
            await this.refreshSessionList();
            setTimeout(() => this.scrollToBottom(), 50);
        } catch (err) {
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        }
    }

    async sendMessage(overrideText = null) {
        if (!this.state.activeSession || this.state.sending || this.state.uploading) {
            return;
        }
        const text = (overrideText !== null ? overrideText : this.state.draftText || "").trim();
        if (!text) {
            return;
        }
        this.state.sending = true;
        this.state.draftText = "";
        this.state.showTemplateMenu = false;
        setTimeout(() => this.scrollToBottom(), 30);

        try {
            const detail = await this.orm.call(
                "cdpy.btc.chat.session",
                "api_send_message",
                [[this.state.activeSession.id], text]
            );
            this.state.activeSession = detail;
            await this.refreshSessionList();
        } catch (err) {
            this.state.draftText = text;
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        } finally {
            this.state.sending = false;
            setTimeout(() => this.scrollToBottom(), 60);
        }
    }

    onComposerKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.sendMessage();
        }
    }

    onQuickPromptClick(promptText) {
        this.sendMessage(promptText);
    }

    toggleTemplateMenu() {
        this.state.showTemplateMenu = !this.state.showTemplateMenu;
    }

    triggerFileUpload() {
        this.state.showTemplateMenu = false;
        if (this.fileInputRef.el) {
            this.fileInputRef.el.value = "";
            this.fileInputRef.el.click();
        }
    }

    async onFileSelected(ev) {
        const file = ev.target.files && ev.target.files[0];
        if (!file || !this.state.activeSession) {
            return;
        }
        if (file.size > MAX_UPLOAD_BYTES) {
            this.notification.add("File vượt quá dung lượng tối đa 5MB.", { type: "danger" });
            return;
        }

        this.state.uploading = true;
        try {
            const b64 = await this._readFileAsBase64(file);
            const detail = await this.orm.call(
                "cdpy.btc.chat.session",
                "api_import_g1_file",
                [[this.state.activeSession.id], file.name, b64]
            );
            this.state.activeSession = detail;
            this.state.previewExpanded = true;
            await this.refreshSessionList();
            this.notification.add(`Đã đọc file '${file.name}' vào thẻ đề xuất G1 (chưa tạo sự kiện — BR-04).`, {
                type: "success",
            });
        } catch (err) {
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        } finally {
            this.state.uploading = false;
            setTimeout(() => this.scrollToBottom(), 60);
        }
    }

    async onConfirmCreateEventG1() {
        if (!this.state.activeSession || this.state.sending) {
            return;
        }
        this.state.sending = true;
        try {
            const detail = await this.orm.call(
                "cdpy.btc.chat.session",
                "api_confirm_create_event_g1",
                [[this.state.activeSession.id]]
            );
            this.state.activeSession = detail;
            this.state.previewTab = "gates";
            await this.refreshSessionList();
            this.notification.add("Đã tạo sự kiện nháp & trình duyệt Cổng G1.", { type: "success" });
        } catch (err) {
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        } finally {
            this.state.sending = false;
            setTimeout(() => this.scrollToBottom(), 60);
        }
    }

    async onGateAction(gateId, actionName) {
        if (!this.state.activeSession || this.state.sending) {
            return;
        }
        this.state.sending = true;
        try {
            const detail = await this.orm.call(
                "cdpy.btc.chat.session",
                "api_gate_action",
                [[this.state.activeSession.id], gateId, actionName]
            );
            this.state.activeSession = detail;
            await this.refreshSessionList();
            this.notification.add("Đã cập nhật trạng thái cổng kiểm soát.", { type: "success" });
        } catch (err) {
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        } finally {
            this.state.sending = false;
            setTimeout(() => this.scrollToBottom(), 60);
        }
    }

    async onTogglePublishEvent() {
        const sess = this.state.activeSession;
        if (!sess || !sess.event || this.state.sending) {
            return;
        }
        const nextPublish = !sess.event.is_published;
        this.state.sending = true;
        try {
            const detail = await this.orm.call(
                "cdpy.btc.chat.session",
                "api_toggle_publish_event",
                [[sess.id], nextPublish]
            );
            this.state.activeSession = detail;
            this.notification.add(
                nextPublish
                    ? "Đã công bố sự kiện lên trang /event!"
                    : "Đã gỡ công khai sự kiện khỏi trang /event.",
                { type: "success" }
            );
        } catch (err) {
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        } finally {
            this.state.sending = false;
            setTimeout(() => this.scrollToBottom(), 60);
        }
    }

    async onOpenEventForm() {
        const evt = this.state.activeSession && this.state.activeSession.event;
        if (!evt) {
            return;
        }
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "event.event",
            res_id: evt.id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async onOpenCancelWizard() {
        if (!this.state.activeSession) {
            return;
        }
        try {
            const act = await this.orm.call(
                "cdpy.btc.chat.session",
                "action_confirm_request_cancel_g3",
                [[this.state.activeSession.id]]
            );
            await this.action.doAction(act);
        } catch (err) {
            this.notification.add(this._extractErrorMessage(err), { type: "danger" });
        }
    }

    toggleSidebar() {
        this.state.sidebarOpen = !this.state.sidebarOpen;
    }

    togglePreview() {
        this.state.previewExpanded = !this.state.previewExpanded;
    }

    setPreviewTab(tabName) {
        this.state.previewTab = tabName;
        this.state.previewExpanded = true;
    }

    toggleFullscreen() {
        this.state.isFullscreen = !this.state.isFullscreen;
    }

    resetBoxSize() {
        this.state.isFullscreen = false;
        this.state.boxWidth = 0;
        this.state.boxHeight = 0;
    }

    startResize(direction, ev) {
        if (this.state.isFullscreen) {
            return;
        }
        ev.preventDefault();
        const container = ev.currentTarget.closest(".cdpy-btc-chatbox-window");
        if (!container) {
            return;
        }
        const rect = container.getBoundingClientRect();
        this._resizeState = {
            direction,
            startX: ev.clientX,
            startY: ev.clientY,
            startW: rect.width,
            startH: rect.height,
        };
        window.addEventListener("pointermove", this._onPointerMove);
        window.addEventListener("pointerup", this._onPointerUp);
    }

    _handlePointerMove(ev) {
        if (!this._resizeState) {
            return;
        }
        const { direction, startX, startY, startW, startH } = this._resizeState;
        const maxW = Math.max(760, window.innerWidth - 32);
        const maxH = Math.max(520, window.innerHeight - 76);

        if (direction === "right" || direction === "corner") {
            const nextW = Math.min(maxW, Math.max(680, Math.round(startW + (ev.clientX - startX))));
            this.state.boxWidth = nextW;
        }
        if (direction === "bottom" || direction === "corner") {
            const nextH = Math.min(maxH, Math.max(460, Math.round(startH + (ev.clientY - startY))));
            this.state.boxHeight = nextH;
        }
    }

    _handlePointerUp() {
        this._resizeState = null;
        window.removeEventListener("pointermove", this._onPointerMove);
        window.removeEventListener("pointerup", this._onPointerUp);
    }

    scrollToBottom() {
        if (this.feedRef.el) {
            this.feedRef.el.scrollTop = this.feedRef.el.scrollHeight;
        }
    }

    formatPrice(val) {
        const num = Number(val || 0);
        if (num <= 0) {
            return "Miễn phí";
        }
        return `${num.toLocaleString("vi-VN")} đ`;
    }

    gateStateLabel(st) {
        const map = {
            pending: "Chờ trình duyệt",
            submitted: "Đã trình duyệt",
            approved: "Đã phê duyệt",
            rejected: "Từ chối",
        };
        return map[st] || st;
    }

    _readFileAsBase64(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => {
                const res = String(reader.result || "");
                const idx = res.indexOf(",");
                resolve(idx >= 0 ? res.slice(idx + 1) : res);
            };
            reader.onerror = () => reject(new Error("Không thể đọc file từ máy."));
            reader.readAsDataURL(file);
        });
    }

    _extractErrorMessage(err) {
        if (!err) {
            return "Đã xảy ra lỗi không xác định.";
        }
        if (err.data && err.data.message) {
            return err.data.message;
        }
        if (err.message && err.message.data && err.message.data.message) {
            return err.message.data.message;
        }
        return err.message || String(err);
    }
}

registry.category("actions").add("cdpy_btc_unified_chatbox", CdpyBtcUnifiedChatbox);

