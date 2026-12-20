"""바깥 서비스 연결 (메일, 일정, 스마트홈, 휴대폰).

- accounts.py : 연결한 계정 목록 (비밀값 없이 data/connect/accounts.json)
- secrets.py  : 비밀번호·토큰 저장 (윈도우 자격 증명 관리자, 없으면 윈도우 DPAPI 로 암호화한 파일)
- oauth.py    : 마이크로소프트·구글 로그인 (브라우저에서 한 번 로그인, 그 뒤엔 토큰 갱신)
- wizard.py   : `jarvis 연결` 로 계정 추가·시험
"""
