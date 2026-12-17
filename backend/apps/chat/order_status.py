from .connectors.base import OrderInfo

STEPS = [
    ("placed", "Placed", "অর্ডার হয়েছে"),
    ("confirmed", "Confirmed", "নিশ্চিত হয়েছে"),
    ("shipped", "Shipped", "পাঠানো হয়েছে"),
    ("out_for_delivery", "Out for delivery", "ডেলিভারির পথে"),
    ("delivered", "Delivered", "ডেলিভারি সম্পন্ন"),
]

STATUS_META = {
    "pending": {"en": "Placed", "bn": "অর্ডার হয়েছে", "step": 0, "terminal": False},
    "confirmed": {"en": "Confirmed", "bn": "নিশ্চিত হয়েছে", "step": 1, "terminal": False},
    "processing": {"en": "Processing", "bn": "প্রক্রিয়াধীন", "step": 1, "terminal": False},
    "shipped": {"en": "Shipped", "bn": "পাঠানো হয়েছে", "step": 2, "terminal": False},
    "out_for_delivery": {
        "en": "Out for delivery",
        "bn": "ডেলিভারির পথে",
        "step": 3,
        "terminal": False,
    },
    "delivered": {"en": "Delivered", "bn": "ডেলিভারি সম্পন্ন", "step": 4, "terminal": False},
    "cancelled": {"en": "Cancelled", "bn": "বাতিল হয়েছে", "step": -1, "terminal": True},
    "returned": {"en": "Returned", "bn": "ফেরত দেওয়া হয়েছে", "step": -1, "terminal": True},
    "refunded": {"en": "Refunded", "bn": "রিফান্ড হয়েছে", "step": -1, "terminal": True},
}


def normalize_status(raw: str) -> str:
    return (raw or "").strip().lower().replace(" ", "_")


def status_meta(status: str) -> dict:
    key = normalize_status(status)
    if key in STATUS_META:
        return STATUS_META[key]
    label = key.replace("_", " ").title() if key else "Unknown"
    return {"en": label, "bn": label, "step": -1, "terminal": False}


def build_order_card(info: OrderInfo, *, language: str = "en") -> dict:
    meta = status_meta(info.status)
    steps = [
        {
            "key": key,
            "label_en": label_en,
            "label_bn": label_bn,
            "done": (not meta["terminal"]) and index <= meta["step"],
        }
        for index, (key, label_en, label_bn) in enumerate(STEPS)
    ]
    return {
        "type": "order_card",
        "order_ref": info.order_ref,
        "status": info.status,
        "status_label_en": meta["en"],
        "status_label_bn": meta["bn"],
        "steps": steps,
        "courier": info.courier_name,
        "tracking_number": info.tracking_number,
        "estimated_delivery": (
            info.estimated_delivery.isoformat() if info.estimated_delivery else None
        ),
        "terminal": meta["terminal"],
    }
