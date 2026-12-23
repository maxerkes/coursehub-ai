"""Fixed, generator-independent document search benchmark."""
import json
from statistics import mean

from backend.rag import TOP_K, index

# Each positive has one target section. None means no matching information.
QUERIES = [
    ("Входит ли API модели в цену разработки ИИ-агентов?", "Разработка ИИ-агентов"),
    ("Будут ли лекции на новогодних каникулах?", "Разработка ИИ-агентов"),
    ("Сколько оперативной памяти нужно для Docker и Kubernetes?", "Docker и Kubernetes"),
    ("Нужно ли ставить POSTGRESQL для практики?", "SQL с нуля"),
    ("Как долго доступны записи лекций после окончания курса?", "Как устроены курсы"),
    ("Сколько часов в неделю занимает Git для команды?", "Git для команды"),
    ("При каком прогрессе ещё можно оформить возврат?", "Возврат"),
    ("Условия выдачи сертификатов", "Сертификат"),
    ("Когда деньги вернутся на карту?", "Возврат"),
    ("Достаточно ли номера заказа без электронной почты?", "Кто спрашивает"),
    ("Можно ли передать покупку другому покупателю?", "Чего не делаем"),
    ("Где учат строить графики в Matplotlib?", "Python для анализа данных"),
    ("Для какой программы нужна видеокарта или облако?", "LLM-инженерия"),
    ("Где изучают asyncio и pytest?", "Продвинутый Python"),
    ("Какой курс разбирает проверку гипотез и A/B-тесты?", "Статистика для аналитиков"),
    ("В какой программе итоговый проект на данных Kaggle?", "Машинное обучение"),
    ("Каков адрес общежития?", None),
    ("Есть ли рассрочка через Сбербанк?", None),
    ("Организуют ли стажировки в Яндексе?", None),
    ("Есть ли субтитры к лекциям?", None),
]


def benchmark():
    rows = []
    for query, expected in QUERIES:
        hits = index().search(query, limit=3)
        headings = [h["heading"] for h in hits]
        rows.append(dict(query=query, expected=expected, headings=headings,
                         rank=headings.index(expected)+1 if expected in headings else 0))
    positive = [r for r in rows if r["expected"]]
    negative = [r for r in rows if not r["expected"]]
    stats = {}
    for k in (1, 2, 3):
        ranks = [r["rank"] if r["rank"] <= k else 0 for r in positive]
        stats[k] = dict(hits=sum(bool(rank) for rank in ranks),
                        hit_rate=mean(bool(rank) for rank in ranks),
                        mrr=mean(1/rank if rank else 0 for rank in ranks))
    return dict(top_k=TOP_K, positive=len(positive), negative=len(negative),
                empty_negative=sum(not r["headings"] for r in negative), stats=stats, rows=rows)


if __name__ == "__main__":
    print(json.dumps(benchmark(), ensure_ascii=False, indent=2))
