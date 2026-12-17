# Environment Ribbon

Diagonal ribbon in the bottom-left corner of the backend (bottom-right in right-to-left
languages, a small tag at the bottom on phones), driven by system parameters
(Settings > Technical > System Parameters, developer mode):

| Key | Meaning |
|---|---|
| `oski_env_ribbon.name` | Text (max 30 characters). Empty (and `show_db` off) = no ribbon. |
| `oski_env_ribbon.color` | Text color: `#rgb`, `#rrggbb` or a short list of CSS color names. |
| `oski_env_ribbon.background` | Ribbon color, same rules. |
| `oski_env_ribbon.show_db` | `1` / `True`: also show the database name. |

Invalid colors fall back to the defaults (white on red). A change applies at the next page load.

## Limits

- Backend only (not the website or the portal); internal users only.
- One ribbon per database, not per user or company.
- Text is cut at 30 characters; colors outside the list are replaced by the defaults.
- Parameters are edited as system parameters (no dedicated settings screen).
