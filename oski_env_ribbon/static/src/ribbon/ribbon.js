import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { session } from "@web/session";

export class EnvRibbon extends Component {
    static template = "oski_env_ribbon.EnvRibbon";
    static props = {};

    get config() {
        return session.oski_env_ribbon;
    }

    get text() {
        const cfg = this.config;
        const parts = [];
        if (cfg.name) {
            parts.push(cfg.name);
        }
        if (cfg.show_db && session.db) {
            parts.push(session.db);
        }
        return parts.join(" - ");
    }

    get style() {
        const cfg = this.config;
        return `color: ${cfg.color}; background-color: ${cfg.background};`;
    }
}

// Mounted only when the server sent a ribbon configuration.
if (session.oski_env_ribbon) {
    registry.category("main_components").add("oski_env_ribbon.EnvRibbon", {
        Component: EnvRibbon,
    });
}
