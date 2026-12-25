import json
import sqlite3
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import config, rag, shop
from .session import Pending


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Search(Arguments):
    query: str = Field(max_length=150, description="Фрагмент названия или пустая строка для всех")


class Knowledge(Arguments):
    query: str = Field(min_length=1, max_length=300, description="Тема, название курса и ключевые слова без личных данных")
    source: Literal["rules", "courses", "all"] = "all"
    limit: int = Field(default=rag.TOP_K, ge=1, le=5)


class Course(Arguments):
    course_id: int = Field(gt=0, le=2**63 - 1)


class Orders(Arguments):
    status: Literal["paid", "refunded", "cancelled"] | None = None


class Order(Arguments):
    order_id: str = Field(pattern=r"^A-[0-9]+$", max_length=32)


class Refund(Order):
    reason: str | None = Field(default=None, max_length=500)


REGISTRY = {
    "search_courses": (Search, "Найти курсы по названию, получить цены и даты старта."),
    "get_course_details": (Course, "Цена, дата старта и статус курса по числовому ID."),
    "list_my_orders": (Orders, "Заказы текущего покупателя, можно отфильтровать по статусу."),
    "get_order_status": (Order, "Статус, оплата и прогресс своего заказа."),
    "check_refund_eligibility": (Order, "Проверить право на возврат и сумму без оформления."),
    "request_refund": (Refund, "По просьбе оформить возврат подготовить карточку. Требуется подтверждение человеком."),
    "get_refund_details": (Order, "Дата и сумма зарегистрированного возврата, без банковского статуса."),
    "get_certificate": (Order, "Проверить сертификат до выдачи. Если найден, сообщи дату без повторной выдачи."),
    "issue_certificate": (Order, "Создать сертификат по явной просьбе только после get_certificate с data=null."),
}

REGISTRIES = {"full_context": REGISTRY, "rag": {**REGISTRY, "search_knowledge": (
        Knowledge, "Найти разделы правил магазина (rules) или описаний курсов (courses). "
        "Используй для условий, сроков и сведений о курсах. Пустой список означает отсутствие совпадений.")}}
REGISTRY = REGISTRIES[config.DOC_MODE]

MODE_TOOLS = {mode: [{"type": "function", "function": {
    "name": name, "description": description, "parameters": schema.model_json_schema()
}} for name, (schema, description) in registry.items()] for mode, registry in REGISTRIES.items()}
TOOLS = MODE_TOOLS[config.DOC_MODE]


def execute(db, session, name, args):
    if name == "search_knowledge":
        return rag.index().search(args.query, args.source, args.limit)
    if name == "search_courses":
        return [dict(row) for row in shop.search_courses(db, args.query)]
    if name == "get_course_details":
        row = shop.get_course(db, args.course_id)
        if not row:
            raise shop.ShopError("course_not_found")
        return dict(row)
    email = session.email
    if not email or session.customer_id is None:
        raise shop.ShopError("email_required")
    if name == "list_my_orders":
        return [dict(row) for row in shop.list_orders(db, email, args.status)]
    oid = args.order_id
    if name in ("check_refund_eligibility", "request_refund"):
        amount = shop.check_refund_eligibility(db, email, oid)
        if name == "check_refund_eligibility":
            return {"eligible": True, "amount": amount}
        if session.active_pending() and session.pending.order_id != oid:
            raise shop.ShopError("another_confirmation_pending")
        session.pending = Pending(session.customer_id, oid, amount, args.reason)
        return dict(status="awaiting_confirmation", order_id=oid, amount=amount)
    action = {
        "get_order_status": shop.get_order,
        "get_refund_details": shop.get_refund,
        "get_certificate": shop.get_certificate,
        "issue_certificate": shop.issue_certificate,
    }[name]
    row = action(db, email, oid)
    return dict(row) if row else None


def dispatch(db, session, name, raw, trace):
    registry = REGISTRIES[session.mode or config.DOC_MODE]
    event = {"name": name if name in registry else "unknown", "arguments": {}}
    trace.append(event)
    try:
        if name not in registry:
            raise shop.ShopError("unknown_tool")
        args = registry[name][0].model_validate(json.loads(raw))
        event["arguments"] = args.model_dump(exclude={"query", "reason"}, exclude_none=True)
        data = execute(db, session, name, args)
        event["result"] = {"ok": True, "count": len(data) if isinstance(data, list) else int(data is not None)}
        if name == "search_knowledge":
            event["result"]["sources"] = [
                {k: hit[k] for k in ("source", "heading", "score")} for hit in data]
        if isinstance(data, dict):
            event["result"].update({k: data[k] for k in ("status", "eligible") if k in data})
        return {"ok": True, "data": data}
    except shop.ShopError as exc:
        code = str(exc)
    except (json.JSONDecodeError, TypeError, RecursionError):
        code = "invalid_json"
    except (ValidationError, ValueError):
        code = "invalid_arguments"
    except sqlite3.Error:
        code = "database_error"
    event["result"] = {"ok": False, "error": code}
    return event["result"]
