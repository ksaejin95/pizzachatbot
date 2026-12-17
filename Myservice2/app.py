"""피자가게 주문 챗봇 (Streamlit)

실행: python -m streamlit run app.py
화면: 왼쪽 사이드바 = 설정·필터
      오른쪽 = 위에서부터 AI 응답 영역(대화 기록) → 결과·차트 영역 → 입력창
"""
import streamlit as st

import backend

st.set_page_config(page_title="피자가게 주문 챗봇", page_icon=":material/local_pizza:", layout="wide")

BOT_AVATAR = "🍕"   # 답변 캐릭터 아이콘 (이모지나 이미지 파일 경로로 바꿀 수 있어요)

# ── 상태: 대화 기록·주문 기록은 st.session_state 에 저장 ──
if "messages" not in st.session_state:
    st.session_state.messages = [backend.welcome_message()]
if "orders" not in st.session_state:
    st.session_state.orders = {}      # 임시 주문번호 → 주문 내용 {1001: {"items": [...], "status": "접수"}}
    st.session_state.waiting = None   # 주문번호를 물어보고 기다리는 중이면 그 내용

# ── 입력창 (화면 맨 아래 고정). 먼저 읽어서 이번 실행에 바로 반영 ──
prompt = st.chat_input("예: 페퍼로니 라지 얼마예요? / 콤비네이션 미디엄 2판 주문할게요")
if prompt:
    with st.spinner("답변을 만드는 중…"):
        user_msg, bot_msg, result = backend.chat(              # 안에서 mock_ai.ask() 호출
            prompt, orders=st.session_state.orders, waiting=st.session_state.waiting)
    st.session_state.messages += [user_msg, bot_msg]
    st.session_state.orders = backend.update_orders(st.session_state.orders, result)
    st.session_state.waiting = result["waiting"]

# ── 왼쪽 사이드바: 설정 · 필터 ──
with st.sidebar:
    st.header("필터", divider="gray")
    shown = st.multiselect("대화 기록에 보일 질문", backend.INTENT_ORDER, default=backend.INTENT_ORDER)

    st.space("medium")
    if st.button("대화 새로 시작", icon=":material/restart_alt:", width="stretch"):
        for key in ["messages", "orders", "waiting"]:   # 대화와 임시 주문번호 모두 처음부터
            del st.session_state[key]
        st.rerun()

# ── 오른쪽 위: AI 응답 영역 (대화 기록) ──
st.title("피자가게 주문 챗봇")
st.subheader("AI 응답 영역", divider="gray")
with st.container(height=360, border=True):
    for m in backend.filter_messages(st.session_state.messages, shown):
        # 답변 캐릭터: 피자 🍕 (손님은 기본 아이콘)
        with st.chat_message(m["role"], avatar=BOT_AVATAR if m["role"] == "assistant" else None):
            st.markdown(m["text"].replace("\n", "  \n"))        # 줄바꿈 유지
            if m["role"] == "user" and m["intent"]:
                st.caption(f"의도: {m['intent']}")

# ── 오른쪽 가운데: 결과 · 차트 영역 ──
st.subheader("결과 · 차트", divider="gray")
left, right = st.columns(2, gap="medium")

with left:   # 많이 물어본 메뉴 차트
    menus = backend.menu_counts(st.session_state.messages)
    with st.container(border=True):
        st.markdown("**많이 물어본 메뉴**")
        if menus.empty:
            st.caption("아직 메뉴 이야기가 없어요. 입력창에 메뉴를 물어보세요.")
        else:
            st.echarts_chart(
                {
                    "dataset": {"source": menus},
                    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                    "grid": {"left": 8, "right": 16, "top": 16, "bottom": 8, "containLabel": True},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value", "minInterval": 1},
                    "series": [{"type": "bar", "encode": {"x": "메뉴", "y": "언급 수"},
                                "itemStyle": {"color": "#257de0", "borderRadius": [4, 4, 0, 0]}}],
                },
                height=230,
                alt="손님이 메뉴 이름을 말한 횟수 막대 차트 (많은 순)",
            )

with right:  # 의도별 질문 수 차트
    counts = backend.intent_counts(st.session_state.messages)
    with st.container(border=True):
        st.markdown("**질문 종류**")
        st.echarts_chart(
            {
                "dataset": {"source": counts},
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "grid": {"left": 8, "right": 16, "top": 16, "bottom": 8, "containLabel": True},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value", "minInterval": 1},
                "series": [{"type": "bar", "encode": {"x": "의도", "y": "질문 수"},
                            "itemStyle": {"color": "#257de0", "borderRadius": [4, 4, 0, 0]}}],
            },
            height=230,
            alt="손님 질문을 메뉴·주문·추가·매장·환불·기타로 나눈 건수 막대 차트",
        )
