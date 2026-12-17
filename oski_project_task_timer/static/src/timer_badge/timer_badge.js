import { Component, onWillUnmount, proxy, t, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/** 3725 -> "01:02:05" */
export function formatTimerSeconds(total) {
    const seconds = Math.max(0, Math.floor(total || 0));
    const pad = (value) => String(value).padStart(2, "0");
    return `${pad(Math.floor(seconds / 3600))}:${pad(Math.floor((seconds % 3600) / 60))}:${pad(
        seconds % 60
    )}`;
}

/**
 * Elapsed time of the current user's timer on a task.
 *
 * The server computes the elapsed seconds (pauses excluded) when the record is
 * read; the widget only adds the seconds spent since then while the timer runs.
 */
export class OskiTimerBadge extends Component {
    static template = "oski_project_task_timer.TimerBadge";
    props = useProps({
        ...standardFieldProps,
        showButtons: t.boolean().optional(false),
    });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ tick: 0, busy: false });
        this.lastValue = null;
        this.lastState = null;
        this.syncedAt = Date.now();
        this.interval = browser.setInterval(() => {
            if (this.timerState === "running") {
                this.state.tick++;
            }
        }, 1000);
        onWillUnmount(() => browser.clearInterval(this.interval));
    }

    get timerState() {
        return this.props.record.data.oski_timer_state || false;
    }

    get seconds() {
        const value = this.props.record.data[this.props.name] || 0;
        if (value !== this.lastValue || this.timerState !== this.lastState) {
            // fresh value from the server: count from now on
            this.lastValue = value;
            this.lastState = this.timerState;
            this.syncedAt = Date.now();
        }
        void this.state.tick; // re-render every second while running
        if (this.timerState !== "running") {
            return value;
        }
        return value + Math.floor((Date.now() - this.syncedAt) / 1000);
    }

    get display() {
        return formatTimerSeconds(this.seconds);
    }

    get badgeTitle() {
        return this.timerState === "running" ? _t("My timer is running") : _t("My timer is paused");
    }

    async call(method) {
        if (this.state.busy) {
            return; // double click: one call at a time
        }
        this.state.busy = true;
        const record = this.props.record;
        try {
            const result = await this.orm.call(record.resModel, method, [[record.resId]]);
            if (result && typeof result === "object" && result.type) {
                // start/resume answer with a soft reload (another card may have been paused)
                await this.action.doAction(result, { onClose: () => record.load() });
            } else {
                await record.load();
            }
        } finally {
            if (this.state) {
                this.state.busy = false;
            }
        }
    }
}

export const oskiTimerBadge = {
    component: OskiTimerBadge,
    displayName: _t("Task timer"),
    supportedTypes: ["integer"],
    extractProps: ({ options }) => ({ showButtons: Boolean(options.buttons) }),
};

registry.category("fields").add("oski_timer_badge", oskiTimerBadge);
