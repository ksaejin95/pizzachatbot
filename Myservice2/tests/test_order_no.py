# tests/test_order_no.py
# 임시 주문번호: 발급 → 환불 / 추가 주문 (실행: python -m pytest)
import backend


class Shop:
    """앱의 st.session_state 대신 주문 기록과 '번호 기다리는 중'을 들고 있는 테스트용 가게"""
    def __init__(self):
        self.orders, self.waiting = {}, None

    def say(self, text):
        _, bot, result = backend.chat(text, delay=0, orders=self.orders, waiting=self.waiting)
        self.orders = backend.update_orders(self.orders, result)
        self.waiting = result["waiting"]
        return bot["text"]


def test_order_numbers_count_up():
    shop = Shop()
    assert "주문번호는 1001번" in shop.say("페퍼로니 라지 1판 주세요")
    assert "주문번호는 1002번" in shop.say("치즈 미디엄 1판 주문")
    assert list(shop.orders) == [1001, 1002]


def test_refund_asks_number_then_refunds():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    assert "주문번호를 알려주세요" in shop.say("환불하고 싶어요")
    assert shop.say("1001") == "1001번 주문(페퍼로니 라지 1판, 23,000원) 환불을 접수했어요."
    assert shop.orders[1001]["status"] == "환불"
    assert shop.say("1001번 환불") == "1001번 주문은 이미 환불됐어요."


def test_wrong_number():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    assert shop.say("1005번 주문 취소해 주세요") == "1005번 주문은 찾을 수 없어요. 주문번호를 다시 확인해 주세요."
    # 다시 맞는 번호를 말하면 이어서 환불
    assert "환불을 접수했어요" in shop.say("1001")


def test_add_with_number():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    assert shop.say("1001번에 콜라 2개 추가할게요") == "1001번 주문에 콜라 2개를 추가했어요. 합계 29,000원이에요."
    shop.say("1001번 콜라 1개 주세요")          # 있는 번호로 주문하면 추가로 봄
    assert [(o["menu"], o["qty"]) for o in shop.orders[1001]["items"]] == [("페퍼로니", 1), ("콜라", 3)]


def test_add_asks_number_first():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    assert shop.say("감자튀김 추가 주문할게요") == "추가 주문할 주문번호를 알려 주세요."
    assert shop.say("1001번이요") == "1001번 주문에 감자튀김 1개를 추가했어요. 합계 28,000원이에요."


def test_add_asks_menu_after_number():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    assert "무엇을 추가할까요" in shop.say("1001번 추가 주문할게요")
    assert "콜라 2개를 추가했어요" in shop.say("콜라 2개")


def test_other_question_cancels_waiting():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    shop.say("환불하고 싶어요")
    assert "40분" in shop.say("배달 얼마나 걸려요?")   # 다른 질문에는 그 질문 답
    assert shop.waiting is None


def test_refunded_order_cannot_add():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    shop.say("1001번 환불")
    assert "환불돼서 추가할 수 없어요" in shop.say("1001번에 콜라 추가해 주세요")


def test_number_only():
    shop = Shop()
    shop.say("페퍼로니 라지 1판 주세요")
    assert shop.say("1001").startswith("1001번 주문은 페퍼로니 라지 1판, 23,000원이에요.")
