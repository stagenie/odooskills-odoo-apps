import { Component, markup, onMounted, onPatched, onWillUnmount, useRef, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";
import { user } from "@web/core/user";

// Dismissal lives in this browser only: one key per database, user, announcement id and
// write_date, so an edited announcement is shown again and users or databases sharing a
// browser never hide each other's banners. Nothing is sent to the server.
function userPrefix() {
    return `oski_announcement:${session.db}:${user.userId}:`;
}

function dismissKey(announcement) {
    return `${userPrefix()}${announcement.id}:${announcement.write_date}`;
}

export class AnnouncementBanner extends Component {
    static template = "oski_announcement.Banner";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.root = useRef("root");
        this.state = useState({ announcements: [] });
        onMounted(async () => {
            if (!user.userId) {
                return;
            }
            let announcements = [];
            try {
                announcements = await this.orm.call("oski.announcement", "get_current_announcements", []);
            } catch {
                // No announcement is better than a broken web client.
            }
            this.state.announcements = announcements
                .filter((a) => !this.isClosed(a))
                .map((a) => ({ ...a, html: markup(a.body) }));
            this.forgetStaleKeys(announcements);
        });
        this.observer = new ResizeObserver(() => this.syncOffset());
        this.observed = null;
        onPatched(() => this.observe());
        onWillUnmount(() => {
            this.observer.disconnect();
            this.setOffset(0);
        });
    }

    isClosed(announcement) {
        try {
            return browser.localStorage.getItem(dismissKey(announcement)) !== null;
        } catch {
            return false;
        }
    }

    forgetStaleKeys(announcements) {
        // Only drop the keys superseded by an edit (same announcement, older write_date) of
        // this db and user. A key whose announcement is merely out of the current company
        // list is kept, so switching company never brings a closed banner back.
        try {
            const prefix = userPrefix();
            const current = new Map(announcements.map((a) => [`${prefix}${a.id}:`, dismissKey(a)]));
            for (let i = browser.localStorage.length - 1; i >= 0; i--) {
                const key = browser.localStorage.key(i);
                if (!key || !key.startsWith(prefix)) {
                    continue;
                }
                const idPrefix = key.slice(0, key.indexOf(":", prefix.length) + 1);
                if (current.has(idPrefix) && current.get(idPrefix) !== key) {
                    browser.localStorage.removeItem(key);
                }
            }
        } catch {
            // localStorage unavailable: nothing to clean.
        }
    }

    close(announcement) {
        try {
            browser.localStorage.setItem(dismissKey(announcement), "1");
        } catch {
            // Private mode: the banner is still hidden until the next page load.
        }
        this.state.announcements = this.state.announcements.filter((a) => a.id !== announcement.id);
    }

    // The banner element appears and disappears with the list: follow it, and re-measure
    // on any size change (window resize, text rewrap, image or font load).
    observe() {
        const el = this.root.el;
        if (el !== this.observed) {
            this.observer.disconnect();
            this.observed = el;
            if (el) {
                this.observer.observe(el);
            }
        }
        this.syncOffset();
    }

    syncOffset() {
        this.setOffset(this.root.el ? this.root.el.offsetHeight : 0);
    }

    // The banner is fixed at the top: push the web client down by its height.
    setOffset(height) {
        const client = document.querySelector(".o_web_client");
        if (client) {
            client.style.paddingTop = height ? `${height}px` : "";
        }
    }
}

registry.category("main_components").add("oski_announcement.Banner", {
    Component: AnnouncementBanner,
});
