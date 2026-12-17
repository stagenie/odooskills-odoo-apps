import { Component, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { session } from "@web/session";

export class EnvRibbon extends Component {
    static template = "oski_env_ribbon.EnvRibbon";
    props = useProps({});

    get config() {
        return session.oski_env_ribbon;
    }

    get name() {
        return this.config.name;
    }

    get dbName() {
        return this.config.show_db ? session.db : "";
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
