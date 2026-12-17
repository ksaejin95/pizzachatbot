"""피자가게 가짜 AI (규칙 기반)

앱은 ask() 만 호출합니다. 외부 API는 호출하지 않습니다.
반환 형식:
    {"intent": "메뉴" | "주문" | "추가" | "매장" | "환불" | "기타" | None,
     "reply": "답변 문장",
     "order": [ {"menu", "size", "qty", "price"} ... ]   ← 주문·추가일 때만 내용이 있음
     "order_no": 1001 같은 주문번호 (없으면 None),
     "action": "new"(새 주문) | "add"(추가) | "refund"(환불) | None   ← backend가 주문 기록을 바꿀 일
     "waiting": 주문번호를 기다리는 중이면 {"action": "환불" 또는 "추가", ...}, 아니면 None
    }
주문 기록(orders)은 기억하지 않고 backend가 넘겨줘요. 여기서는 판단과 답변만 해요.
가격·시간은 예시 숫자입니다. 아래 MENU, DRINKS, SIDES, STORE 만 고치면 답변이 바뀝니다.
"""
import re
import time

# ① 메뉴판: 피자 이름 → 사이즈별 가격(원)
MENU = {
    "페퍼로니": {"미디엄": 17000, "라지": 23000},
    "콤비네이션": {"미디엄": 19000, "라지": 25000},
    "불고기": {"미디엄": 20000, "라지": 26000},
    "치즈": {"미디엄": 15000, "라지": 21000},
}
TOPPING_PRICE = 2000          # 치즈 등 토핑 추가 요금
DEFAULT_SIZE = "라지"         # 사이즈를 말하지 않으면 라지로

# 음료 · 사이드: 이름 → 가격(원). 사이즈 없음, "개" 단위
DRINKS = {"콜라": 3000, "스프라이트": 3000}
SIDES = {"감자튀김": 5000, "스파게티": 6000}
EXTRAS = {**DRINKS, **SIDES}

# 손님이 다르게 부르는 이름 → 메뉴판 이름
ALIASES = {"파스타": "스파게티", "감튀": "감자튀김", "후렌치후라이": "감자튀김", "사이다": "스프라이트"}

# 자주 나는 오타 → 바른 말 (새 오타가 보이면 여기에 한 줄씩 추가)
TYPOS = {"애상": "예상", "예쌍": "예상", "에상": "예상", "얘상": "예상", "예샹": "예상", "얘쌍": "예상",
         "도챡": "도착", "도작": "도착", "되착": "도착", "얼마냐": "얼마나", "걸료": "걸려"}

# 도착·배달 시간을 묻는 말 ("주문 도착 예상시간"의 "주문"을 새 주문으로 오해하지 않게 먼저 확인)
TIME_WORDS = ["예상", "도착", "언제 와", "언제와", "언제 오", "언제오", "얼마나 걸", "몇 분", "몇분", "걸려"]

# ② 매장 정보
STORE = {
    "location": "대전의 좋은동",   # 매장 위치 (예시)
    "hours": "오전 11시~오후 11시",
    "area": "가게 반경 3km",
    "delivery_min": 40,
}

# ③ 의도 사전: 위에서부터 먼저 걸리는 의도가 우선
#    (매장을 메뉴보다 먼저 봐요: "얼마나 걸려요"의 "얼마"를 가격 질문으로 오해하지 않게)
INTENTS = {
    "환불": ["환불", "취소", "반품"],
    "추가": ["추가 주문", "추가주문", "추가할", "추가해", "추가요", "더 시킬", "더 주문"],
    "주문": ["주문", "시킬", "시켜", "담아", "주세요"],
    "매장": ["배달", "영업", "몇 시", "몇시", "걸려", "지역", "포장", "위치", "어디"],
    "메뉴": ["메뉴", "얼마예요", "얼마에요", "가격", "토핑", "종류", "음료", "마실", "사이드",
            # "메뉴"라는 단어 없이 묻는 표현
            "뭐 팔", "뭘 팔", "뭐팔", "판매", "뭐 있", "뭐있", "뭐가 있", "먹을"]
            + list(MENU) + list(EXTRAS),
}

# ④ 응답 템플릿
TEMPLATES = {
    "환불": "주문 취소·환불은 조리 시작 전이면 바로 가능해요. 주문번호를 알려주세요.",
    "기타": "메뉴, 주문, 매장 정보 중 무엇이 궁금하세요?",
}

