import { Component, markup, onMounted, onPatched, onWillUnmount, useRef, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";

const KEY_PREFIX = "oski_announcement.closed.";

// Dismissal lives in this browser only: one key per announcement id + write_date,
// so an edited announcement is shown again. Nothing is sent to the server.
function dismissKey(announcement) {
    return `${KEY_PREFIX}${announcement.id}.${announcement.write_date}`;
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
        onPatched(() => this.syncOffset());
        onWillUnmount(() => this.setOffset(0));
    }

    isClosed(announcement) {
        try {
            return browser.localStorage.getItem(dismissKey(announcement)) !== null;
        } catch {
            return false;
        }
    }

    forgetStaleKeys(announcements) {
        // Drop the keys of announcements that are gone or were edited since.
        try {
            const alive = new Set(announcements.map(dismissKey));
            for (let i = browser.localStorage.length - 1; i >= 0; i--) {
                const key = browser.localStorage.key(i);
                if (key && key.startsWith(KEY_PREFIX) && !alive.has(key)) {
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
