# Mail Debranding (oski_mail_debrand)

Removes "Powered by Odoo" from the standard email layouts
(`mail.mail_notification_layout`, `mail.mail_notification_light`) and from the
portal / frontend footer, per company (Settings > General Settings > Mail
Debranding). Enabled by default; untick to restore the original display.

## Limits

- Only the "Powered by Odoo" mention is removed. The company name, contact
  details and the unfollow link stay.
- The login page footer is not touched (see Login Page Branding).
- Layouts added by other modules, or custom email templates that carry their own
  mention, are not modified.
- The Odoo brand stays visible elsewhere (About dialog, database manager...).
