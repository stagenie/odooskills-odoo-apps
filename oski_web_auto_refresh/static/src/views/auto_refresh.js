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
    let loading = false;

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
        if (root.groups?.some((group) => group.list?.records?.some((r) => r.dirty))) {
            return true;
        }
        // Kanban: a quick-create form is open (its record is not in root.records),
        // the column quick-create is unfolded, or a card / column is being dragged.
        if (controller.quickCreateState?.groupId) {
            return true;
        }
        const el = controller.rootRef?.el;
        return Boolean(
            el?.querySelector(".o_column_quick_create.o_quick_create_unfolded, .o_dragged")
        );
    }

    async function tick() {
        if (loading || document.visibilityState !== "visible" || isBusy()) {
            return;
        }
        loading = true;
        try {
            await controller.model.load();
        } catch (error) {
            // Server unreachable, session expired...: stop quietly instead of
            // raising an error dialog at every tick.
            console.warn("Auto refresh stopped:", error);
            stop();
        } finally {
            loading = false;
        }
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
