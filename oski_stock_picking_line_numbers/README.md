# Transfer Line Numbers

Numbers (1, 2, 3, ...) the lines of every transfer (receipts, deliveries,
internal transfers), on screen, on the delivery slip and on the picking
operations PDF.

## Features

- Computed field `oski_line_number` on `stock.move` (not stored): the moves of
  each transfer are numbered 1..n in display order (`sequence`, then `id`).
- `stock.move.line` shows the number of its move: lot / serial / package lines
  of a move keep the move number.
- "No." column first in the Operations tab of the transfer form.
- Delivery slip PDF:
  - transfer not done: one number per move;
  - transfer done, lots printed: each lot / serial line shows its move number;
  - transfer done, lots not printed: each grouped line (product + description
    + unit, per package) shows the number of the first move of the group;
  - package, "no package" and kit section rows keep a single full-width cell,
    so the columns stay aligned.
- Picking operations PDF: one row per detailed line (Odoo 18 layout), each
  showing the number of its move; the lot lines of a move share its number.
- A backorder is a new transfer: its lines start again at 1.

## Configuration

None. Works as soon as it is installed.

## Limits

- Numbers are not stored: they cannot be used to sort, group or filter lists.
- Every move of the transfer is counted, whatever its state or demand. The
  delivery slip hides moves without demand and the picking operations PDF
  hides moves without quantity, so the printed numbers can skip a value.
- When several moves of the same transfer have the same product, description
  and unit, the done delivery slip groups them on one line (standard
  behaviour): that line shows the number of the first move, the others are
  not printed.
- Grouped lines keep the standard order of the delivery slip: lines delivered
  first, then the lines with nothing delivered, so numbers can be out of order.
  The picking operations PDF sorts moves by location, so its numbers can be
  out of order too.
- The "Remaining quantities not yet delivered" table of the delivery slip is
  not numbered: those moves belong to the backorder, numbered on its own slip.
- A kit (manufacturing kit BoM) is exploded into its component moves when the
  transfer is confirmed: the components are numbered, not the kit.
- No custom number format and no numbering across several transfers.

## License

LGPL-3.
