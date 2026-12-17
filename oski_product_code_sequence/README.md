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
- Categories are shared between companies: a category sequence restricted to
  another company than the product company is skipped (parent categories,
  then the general sequence are used instead). A new sequence gets the
  current company by default: leave its Company empty to share it.
- "Duplicate Reference" filter on the product lists: products whose
  reference is used by another product you can see (products of companies
  you cannot access are not counted).
- Users who create products do not need any right on sequences.

## Limits

- No uniqueness is enforced: existing databases often hold duplicate
  references. Standard Odoo already warns when a typed reference exists.
- Existing references are never renumbered; the action only fills empty ones.
- A reference cleared by hand afterwards stays empty until the action is run.
- The sequences are standard PostgreSQL sequences: a number drawn is never
  given back, so a failed save or the "Test" button of an import can leave
  gaps in the numbering.
- Deleting a sequence used by a category empties the category's sequence: new
  products of that category fall back on the parent category or the general
  sequence. On uninstall, references already given stay on the products.
- Products created with the context key `oski_skip_code` (imports or scripts
  that want to keep empty references) are not numbered.