SIZE_WORDS = {"라지": ["라지", "large", "L사이즈", "엘"], "미디엄": ["미디엄", "medium", "M사이즈", "엠"]}
KOREAN_NUM = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5}


def ask(text: str, delay: float = 0.5, orders: dict | None = None, waiting: dict | None = None) -> dict:
    """손님 메시지 한 개를 받아 의도와 답변을 돌려준다 (앱에서 AI를 부르는 유일한 입구)

    delay: 진짜 AI처럼 기다리는 시간(초). 테스트에서는 0
    orders: 지금까지의 주문 기록 {1001: {"items": [...], "status": "접수" 또는 "환불"}}
    waiting: 바로 전에 주문번호를 물어본 경우 그 내용 (아니면 None)
    """
    if delay:
        time.sleep(delay)
    orders = orders or {}
    t = text.strip()
    for alias, name in ALIASES.items():   # "파스타" → "스파게티" 처럼 메뉴판 이름으로 바꿔 읽기
        t = t.replace(alias, name)
    for typo, right in TYPOS.items():     # "애상시간" → "예상시간" 처럼 오타 고쳐 읽기
        t = t.replace(typo, right)

    # 빈 입력: 의도 없음
    if not t:
        return result(None, "메시지를 입력해 주세요.")

    # 주문번호(숫자 4자리)를 찾고, 메뉴 수량으로 헷갈리지 않게 문장에서는 지워 둠
    no = find_order_no(t)
    t = re.sub(r"\d{4}\s*번?", " ", t).strip()

    # 위치 질문은 먼저 확인 ("위치 알려주세요"의 "주세요"를 주문으로 오해하지 않게)
    if asks_location(t):
        return result("매장", f"{STORE['location']} 입니다.")

    # 도착 예상 시간 질문 (환불·추가 주문 문장은 제외)
    if any(w in t for w in TIME_WORDS) and not any(w in t for w in INTENTS["환불"] + INTENTS["추가"]):
        return time_reply(t, no, orders)

    intent = next((name for name, words in INTENTS.items() if any(w in t for w in words)), "기타")

    # 주문번호를 기다리던 중이면 이어서 처리
    if waiting:
        if intent == "기타" and no:                       # "1001" 처럼 번호만 말함
            intent = waiting["action"]
        elif (waiting["action"] == "추가" and waiting.get("order_no") and not no
              and intent in ("메뉴", "주문", "기타") and parse_order(t)):   # "콜라 2개" 처럼 메뉴만 말함
            intent, no = "추가", waiting["order_no"]
    # "1001번 콜라 주세요" 처럼 있는 번호로 주문하면 추가 주문으로
    if intent == "주문" and no in orders:
        intent = "추가"

    if intent == "환불":
        return refund_reply(no, orders)
    if intent == "추가":
        items = parse_order(t)
        if not items and waiting and waiting["action"] == "추가":
            items = waiting.get("items", [])                # 번호를 묻기 전에 말한 메뉴
        return add_reply(no, items, orders)
    if intent == "주문":
        order = parse_order(t)
        if not order:   # "주문할게요"처럼 메뉴가 없으면 메뉴를 물어봄
            return result("주문", "어떤 메뉴를 몇 개 드릴까요? " + menu_text())
        new_no = max(orders, default=1000) + 1             # 1001, 1002, ... 순서로 발급
        reply = order_reply(order) + f" 주문번호는 {new_no}번이에요. 환불이나 추가 주문 때 알려 주세요."
        return result("주문", reply, order=order, order_no=new_no, action="new")
    if intent == "메뉴":
        return result("메뉴", menu_reply(t))
    if intent == "매장":
        return result("매장", store_reply(t))
    if no:          # 번호만 말했을 때
        return number_reply(no, orders)
    return result(intent, TEMPLATES[intent])


def result(intent, reply, order=None, order_no=None, action=None, waiting=None) -> dict:
    """ask()가 돌려주는 모양을 항상 같게 맞춰 줌"""
    return {"intent": intent, "reply": reply, "order": order or [],
            "order_no": order_no, "action": action, "waiting": waiting}


