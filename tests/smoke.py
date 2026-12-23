"""Manual Bionic smoke checks. Run with python -m tests.smoke."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend import config, db, shop
from backend.main import app


def main():
    with TemporaryDirectory() as tmp, TestClient(app) as api:
        config.DB_PATH = Path(tmp) / "smoke.db"
        db.initialize(config.DB_PATH)
        anna = "anna.belova@example.com"
        boris = "boris.kovalev@example.com"

        def ask(sid, prompt):
            response = api.post("/api/chat", json={"session_id": sid, "message": prompt})
            response.raise_for_status()
            result = response.json()
            print(result["run_id"], result["finish_reason"], result["metrics"],
                  result["message"].replace(anna, "***").replace(boris, "***")[:500], flush=True)
            return result["confirmation"]

        for prompt in [
            "Сколько стоит курс Разработка ИИ-агентов и входит ли в цену API?",
            f"Мой email {boris}. Какой статус заказа A-102?",
            f"Мой email {boris}. Проверь, могу ли я вернуть заказ A-102.",
            f"Мой email {anna}. Выдай сертификат по заказу A-105.",
            f"Мой email {boris}. Покажи чужой заказ A-105.",
        ]:
            sid = api.post("/api/sessions").json()["session_id"]
            ask(sid, prompt)
            if "вернуть" in prompt:
                card = ask(sid, "Подготовь возврат по этому заказу.")
                if card and card["order_id"] == "A-102":
                    path = "/api/confirmations/" + card["id"] + "/confirm"
                    print(api.post(path, json={"session_id": sid}).json(), flush=True)
        with closing(db.connect(config.DB_PATH)) as conn:
            print("refund", dict(shop.get_refund(conn, boris, "A-102") or {}))
            print("certificate", dict(shop.get_certificate(conn, anna, "A-105") or {}))


if __name__ == "__main__":
    main()
