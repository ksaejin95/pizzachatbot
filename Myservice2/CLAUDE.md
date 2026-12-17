# 프로젝트 규칙
- Streamlit 앱 (피자가게 주문 챗봇). 실행: streamlit run app.py
- 파일 역할:
  app.py(화면), backend.py(데이터 처리),
  mock_ai.py(AI 응답)
- AI 응답은 반드시 mock_ai.ask() 만 호출한다.
  외부 API 호출 금지.
- 대화 기록·장바구니 등 상태는 st.session_state 에 저장한다.
- 요구사항은 requirements.md 를 따른다.
- 테스트: python -m pytest (tests/ 폴더)
- 코드에 한국어 주석을 단다.
