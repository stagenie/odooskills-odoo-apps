import { onMounted, onWillUnmount } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { useService } from "@web/core/utils/hooks";

/** Longest wait between two reloads after errors (back off). */
export const MAX_BACKOFF_MS = 5 * 60 * 1000;
/** A load not settled after this long (at least twice the interval) is given up. */
export const HUNG_LOAD_MS = 60 * 1000;

class HungLoadError extends Error {}

function isSessionExpired(error) {
    const name = error?.exceptionName || error?.data?.name || "";
    return name.endsWith("SessionExpiredException");
}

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
 * When a reload fails (server unreachable...), the next one waits twice as
 * long, up to 5 minutes, and the normal interval comes back after a reload
 * that works. A reload that never answers is given up after 60 s (or twice
 * the interval). Only an expired session stops the refresh for good.
 *
 * @param {Object} controller a ListController or KanbanController (setup already ran)
 */
export function useAutoRefresh(controller) {
    const actionService = useService("action");
    let timeoutId = null;
    let destroyed = false;
    let baseDelay = 0;
    let delay = 0;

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

    function schedule() {
        stop();
        if (!destroyed && baseDelay > 0) {
            timeoutId = browser.setTimeout(tick, delay);
        }
    }

    function loadWithTimeout() {
        let hungId = null;
        const hung = new Promise((_, reject) => {
            hungId = browser.setTimeout(
                () => reject(new HungLoadError("no answer")),
                Math.max(HUNG_LOAD_MS, 2 * baseDelay)
            );
        });
        return Promise.race([controller.model.load(), hung]).finally(() =>
            browser.clearTimeout(hungId)
        );
    }

    async function tick() {
        timeoutId = null;
        if (destroyed) {
            return;
        }
        if (document.visibilityState !== "visible" || isBusy()) {
            schedule();
            return;
        }
        let failed = false;
        try {
            await loadWithTimeout();
        } catch (error) {
            if (isSessionExpired(error)) {
                console.warn("Auto refresh stopped: session expired");
                baseDelay = 0;
                return;
            }
            // No error dialog at every tick: wait longer and try again.
            console.warn("Auto refresh: reload failed, next try later", error);
            failed = true;
        }
        if (destroyed) {
            return;
        }
        delay = failed ? Math.max(baseDelay, Math.min(delay * 2, MAX_BACKOFF_MS)) : baseDelay;
        schedule();
    }

    function stop() {
        if (timeoutId !== null) {
            browser.clearTimeout(timeoutId);
            timeoutId = null;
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
        baseDelay = delay = seconds * 1000;
        schedule();
    });
    onWillUnmount(() => {
        destroyed = true;
        stop();
    });
}
