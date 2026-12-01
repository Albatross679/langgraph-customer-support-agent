from customers.models import CustomerOrder, CustomerOrderRow, RefundProgress


def refund_progress(row: CustomerOrderRow) -> RefundProgress:
    # An approved refund is final. A later paused conversation about the same order must not hide it.
    if row.awaiting_approval and row.refund_status != "approved":
        return "awaiting_approval"
    return row.refund_status


def customer_order(row: CustomerOrderRow) -> CustomerOrder:
    return CustomerOrder(
        order_number=row.order_number,
        title=row.title,
        media_format=row.media_format,
        quantity=row.quantity,
        ordered_at=row.ordered_at,
        status=row.status,
        refund_progress=refund_progress(row),
    )
