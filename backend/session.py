from dataclasses import dataclass, field
import re
from threading import Lock
from time import monotonic
from math import ceil
from uuid import uuid4

from . import config, shop


@dataclass
class Pending:
    customer_id: int
    order_id: str
    amount: int
    reason: str | None
    deadline: float = field(default_factory=lambda: monotonic() + config.CONFIRMATION_TTL)
    id: str = field(default_factory=lambda: uuid4().hex)

    def card(self):
        return dict(id=self.id, type="refund", order_id=self.order_id,
                    amount=self.amount, currency="RUB",
                    expires_in_seconds=max(0, ceil(self.deadline - monotonic())))


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid4().hex)
    history: list[dict] = field(default_factory=list)
    turns: list[dict] = field(default_factory=list)
    mode: str | None = None
    email: str | None = None
    customer_id: int | None = None
    pending: Pending | None = None
    lock: Lock = field(default_factory=Lock)

    def active_pending(self):
        if self.pending and monotonic() >= self.pending.deadline:
            self.pending = None
        return self.pending

    def identify(self, db, message):
        if "@" not in message:
            return
        addresses = re.findall(r"[\w.+%-]+@[\w.-]+\.[a-zA-Z]{2,}\b", message.lower())
        unique = set(addresses)
        email = addresses[0] if len(unique) == 1 and len(addresses) == message.count("@") else None
        customer = shop.find_customer(db, email) if email else None
        # A first verified address completes the anonymous question.
        if not customer or (self.customer_id is not None and
                            (customer["id"] != self.customer_id or email != self.email)):
            self.history.clear()
            self.turns.clear()
            self.pending = None
            self.email = self.customer_id = None
        if not customer:
            raise shop.ShopError("unknown_email")
        self.email, self.customer_id = customer["email"], customer["id"]

    def resolve(self, db, operation_id, confirm):
        item = self.active_pending()
        if not item or item.id != operation_id or item.customer_id != self.customer_id:
            raise shop.ShopError("invalid_confirmation")
        self.pending = None
        turn = next((t for t in reversed(self.turns) if t.get("card_id") == operation_id), None)
        if turn:
            turn["resolution"] = "invalid"
        if confirm:
            result = shop.issue_refund(db, self.email, item.order_id, item.reason,
                                       expected_amount=item.amount)
            status = "confirmed"
            data = dict(result)
        else:
            status = "cancelled"
            data = {"order_id": item.order_id}
        self.history.append({"role": "system", "content": f"Возврат {item.order_id}: {status}"})
        if turn:
            turn["resolution"] = status
        return {"status": status, "data": data}
