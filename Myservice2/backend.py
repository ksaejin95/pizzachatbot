"""데이터 처리: 대화 기록, 장바구니, 합계, 차트용 집계

화면(Streamlit) 코드는 넣지 않습니다. 그래서 pytest로 바로 테스트할 수 있습니다.
AI 응답은 mock_ai.ask() 로만 받습니다.
"""
import uuid
from datetime import datetime

import pandas as pd

import mock_ai

INTENT_ORDER = ["메뉴", "주문", "추가", "매장", "환불", "기타"]
PICKUP_DISCOUNT = 0.20   # 포장 주문 할인율 (Nice 2)

WELCOME = "안녕하세요! 저는 피자가게 도우미 피자콩이에요 🍕 메뉴·가격, 주문, 매장 정보를 물어보세요!"


def welcome_message() -> dict:
    """첫 화면 인사 메시지"""
    return {"id": uuid.uuid4().hex, "role": "assistant", "text": WELCOME,
            "intent": None, "time": datetime.now()}


def chat(text: str, delay: float = 0.5, orders: dict | None = None,
         waiting: dict | None = None) -> tuple[dict, dict, dict]:
    """손님 메시지 → (손님 기록, AI 기록, mock_ai 결과 전체)

    orders, waiting 은 st.session_state 에 저장해 둔 주문 기록과 '번호 기다리는 중' 정보
    """
    result = mock_ai.ask(text, delay=delay, orders=orders, waiting=waiting)
    now = datetime.now()
    user = {"id": uuid.uuid4().hex, "role": "user", "text": text, "intent": result["intent"], "time": now}
    bot = {"id": uuid.uuid4().hex, "role": "assistant", "text": result["reply"], "intent": result["intent"], "time": now}
    return user, bot, result


def update_orders(orders: dict, result: dict) -> dict:
    """mock_ai 결과대로 주문 기록 바꾸기: 새 주문 저장 / 메뉴 추가 / 환불 표시"""
    new = {no: {"items": list(o["items"]), "status": o["status"]} for no, o in orders.items()}
    no, action = result["order_no"], result["action"]
    if action == "new":
        new[no] = {"items": list(result["order"]), "status": "접수"}
    elif action == "add":
        new[no]["items"] = add_to_cart(new[no]["items"], result["order"])   # 같은 메뉴는 수량 합치기
    elif action == "refund":
        new[no]["status"] = "환불"
    return new


def add_to_cart(cart: list[dict], order: list[dict]) -> list[dict]:
    """장바구니에 담기: 같은 피자·사이즈는 수량을 합친다"""
    merged = [dict(item) for item in cart]
    for o in order:
        same = next((c for c in merged if c["menu"] == o["menu"] and c["size"] == o["size"]), None)
        if same:
            same["qty"] += o["qty"]
            same["price"] += o["price"]
        else:
            merged.append(dict(o))
    return merged


def cart_total(cart: list[dict], pickup: bool) -> dict:
    """합계: 상품 금액, 포장 할인, 결제 금액"""
    subtotal = sum(c["price"] for c in cart)
    discount = int(subtotal * PICKUP_DISCOUNT) if pickup else 0
    return {"subtotal": subtotal, "discount": discount, "total": subtotal - discount}


def filter_messages(messages: list[dict], intents: list[str]) -> list[dict]:
    """대화 기록 필터: 고른 의도의 대화만 (인사 메시지는 항상 보임)"""
    return [m for m in messages if m["intent"] is None or m["intent"] in intents]


def intent_counts(messages: list[dict]) -> pd.DataFrame:
    """차트용: 손님 질문을 의도별로 센 표"""
    asked = [m["intent"] for m in messages if m["role"] == "user" and m["intent"]]
    counts = pd.Series(asked, dtype="object").value_counts().reindex(INTENT_ORDER, fill_value=0)
    return counts.rename_axis("의도").reset_index(name="질문 수")


def menu_counts(messages: list[dict]) -> pd.DataFrame:
    """차트용: 손님이 메뉴 이름을 말한 횟수 (많은 순, 한 번도 안 나온 메뉴는 뺌)"""
    names = list(mock_ai.MENU) + list(mock_ai.EXTRAS)
    counts = {name: 0 for name in names}
    for m in messages:
        if m["role"] != "user":
            continue
        text = m["text"]
        for alias, name in mock_ai.ALIASES.items():   # "파스타" → "스파게티"
            text = text.replace(alias, name)
        for name in names:
            counts[name] += text.count(name)
    table = pd.DataFrame(counts.items(), columns=["메뉴", "언급 수"])
    return table[table["언급 수"] > 0].sort_values("언급 수", ascending=False, kind="stable").reset_index(drop=True)
