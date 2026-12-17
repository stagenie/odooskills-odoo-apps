# Product Code Sequence

Automatic internal reference (`default_code`) for products and variants.

## What it does

- A product or variant created without an internal reference receives one
  from a sequence. General sequence: `ART00001`, `ART00002`, ...
  (Settings > Technical > Sequences, code `oski.product.code`).
- A product category can carry its own sequence (field "Reference Sequence"
  on the category form). A category without one uses the sequence of its
  closest parent category that has one, then the general sequence.
- A product template with several variants: each variant receives its own
  reference. A template with a single variant shows the reference of that
  variant, as in standard Odoo.
- A reference typed by the user is never overwritten.
- Duplicating a product gives the copy a new reference.
- "Assign Internal Reference" action (Action menu of the product lists and
  forms, product managers) numbers existing products that have no reference.
- Multi-company: the general sequence of the product company is used (or of
  the current company for a product shared between companies). Create a
  sequence with the code `oski.product.code` and a company to give that
  company its own numbering; otherwise the shared sequence is used.
- Users who create products do not need any right on sequences.

## Limits

- No uniqueness is enforced: existing databases often hold duplicate
  references. Standard Odoo already warns when a typed reference exists.
- Existing references are never renumbered; the action only fills empty ones.
- A reference cleared by hand afterwards stays empty until the action is run.
- A category sequence is used as is, whatever company it belongs to.
- Products created with the context key `oski_skip_code` (imports or scripts
  that want to keep empty references) are not numbered.
