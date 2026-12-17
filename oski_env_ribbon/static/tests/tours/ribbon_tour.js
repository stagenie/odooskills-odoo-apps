import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add("oski_env_ribbon_tour", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_oski_env_ribbon:contains('RECETTE')" },
    ],
});

registry.category("web_tour.tours").add("oski_env_ribbon_absent_tour", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_navbar" },
        { trigger: "body:not(:has(.o_oski_env_ribbon))" },
    ],
});