# ── 답변 만들기 ──
def won(n: int) -> str:
    """23000 → '23,000원'"""
    return f"{n:,}원"


def find_size(t: str) -> str | None:
    """문장에서 사이즈 찾기 (없으면 None)"""
    return next((size for size, words in SIZE_WORDS.items() if any(w in t for w in words)), None)


def josa(word: str, with_final: str, without_final: str) -> str:
    """받침에 맞는 조사 붙이기: josa('콜라','은','는') → '콜라는', josa('콤비네이션','은','는') → '콤비네이션은'"""
    last = word[-1]
    has_final = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return word + (with_final if has_final else without_final)


def price_list(items: dict) -> str:
    """'콜라 3,000원 / 스프라이트 3,000원'"""
    return " / ".join(f"{name} {won(p)}" for name, p in items.items())


def menu_text() -> str:
    """전체 메뉴판 한 줄씩 (피자, 음료, 사이드)"""
    lines = [f"{name} 미디엄 {won(p['미디엄'])} / 라지 {won(p['라지'])}" for name, p in MENU.items()]
    lines.append(f"음료: {price_list(DRINKS)}")
    lines.append(f"사이드: {price_list(SIDES)}")
    return "\n" + "\n".join(lines) + f"\n토핑 추가는 {won(TOPPING_PRICE)}이에요."


def menu_reply(t: str) -> str:
    """가격 질문: 피자·음료·사이드 이름이 있으면 그것만, 없으면 종류별 또는 전체 메뉴"""
    name = next((n for n in MENU if n in t), None)
    if name:
        size = find_size(t)
        if size:   # 예시 1: "페퍼로니 라지 얼마예요?"
            return f"{name} {size}는 {won(MENU[name][size])}이에요. 치즈 추가는 {won(TOPPING_PRICE)}이에요."
        p = MENU[name]
        return f"{josa(name, '은', '는')} 미디엄 {won(p['미디엄'])}, 라지 {won(p['라지'])}이에요."

    extra = next((n for n in EXTRAS if n in t), None)
    if extra:      # "콜라 얼마예요?" → "콜라는 3,000원이에요."
        return f"{josa(extra, '은', '는')} {won(EXTRAS[extra])}이에요."
    if "음료" in t or "마실" in t:
        return f"음료는 {price_list(DRINKS)}이에요."
    if "사이드" in t:
        return f"사이드 메뉴는 {price_list(SIDES)}이에요."
    return "메뉴를 알려드릴게요." + menu_text()


def read_qty(segment: str) -> int:
    """'2판', '3개', '두 개' 같은 수량 읽기 (없으면 1)"""
    m = re.search(r"(\d+)\s*(판|개|잔|캔|병)", segment)
    if m:
        return int(m.group(1))
    for word, n in KOREAN_NUM.items():
        if re.search(word + r"\s*(판|개|잔|캔|병)", segment):
            return n
    return 1


def parse_order(t: str) -> list[dict]:
    """주문 문장에서 메뉴·사이즈·수량 뽑기 (예: '콤비네이션 미디엄 2판이랑 콜라 2개')

    메뉴 이름이 나온 위치부터 다음 메뉴 이름 전까지를 그 메뉴의 설명으로 보고
    사이즈와 수량을 각각 읽어요.
    """
    names = list(MENU) + list(EXTRAS)
    found = sorted((t.find(n), n) for n in names if n in t)
    whole_size = find_size(t)
    order = []
    for i, (pos, name) in enumerate(found):
        end = found[i + 1][0] if i + 1 < len(found) else len(t)
        segment = t[pos:end]
        qty = read_qty(segment)
        if name in MENU:
            size = find_size(segment) or whole_size or DEFAULT_SIZE
            order.append({"menu": name, "size": size, "qty": qty, "price": MENU[name][size] * qty})
        else:
            order.append({"menu": name, "size": "-", "qty": qty, "price": EXTRAS[name] * qty})
    return order


def order_reply(order: list[dict]) -> str:
    """예시 2: '콤비네이션 미디엄 2판을 담았어요. 합계 38,000원이에요. ...'"""
    return f"{josa(items_text(order), '을', '를')} 담았어요. 합계 {won(order_total(order))}이에요. 배달과 포장 중 어떤 걸로 할까요?"


