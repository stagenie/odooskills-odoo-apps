import { onMounted, onWillUnmount } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { useService } from "@web/core/utils/hooks";

/**
 * Reloads the model of a list or kanban controller at the interval (in
 * seconds) set on its window action. The timer only exists while the
 * controller is mounted and the action asks for it.
 *
 * A tick is skipped (never queued) when:
 *  - the browser tab is hidden,
 *  - a record is being edited or has unsaved changes,
 *  - records are selected.
 *
 * The reload is the one the core uses after a button click: `model.load()`
 * without parameters keeps the current domain, grouping, order and offset.
 *
 * @param {Object} controller a ListController or KanbanController (setup already ran)
 */
export function useAutoRefresh(controller) {
    const actionService = useService("action");
    let intervalId = null;
    let destroyed = false;

    function isBusy() {
        const root = controller.model.root;
        if (!root) {
            return true;
        }
        if (root.editedRecord || root.selection?.length || root.isDomainSelected) {
            return true;
        }
        const records = root.records || [];
        if (records.some((record) => record.dirty)) {
            return true;
        }
        return Boolean(root.groups?.some((group) => group.list?.records?.some((r) => r.dirty)));
    }

    function tick() {
        if (document.visibilityState !== "visible" || isBusy()) {
            return;
        }
        controller.model.load();
    }

    function stop() {
        if (intervalId !== null) {
            browser.clearInterval(intervalId);
            intervalId = null;
        }
    }

    onMounted(async () => {
        const actionId = controller.env.config?.actionId;
        if (!actionId) {
            return;
        }
        let seconds = 0;
        try {
            const action = await actionService.loadAction(actionId);
            seconds = Number(action?.oski_auto_refresh_seconds) || 0;
        } catch {
            return;
        }
        if (destroyed || seconds <= 0) {
            return;
        }
        stop();
        intervalId = browser.setInterval(tick, seconds * 1000);
    });
    onWillUnmount(() => {
        destroyed = true;
        stop();
    });
}
