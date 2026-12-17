# tests/test_mock_ai.py
# 실행: python -m pytest
from mock_ai import ask


# ── 원래 mock_ai.py에 있던 테스트 3개 ──
def test_refund():
    assert ask("환불하고 싶어요", delay=0)["intent"] == "환불"

def test_empty():
    assert ask("   ", delay=0)["intent"] is None

def test_unknown():
    assert ask("안녕하세요", delay=0)["intent"] == "기타"


# ── requirements.md 의 AI 입력 → 출력 예시 3개 ──
def test_example_price():
    r = ask("페퍼로니 라지 얼마예요?", delay=0)
    assert r["intent"] == "메뉴"
    assert r["reply"] == "페퍼로니 라지는 23,000원이에요. 치즈 추가는 2,000원이에요."

def test_example_order():
    r = ask("콤비네이션 미디엄 2판 주문할게요", delay=0)
    assert r["intent"] == "주문"
    assert r["reply"] == "콤비네이션 미디엄 2판을 담았어요. 합계 38,000원이에요. 배달과 포장 중 어떤 걸로 할까요? 주문번호는 1001번이에요. 환불이나 추가 주문 때 알려 주세요."
    assert r["order"] == [{"menu": "콤비네이션", "size": "미디엄", "qty": 2, "price": 38000}]

def test_example_store():
    r = ask("지금 배달 되나요? 얼마나 걸려요?", delay=0)
    assert r["intent"] == "매장"
    assert r["reply"] == "영업시간은 오전 11시~오후 11시예요. 지금 주문하면 약 40분 걸려요."


# ── 매장 위치 ──
def test_location():
    for text in ["가게 위치가 어디예요?", "매장 어디에 있어요?", "위치 알려주세요"]:
        r = ask(text, delay=0)
        assert r["intent"] == "매장"
        assert r["reply"] == "대전의 좋은동 입니다."
    # 배달 지역을 묻는 "어디"는 위치가 아니라 배달 지역 안내
    assert "반경 3km" in ask("배달 지역 어디까지예요?", delay=0)["reply"]


# ── requirements.md 의 완료 기준 (시연 흐름) ──
def test_demo_flow():
    assert "페퍼로니" in ask("메뉴 보여줘", delay=0)["reply"]                  # 메뉴 목록
    order = ask("페퍼로니 라지 1판 주문", delay=0)
    assert order["order"][0]["price"] == 23000                                    # 장바구니 + 합계
    assert "40분" in ask("배달 얼마나 걸려요?", delay=0)["reply"]                # 배달 시간
    assert ask("치킨 있어요?", delay=0)["reply"] == "메뉴, 주문, 매장 정보 중 무엇이 궁금하세요?"   # 되묻기


# ── 음료 · 사이드 ──
def test_extras_price():
    assert ask("콜라 얼마예요?", delay=0)["reply"] == "콜라는 3,000원이에요."
    assert ask("스프라이트 가격", delay=0)["reply"] == "스프라이트는 3,000원이에요."
    assert ask("감자튀김 얼마예요?", delay=0)["reply"] == "감자튀김은 5,000원이에요."
    assert ask("스파게티 얼마예요?", delay=0)["reply"] == "스파게티는 6,000원이에요."
    assert ask("음료 뭐 있어요?", delay=0)["reply"] == "음료는 콜라 3,000원 / 스프라이트 3,000원이에요."
    assert ask("사이드 메뉴 알려줘", delay=0)["reply"] == "사이드 메뉴는 감자튀김 5,000원 / 스파게티 6,000원이에요."
    assert "스파게티는 6,000원" in ask("파스타 있어요?", delay=0)["reply"]     # 파스타 → 스파게티


def test_menu_shows_extras():
    reply = ask("메뉴 보여줘", delay=0)["reply"]
    assert "콜라 3,000원" in reply and "감자튀김 5,000원" in reply


def test_menu_without_word_menu():
    # "메뉴" 단어가 없어도 메뉴로 알아들음
    for q in ["뭐 팔아요?", "뭐 있어요?", "먹을 거 뭐 있어?", "판매하는 거 알려줘"]:
        r = ask(q, delay=0)
        assert r["intent"] == "메뉴", q
        assert "콜라 3,000원" in r["reply"], q


def test_order_with_extras():
    # 품목마다 수량을 따로 읽음
    r = ask("페퍼로니 라지 1판이랑 콜라 2개, 감자튀김 주세요", delay=0)
    assert r["order"] == [
        {"menu": "페퍼로니", "size": "라지", "qty": 1, "price": 23000},
        {"menu": "콜라", "size": "-", "qty": 2, "price": 6000},
        {"menu": "감자튀김", "size": "-", "qty": 1, "price": 5000},
    ]
    assert r["reply"] == "페퍼로니 라지 1판, 콜라 2개, 감자튀김 1개를 담았어요. 합계 34,000원이에요. 배달과 포장 중 어떤 걸로 할까요? 주문번호는 1001번이에요. 환불이나 추가 주문 때 알려 주세요."


def test_quantity_per_item():
    # 예전에는 '두 판'이 모든 피자에 적용됐는데, 이제 품목별로 따로
    order = ask("치즈 두 판이랑 페퍼로니 주세요", delay=0)["order"]
    assert [(o["menu"], o["qty"]) for o in order] == [("치즈", 2), ("페퍼로니", 1)]


# ── 도착 예상 시간 (오타 포함) ──
def test_arrival_time():
    for q in ["주문 도착 예상시간 알려줘", "주문 애상시간", "예쌍 시간 얼마예요?", "언제 도착해요?",
              "피자 언제 와요?", "얼마냐 걸려요?"]:
        r = ask(q, delay=0)
        assert r["intent"] == "매장", q
        assert "40분" in r["reply"], q


def test_arrival_time_with_order_no():
    orders = {1001: {"items": [], "status": "접수"}}
    r = ask("1001번 주문 도착 애상시간", delay=0, orders=orders)
    assert r["reply"] == "1001번 주문은 주문 후 약 40분 뒤에 도착할 예정이에요."