def asks_location(t: str) -> bool:
    """매장 위치를 묻는지: "위치"가 있거나, 배달 지역이 아닌 "어디"를 물을 때 (메뉴 이름이 있으면 제외)"""
    if any(name in t for name in list(MENU) + list(EXTRAS)):
        return False
    return "위치" in t or ("어디" in t and "지역" not in t and "배달" not in t)


def time_reply(t: str, no: int | None, orders: dict) -> dict:
    """도착 예상 시간: 주문번호를 말하면 그 주문 기준으로, 아니면 매장 안내(예시 3)"""
    if no in orders and orders[no]["status"] != "환불":
        return result("매장", f"{no}번 주문은 주문 후 약 {STORE['delivery_min']}분 뒤에 도착할 예정이에요.", order_no=no)
    return result("매장", store_reply(t))


def store_reply(t: str) -> str:
    """예시 3: 영업시간 + 예상 배달 시간 (지역을 물으면 배달 지역도)"""
    reply = f"영업시간은 {STORE['hours']}예요. 지금 주문하면 약 {STORE['delivery_min']}분 걸려요."
    if "지역" in t or "어디" in t:   # "배달 지역 어디까지예요?" 같은 질문
        reply += f" 배달 가능 지역은 {STORE['area']}예요."
    return reply


# ── 주문번호 (임시) ──
def find_order_no(t: str) -> int | None:
    """문장에서 숫자 4자리 주문번호 찾기: '1001번 환불' → 1001"""
    m = re.search(r"(?<!\d)(\d{4})(?!\d)", t)
    return int(m.group(1)) if m else None


def items_text(items: list[dict]) -> str:
    """'페퍼로니 라지 1판, 콜라 2개'"""
    return ", ".join(f"{o['menu']} {o['size']} {o['qty']}판" if o["menu"] in MENU else f"{o['menu']} {o['qty']}개"
                     for o in items)


def order_total(items: list[dict]) -> int:
    return sum(o["price"] for o in items)


def not_found(no: int) -> str:
    return f"{no}번 주문은 찾을 수 없어요. 주문번호를 다시 확인해 주세요."


def refund_reply(no: int | None, orders: dict) -> dict:
    """환불: 번호가 없으면 묻고, 있으면 확인 후 접수"""
    if no is None:
        return result("환불", TEMPLATES["환불"], waiting={"action": "환불"})
    if no not in orders:
        return result("환불", not_found(no), waiting={"action": "환불"})
    found = orders[no]
    if found["status"] == "환불":
        return result("환불", f"{no}번 주문은 이미 환불됐어요.")
    reply = f"{no}번 주문({items_text(found['items'])}, {won(order_total(found['items']))}) 환불을 접수했어요."
    return result("환불", reply, order_no=no, action="refund")


def add_reply(no: int | None, items: list[dict], orders: dict) -> dict:
    """추가 주문: 번호와 메뉴가 모두 있어야 처리, 모자라면 물어봄"""
    if no is None:
        return result("추가", "추가 주문할 주문번호를 알려 주세요.", waiting={"action": "추가", "items": items})
    if no not in orders:
        return result("추가", not_found(no), waiting={"action": "추가", "items": items})
    found = orders[no]
    if found["status"] == "환불":
        return result("추가", f"{no}번 주문은 환불돼서 추가할 수 없어요. 새로 주문해 주세요.")
    if not items:
        return result("추가", f"{no}번 주문에 무엇을 추가할까요? 메뉴와 수량을 알려 주세요.",
                      waiting={"action": "추가", "items": [], "order_no": no})
    total = order_total(found["items"]) + order_total(items)
    reply = f"{no}번 주문에 {josa(items_text(items), '을', '를')} 추가했어요. 합계 {won(total)}이에요."
    return result("추가", reply, order=items, order_no=no, action="add")


def number_reply(no: int, orders: dict) -> dict:
    """번호만 말했을 때: 주문 내용을 보여 주고 무엇을 할지 물어봄"""
    if no not in orders:
        return result("기타", not_found(no))
    found = orders[no]
    state = " (환불됨)" if found["status"] == "환불" else ""
    reply = f"{no}번 주문{state}은 {items_text(found['items'])}, {won(order_total(found['items']))}이에요. 환불이나 추가 주문 중 무엇을 도와드릴까요?"
    return result("기타", reply, order_no=no)
