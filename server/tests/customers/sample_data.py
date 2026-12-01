from customers.models import Customer, CustomerIdentity, CustomerOrderRow

MAYA = Customer(id=1, name="Maya Chen", email="maya@example.test")
SAM = Customer(id=2, name="Sam Rivera", email="sam@example.test")
MAYA_IDENTITY = CustomerIdentity(id=1, name="Maya Chen", email="maya@example.test")
SAM_IDENTITY = CustomerIdentity(id=2, name="Sam Rivera", email="sam@example.test")


def order_row(**changes) -> CustomerOrderRow:
    values = {
        "order_number": "ORD-1001",
        "title": "The Last Horizon",
        "media_format": "4K UHD",
        "quantity": 1,
        "ordered_at": "2025-01-01 00:00:00+00",
        "status": "delivered",
        "refund_status": "none",
        "awaiting_approval": False,
    }
    return CustomerOrderRow(**{**values, **changes})
