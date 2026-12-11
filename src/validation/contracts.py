"""Kontrak data: skema, tipe, kolom wajib, rentang nilai, nilai yang diizinkan, kunci unik.

Tipe: str | int | float | datetime. Format datetime kontrak: YYYY-MM-DD HH:MM:SS.
"""

from __future__ import annotations

DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"

CONTRACTS: dict[str, dict] = {
    "customers": {
        "key": ["customer_id"],
        "required": ["customer_id", "customer_unique_id", "customer_state"],
        "types": {
            "customer_id": "str",
            "customer_unique_id": "str",
            "customer_zip_code_prefix": "str",
            "customer_city": "str",
            "customer_state": "str",
        },
        "ranges": {},
        "allowed": {},
    },
    "orders": {
        "key": ["order_id"],
        "required": ["order_id", "customer_id", "order_status", "order_purchase_timestamp"],
        "types": {
            "order_id": "str",
            "customer_id": "str",
            "order_status": "str",
            "order_purchase_timestamp": "datetime",
            "order_approved_at": "datetime",
            "order_delivered_carrier_date": "datetime",
            "order_delivered_customer_date": "datetime",
            "order_estimated_delivery_date": "datetime",
        },
        "ranges": {},
        "allowed": {
            "order_status": {
                "created",
                "approved",
                "invoiced",
                "processing",
                "shipped",
                "delivered",
                "unavailable",
                "canceled",
            }
        },
    },
    "order_items": {
        "key": ["order_id", "order_item_id"],
        "required": ["order_id", "order_item_id", "product_id", "seller_id", "price"],
        "types": {
            "order_id": "str",
            "order_item_id": "int",
            "product_id": "str",
            "seller_id": "str",
            "shipping_limit_date": "datetime",
            "price": "float",
            "freight_value": "float",
        },
        "ranges": {
            "order_item_id": (1, None),
            "price": (0, None),
            "freight_value": (0, None),
        },
        "allowed": {},
    },
    "order_payments": {
        "key": ["order_id", "payment_sequential"],
        "required": ["order_id", "payment_sequential", "payment_type", "payment_value"],
        "types": {
            "order_id": "str",
            "payment_sequential": "int",
            "payment_type": "str",
            "payment_installments": "int",
            "payment_value": "float",
        },
        "ranges": {"payment_installments": (0, None), "payment_value": (0, None)},
        "allowed": {
            "payment_type": {"credit_card", "boleto", "voucher", "debit_card", "not_defined"}
        },
    },
    "order_reviews": {
        "key": ["review_id", "order_id"],
        "required": ["review_id", "order_id", "review_score"],
        "types": {
            "review_id": "str",
            "order_id": "str",
            "review_score": "int",
            "review_comment_title": "str",
            "review_comment_message": "str",
            "review_creation_date": "datetime",
            "review_answer_timestamp": "datetime",
        },
        "ranges": {"review_score": (1, 5)},
        "allowed": {},
    },
    "products": {
        "key": ["product_id"],
        "required": ["product_id"],
        "types": {
            "product_id": "str",
            "product_category_name": "str",
            "product_name_lenght": "int",
            "product_description_lenght": "int",
            "product_photos_qty": "int",
            "product_weight_g": "float",
            "product_length_cm": "float",
            "product_height_cm": "float",
            "product_width_cm": "float",
        },
        "ranges": {
            "product_name_lenght": (0, None),
            "product_description_lenght": (0, None),
            "product_photos_qty": (0, None),
            "product_weight_g": (0, None),
            "product_length_cm": (0, None),
            "product_height_cm": (0, None),
            "product_width_cm": (0, None),
        },
        "allowed": {},
    },
    "sellers": {
        "key": ["seller_id"],
        "required": ["seller_id", "seller_state"],
        "types": {
            "seller_id": "str",
            "seller_zip_code_prefix": "str",
            "seller_city": "str",
            "seller_state": "str",
        },
        "ranges": {},
        "allowed": {},
    },
    "category_translation": {
        "key": ["product_category_name"],
        "required": ["product_category_name", "product_category_name_english"],
        "types": {
            "product_category_name": "str",
            "product_category_name_english": "str",
        },
        "ranges": {},
        "allowed": {},
    },
}
