# tests/test_backend.py
# backend.py 데이터 처리 테스트 (실행: python -m pytest)
import backend


def test_chat_records():
    # 손님 기록과 AI 기록이 같은 의도로 만들어짐
    user, bot, result = backend.chat("콤비네이션 미디엄 2판 주문할게요", delay=0)
    assert (user["role"], bot["role"]) == ("user", "assistant")
    assert user["intent"] == bot["intent"] == "주문"
    assert result["order"][0]["price"] == 38000


def test_cart_merge():
    # 같은 피자·사이즈는 수량과 금액이 합쳐짐
    cart = backend.add_to_cart([], [{"menu": "페퍼로니", "size": "라지", "qty": 1, "price": 23000}])
    cart = backend.add_to_cart(cart, [{"menu": "페퍼로니", "size": "라지", "qty": 2, "price": 46000}])
    assert cart == [{"menu": "페퍼로니", "size": "라지", "qty": 3, "price": 69000}]


def test_pickup_discount():
    # 포장이면 20% 할인
    cart = [{"menu": "치즈", "size": "라지", "qty": 1, "price": 21000}]
    assert backend.cart_total(cart, pickup=False)["total"] == 21000
    assert backend.cart_total(cart, pickup=True) == {"subtotal": 21000, "discount": 4200, "total": 16800}


def test_filter_and_counts():
    messages = [backend.welcome_message()]
    for text in ["메뉴 보여줘", "배달 얼마나 걸려요?", "페퍼로니 라지 1판 주문"]:
        user, bot, _ = backend.chat(text, delay=0)
        messages += [user, bot]
    # 필터: 주문만 고르면 인사 + 주문 대화 2개
    assert len(backend.filter_messages(messages, ["주문"])) == 3
    # 차트: 손님 질문만 의도별로 셈
    counts = dict(backend.intent_counts(messages).values)
    assert counts == {"메뉴": 1, "주문": 1, "추가": 0, "매장": 1, "환불": 0, "기타": 0}


def test_menu_counts():
    # 손님 말만 세고, 별명("파스타")은 메뉴판 이름으로 셈
    msgs = [
        {"role": "user", "text": "페퍼로니 라지 얼마예요?"},
        {"role": "assistant", "text": "페퍼로니 라지는 23,000원이에요."},
        {"role": "user", "text": "페퍼로니랑 파스타 주세요"},
    ]
    table = backend.menu_counts(msgs)
    assert table.to_dict("records") == [{"메뉴": "페퍼로니", "언급 수": 2}, {"메뉴": "스파게티", "언급 수": 1}]
