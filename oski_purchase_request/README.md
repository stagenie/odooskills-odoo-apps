# OdooSkills - Internal Purchase Request

Employees list what they need, one approver validates or refuses it, and the
purchase team turns approved requests into requests for quotation (RFQs)
grouped by vendor.

## Flow

1. **Draft**: any internal user creates a request (menu *Purchase Requests*,
   or *Purchase > Orders > Purchase Requests* for the purchase team). Each
   line has an optional product, a description, a quantity and unit, a
   wanted date and a suggested vendor (first vendor of the product for the
   company).
2. **Submit**: needs at least one line. A To-Do activity is scheduled on the
   request for the first approver of the request company (lowest user id);
   if there is none, no activity is created.
3. **Approve** or **Refuse** (with a reason, shown on the request and in the
   chatter). Refused and cancelled requests can be reset to draft.
4. **Create RFQs** (approved requests only): one RFQ per vendor and company.
   A draft RFQ of the same vendor and company that already holds request
   lines is reused; the request references are added to its *Source
   Document*. A new RFQ takes the vendor's purchase currency, fiscal
   position and payment terms, like the RFQs of replenishment; the buyer is
   the user who creates it. Each request line gives one RFQ line for its remaining
   quantity; price, taxes and description come from the standard purchase
   rules (vendor price list).
   - Lines without a vendor open a wizard to choose one per line; nothing is
     skipped silently.
   - Lines without a product are refused with "Pick a product on line X":
     purchase order lines need a product.
5. **Ordered**: when every line is fully on RFQs or purchase orders. The
   ordered quantity counts every linked line whose order is not cancelled,
   converted to the request line unit. Cancelling an RFQ or lowering a
   quantity frees the quantity again and moves the request back to
   *Approved*.

Smart buttons: request > RFQs, and RFQ / purchase order > requests.

## Access

| Group | Rights |
|---|---|
| Purchase Requests / Requester (every internal user) | Reads his own requests; edits them while draft, refused or cancelled. |
| Purchase Requests / Approver (every Purchase administrator) | Reads and edits all requests of his companies; approves, refuses, cancels, creates RFQs. |

Status fields (status, approver, approval date, refusal reason) are written
only by the buttons: a direct write by a non-approver is refused, and a
requester cannot move a line to another request nor change lines once the
request is submitted. A request whose lines are still on RFQs or purchase
orders that are not cancelled cannot be refused or cancelled: cancel the RFQ
first.

Approve, refuse and RFQ creation are checked on the server, not only hidden
in the view. Creating RFQs also needs the Purchase user right. Requests are
restricted to the allowed companies. Numbering `PR/<year>/00001` is per
company.

## Limits

- One approval level, no amount thresholds, no budget control.
- Free-text lines must get a product before RFQ creation.
- The suggested vendor is the first vendor of the product (sequence order),
  not the cheapest for the quantity; the RFQ price itself follows the
  standard vendor price rules.
- Only draft RFQs that already contain request lines are reused; RFQs sent
  to the vendor are never modified.
- No link to stock replenishment, purchase agreements or analytic budgets.
