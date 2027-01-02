"""언어 부품이 없을 때 쓰는 간단한 규칙 기반 이해.

언어 부품(Ollama)이 꺼져 있어도 자비스가 기본 일(기억, 검색, 코드 실행, 알림)은 하도록.
"""

from __future__ import annotations

import re

from jarvis.mind.text import tokens

_URL = re.compile(r"https?://\S+")
_CODE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S)
_MIN = re.compile(r"(\d+)\s*(분|시간)\s*(?:뒤|후)")
_CLICK = re.compile(r"(\d+)\s*번\s*(?:눌러|클릭)")
_OPEN = re.compile(r"^(.+?)\s*(?:을|를)?\s*(?:좀\s*)?(?:열어|켜|실행해|실행시켜|실행|띄워|켜\s*봐|열어\s*봐)\s*(?:놔|둬|놔\s*줘|둬\s*줘)?\s*(?:줘|주세요)?\s*$")   # '크롬 열어 놔'도   # '크롬 실행해줘', '메모장 띄워줘'도
_FOLDER = re.compile(r'("?[A-Za-z]:\\[^"\n]+?"?|~[\\/][^\s]+)\s*(?:폴더|프로젝트|에서|의|안)')
_HOTKEY = re.compile(r"((?:ctrl|alt|shift|win)\s*\+\s*[a-z0-9]+(?:\s*\+\s*[a-z0-9]+)*)", re.I)

_MAIL = re.compile(r"(메일|이메일|편지함|받은\s*편지|e-?mail)", re.I)
_CAL = re.compile(r"(일정|스케줄|약속|캘린더|달력)")
_ADDR = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_HOME_ON = re.compile(r"(켜|틀어|열어|올려|돌려|가동|작동\s*시켜|작동해)")
_HOME_OFF = re.compile(r"(꺼|끄|닫아|잠가|잠궈|멈춰|가동\s*(중지|멈춰|그만))")
_HOME_VERB = re.compile(r"\s*(좀\s*)?(켜|꺼|끄|틀어|열어|닫아|잠가|잠궈|올려|내려|멈춰|맞춰|바꿔|돌려|실행|해|가동|작동)\S*(\s*(중지|그만|시켜))?(\s*(줄래|줘요|줘|주세요|줄\s*수\s*있(어|니|나|을까)|놔|둬|봐|놓아|두어)\S*)*\s*\??\s*$")


_WEATHER = re.compile(r"((패딩|롱패딩|겉옷|외투|반팔|반바지|코트|목도리|장갑)\s*(입어야|입고|챙겨|필요|입을까|입어도)|옷\s*(뭐|어떻게|두껍게|얇게)\s*입|세차\s*(해도|할까|하기|괜찮)|빨래\s*(널어도|밖에|말려도|하기\s*좋|해도\s*(돼|될까|되나|괜찮))|날씨|기온|비\s*(많이|좀|조금|계속|아직|또)?\s*(와|오|올|내리)|눈\s*(많이|좀|조금|계속|아직|또)?\s*(와|오|올|내리)|(밖에|오늘|내일|지금)?\s*바람\s*(많이|세게|좀|엄청)?\s*(불어|불까|불|세|강해|강하|어때)|(아침|저녁|밤|낮|내일|모레|오늘|밖|바깥)\S*\s*몇\s*도|우산|미세\s*먼지|초미세|황사|덥|추워|춥|체감\s*온도|습도|자외선|일몰|일출|해\s*(뜨|지)|해\s*(언제|몇\s*시\s*에?)\s*(져|지|떠|뜨)|해\s*질\s*녘|해\s*지는|해\s*뜨는|공기\s*(질|어때))")
_BRIEF = re.compile(r"(오늘\s*(어때|어떻게\s*돼|뭐\s*있|브리핑|뭐\s*해\s*\??$|뭐\s*하지\s*\??$)|브리핑|상황\s*(보고|알려)|하루\s*정리|오늘\s*(뭐\s*해야\s*(돼|해|하지)|할\s*거\s*(정리|뭐|알려)|요약)|"
                    r"아침\s*보고|요약\s*보고|좋은\s*아침|굿모닝)")
_CLIP = re.compile(r"(복사한|복사해\s*둔|클립보드|방금\s*복사|붙여넣은?\s*거)")
_FILE = re.compile(r"(파일|문서|사진|그림|영상|동영상|음악|pdf|엑셀|워드|한글\s*파일|hwp|ppt|피피티|xlsx|docx)", re.I)
_SYS_STATUS = re.compile(r"(컴퓨터|컴|pc|PC|피씨|cpu|CPU|램|메모리|그래픽\s*카드|gpu|GPU|디스크|저장\s*공간|배터리)\s*"
                         r"(상태|사용량|얼마나|몇|어때|남았|온도|점유)")
_VOL = re.compile(r"(소리|볼륨|음량)")
_MEDIA = re.compile(r"(노래|음악|곡|영상|재생|플레이)")

_TODO = re.compile(r"(할\s*일|해야\s*할\s*(것|거|일)|투두|todo|체크\s*리스트)", re.I)
_OBS = re.compile(r"((마이크|데스크톱\s*오디오|게임\s*소리|게임\s*사운드|브금|bgm|BGM)\s*(볼륨|소리|음량)?\s*(을|를|좀)?\s*(\d{1,3}\s*(%|퍼센트)?\s*(으로|로)|줄여|낮춰|작게|내려|키워|올려|크게|높여)|^\s*(대기|시작|종료|엔딩|오프닝|휴식|쉬는\s*시간|잡담|게임|브레이크|잠시만)\s*화면\s*(으로|로)?\s*(좀\s*)?(바꿔|전환|넘겨|띄워|틀어|돌려)?\S*\s*$|리플레이\s*(버퍼)?\s*(를|을)?\s*(저장|따|남겨)|obs|OBS|오비에스|방송\s*(켜|꺼|끄자|켜자|시작|종료|끝|상태|중이|그만|중지|중단)|(송출|스트리밍|스트림)\s*(을|를|좀)?\s*(켜|꺼|시작|종료|끝|중지|중단|그만|멈춰)|녹화|장면|씬\s*(을|를)?\s*(바꿔|전환|목록)|씬\s*(을|를)?\s*\S+?\s*(으로|로)\s*(바꿔|전환|넘겨|변경)|\S\s*씬\s*(으로|로)\s*(바꿔|전환|넘겨|변경|가)?\S*\s*$|마이크\s*(꺼|켜|음소거)|(데스크톱|데스크탑|데탑)\s*(오디오|소리|사운드)\s*(을|를|좀)?\s*(꺼|켜|음소거)|자리\s*비움\s*화면|^\s*(브금|bgm|BGM|배경\s*음악)\s*(을|를|좀)?\s*(꺼|켜|음소거))")
_NEWS = re.compile(r"(뉴스|소식|헤드라인|기사)")
_PAGE = re.compile(r"(이|지금|보고\s*있는|열린|열어\s*둔)\s*(웹\s*)?(페이지|사이트|글|기사|문서|화면\s*글)\s*(을|를)?\s*(요약|번역|정리|읽어|설명)")
_SELECT = re.compile(r"(선택한|고른|드래그한|블록\s*잡은|잡아\s*둔)\s*(글|거|부분|문장|내용)")

_CHZZK = re.compile(r"(후원|도네|치지직|방송\s*채팅|^\s*(최근|방금|새)\s*채팅\s*(뭐야|뭐\s*있어|없어)?\s*\??\s*$|채팅\s*질문|시청자\s*(채팅|질문|말)|채팅\s*(요약|정리|읽어|그만|몇|보여|뭐|와\s*있)|자주\s*(나오는|묻는|하는)\s*질문)")
_NOTICE = re.compile(r"(방송|뱅온|커뮤니티|휴방|일정)\s*(공지|안내\s*글|공지글)\S*\s*(을|를|좀)?\s*(써|작성|만들|초안|올려)|공지\s*(초안|써\s*줘|작성)|^\s*공지\s*(글)?\s*(좀|하나)?\s*(올려|써|만들어)")   # '방송 공지 올려': 초안만 (어디에도 올리지 않음)
_THUMB = re.compile(r"썸네일\S*\s*(크기|규격|비율|사이즈|용|으로|로)\S*\s*(맞춰|바꿔|만들|잘라)")
_STEAM = re.compile(r"(스팀|steam)", re.I)
_DLWATCH = re.compile(r"다운(로드)?\S*\s*(다\s*)?(끝나면|완료되면|다\s*되면|다\s*받아지면|끝날\s*때)")
_WINLAYOUT = re.compile(r"창\s*(배치|위치|자리|정렬)")
_UNZIP = re.compile(r"(압축\s*(을\s*)?(풀|해제)|(zip|집|7z)\s*(파일)?\S*\s*(좀\s*)?(풀|해제))", re.I)
_ZIP = re.compile(r"(압축\s*(해|좀|시켜|하고)|(zip|집\s*파일)\S*\s*(으로|로)\s*(묶|만들|압축))", re.I)
_BIGF = re.compile(r"(큰|용량\s*큰|무거운|용량\s*많이\s*차지하는)\s*파일\S*\s*(좀\s*)?(찾|뭐|알려|보여|있)")
_DUPF = re.compile(r"(같은|중복(된|되는)?|똑같은|겹치는)\s*파일\S*\s*(좀\s*)?(찾|뭐|알려|보여|있)")
_RESIZE = re.compile(r"(크기|사이즈|용량)?\s*(줄여|작게|축소|리사이즈)")
_SCREC = re.compile(r"(화면|모니터|데스크톱|바탕\s*화면)\S*\s*(\d+\s*(초|분)\s*(동안|만)?\s*)?녹화")
_WEEKLY = re.compile(r"(이번\s*주|일주일|한\s*주|주간)\S*\s*(을\s*|를\s*)?(정리|요약|돌아보|보고|회고|결산)")
_SCHEDIMG = re.compile(r"(방송|뱅온)\s*(일정|스케줄|시간)\s*(표|표를|이미지|그림|사진)\S*\s*(좀\s*)?(만들|그려|뽑아|줘)")
_DICE = re.compile(r"주사위\s*(\d+)?\s*(개|번)?\s*(굴려|던져|돌려)")
_COIN = re.compile(r"동전\s*(좀\s*)?(던져|굴려|뒤집|튕겨)")
_RANGE_PICK = re.compile(r"(\d+)\s*(?:부터|에서|~|-)\s*(\d+)\s*(?:까지)?\s*(?:중|사이)?\S*\s*(?:에서\s*)?(?:숫자\s*)?(?:하나\s*)?(?:만\s*)?(?:좀\s*)?(?:뽑|골라|랜덤)")
_LIST_PICK = re.compile(r"^(?:룰렛\s*(?:돌려\S*)?\s*[:：]\s*)?(.+?)\s*(?:중에서|중에|중|가운데)\s*(?:하나|아무거나|랜덤으로|랜덤)?\s*(?:만\s*)?(?:좀\s*)?(?:골라|뽑아|정해|돌려)")
_ROULETTE = re.compile(r"룰렛\s*(좀\s*)?(돌려|굴려)\S*\s*[:：]?\s*(.*)$")
_CLIPHIST = re.compile(r"(복사\s*(기록|내역|목록|히스토리)|아까\s*복사한\s*(것|거|글)\S*\s*(들\s*)?(보여|뭐|목록|알려))")
_SNIP_SAVE = re.compile(r"(상용구|자주\s*쓰는\s*(문구|말)|문구)\s*(저장|등록|추가|만들어)\S*\s*[:：]\s*(.+?)\s*[=:：]\s*(.+)$", re.S)
_SNIP_USE = re.compile(r"^(.+?)\s*(문구|상용구)?\s*(좀\s*)?(붙여\s*넣어|붙여넣어|입력해|쳐\s*줘|복사해\s*줘)")
_CHARCOUNT = re.compile(r"(글자\s*수|글자수|몇\s*(글자|자))\S*\s*(좀\s*)?(세|알려|몇|뭐|돼|야|\?)")
_WORLDTIME = re.compile(r"((오전|오후|아침|저녁|밤|새벽|낮)?\s*\d{1,2}\s*시\s*(\d{1,2}\s*분)?\s*(면|이면|일\s*때)\s*\S{1,8}\s*(은|는|에선|에서는)\s*\??$|지금\s*몇\s*시|시간\s*(알려|뭐|어때|몇)|몇\s*시(야|예요|에요|지|냐|인지)|시간으로|시차|^\S{1,8}\s*(지금\s*)?(시간|시각)\s*\??$)")
_LIVESET = re.compile(r"(방송|라이브|치지직)\s*(의\s*)?(제목|타이틀|카테고리|태그)|^(방송\s*)?카테고리\s*(를|을)?\s*\S+(\s\S+){0,3}?\s*(으로|로)\s*(좀\s*)?(바꿔|변경)")
_WOL = re.compile(r"(원격\s*(으로)?\s*(켜|부팅)|wol|웨이크\s*온\s*랜|(PC|피씨|컴퓨터|컴|서버)\s*(좀\s*)?(원격으로\s*)?켜\s*줘)", re.I)
_CHAT_SEND = re.compile(r"(채팅\s*(창|방)?\s*(에|으로|에다)\s*[\"'“‘]?(.+?)[\"'”’]?\s*(?:이?라고\s*)?(?:좀\s*)?(?:보내|쳐|올려|써)\s*줘?)")
_CHAT_NOTICE = re.compile(r"(채팅\s*(창\s*)?공지|공지\s*(채팅|로\s*고정))\S*\s*(?:올려|등록|걸어|고정|해)\S*\s*(?:줘)?\s*[:：]?\s*(.*)$")
_CHAT_SET = re.compile(r"(채팅\s*(창\s*)?(을|좀)?\s*(얼려|얼리|녹여)|슬로우\s*모드|저속\s*모드|팔로워\s*(만|전용)|구독자\s*(만|전용)|매니저\s*(만|전용)|이모(티콘|지)\s*(만|모드)|채팅\s*설정|본인\s*인증)")
_DISCORD_POST = re.compile(r"디스코드\S*\s*(공지\S*\s*)?(채널\S*\s*)?(에|에다|으로|로)?\s*")
_QR = re.compile(r"(qr|큐알)\s*(코드)?\S*\s*(만들|뽑|생성|로\s*만)", re.I)
_SCREEN_COPY = re.compile(r"화면\S*\s*(에\s*)?(있는\s*)?(글자|글|텍스트)\S*\s*(복사|따\s*줘|뽑아)")
_FREE = re.compile(r"(빈\s*시간|비는\s*시간|비어\s*있는\s*시간|비어있는\s*시간|남는\s*시간|여유\s*(있는\s*)?시간|한가한\s*시간|시간\s*(비어|되는|돼|있어)|언제\s*(시간|비어))")
_PWATCH = re.compile(r"(바뀌면|달라지면|업데이트\s*되면|새\s*글\s*올라오면|변경되면)\s*(알려|말해)|(페이지|사이트)\S*\s*(지켜|감시)\S*")
_CONVERT = re.compile(r"(mp3|wav|m4a|jpg|jpeg|png|webp)\s*(파일)?\s*(으로|로)\s*(바꿔|변환|만들어|뽑아)", re.I)
_BACKUP = re.compile(r"(프로젝트|폴더|플러그인|코드)\S*\s*(\S+\s*)?백업|백업\s*(해|떠|만들)")
_ACTIVITY = re.compile(r"(오늘|아까|하루\s*종일|어제|그저께|그제)\s*(내가\s*|나\s*)?(뭐|무엇을?|무슨\s*일)\s*(했|하고\s*있었)|^(내가\s*|나\s*)?(방금\s*|아까\s*)?(뭐|무슨\s*일)\s*하고\s*있었(지|더라|어)")
_VOICE = re.compile(r"(목소리|말\s*(빠르기|속도)|(더\s*|좀\s*)?(빠르게|천천히|느리게|빨리)\s*말|^말\s*(좀\s*)?(천천히|느리게|빠르게|빨리)\s*(해|해\s*줘|해줘|말해)?\s*[.!?]?$)")
_RECS = re.compile(r"녹화\S*\s*(폴더|파일)?\S*\s*(용량|크기|얼마나|정리|옮겨|치워|백업)")
_MEMO = re.compile(r"(메모\s*\d+\s*번\s*(을|를)?\s*(좀\s*)?(지워|삭제|빼|없애)|(?<=[가-힣])(다|라)고\s*메모\s*$|메모\s*도\s*(보여|목록|뭐\s*있)|메모에\s*(좀\s*)?(적어|써|남겨|추가|넣어)|메모\s*(좀\s*)?(해|남겨|적어|추가|보여|찾아|목록|뭐)|메모\s*[:：]|메모에서|\d+\s*번\s*메모|메모\s*(를|을)?\s*(다|전부|모두)?\s*(지워|삭제|빼|없애))")
_PREP = re.compile(r"방송\s*(준비|점검|체크|시작\s*전\s*확인)")
_PLUGIN = re.compile(r"플러그인\S*\s*(\S+\s*)?(빌드|컴파일|올려|배포|적용|넣어|설치)")
_SCREEN_TR = re.compile(r"화면\S*\s*(에\s*)?(있는\s*)?(글자|글|텍스트|영어|일본어|중국어|말)?\S*\s*(번역|해석)")
_WINPATH = re.compile(r"([A-Za-z]:\\[^\s\"'“”]+|(?<!\S)/(?:[^\s\"'“”/]+/)+[^\s\"'“”/]+)")   # 윈도우 경로 (시험용 / 경로도)
_QUOTED_PATH = re.compile(r"[\"'“”‘’]((?:[A-Za-z]:\\|/)[^\"'“”‘’]+)[\"'“”‘’]")
_FILE_PATH = re.compile(r"((?:[A-Za-z]:\\|(?<!\S)/)[^\"'“”\n]*?\.[A-Za-z0-9]{2,5})(?=\s|$|[,.](?:\s|$))")
_DIR_PATH = re.compile(r"((?:[A-Za-z]:\\|(?<!\S)/)[^\"'“”\n]*?)\s*(?=(?:으로|로|에서|을|를|의)?\s+(?:플러그인|백업|폴더|30일|\d+\s*일|지난|녹화|프로젝트|압축|zip|큰|같은|중복|용량)(?![\\/])|\s*$)")


_PATH_START = re.compile(r"(?:[A-Za-z]:\\|(?<!\S)/(?=\S))")
_TAIL = re.compile(r"(에서|으로|로|을|를|의|에|은|는|이|가)$")


def _longest_existing(rest: str, file: bool) -> str | None:
    import os

    words = rest.split(" ")
    best = None
    for i in range(1, min(len(words), 12) + 1):
        c = " ".join(words[:i]).rstrip(".,")
        for cand in (c, _TAIL.sub("", c)):
            try:
                if cand and (os.path.isfile(cand) if file else os.path.exists(cand)):
                    best = cand
            except (OSError, ValueError):
                pass
    return best


SNIPPET_DIR = None   # 앱이 켜질 때 데이터 폴더를 걸어 둠 (말 이해는 이름이 있는 상용구만 받음)


def _snippet_exists(name: str) -> bool:
    if SNIPPET_DIR is None:
        return False
    try:
        from jarvis.mind.snippets import find

        return find(SNIPPET_DIR, name) is not None
    except Exception:
        return False


class _M:
    def __init__(self, s: str) -> None:
        self.s = s

    def group(self, i: int = 0) -> str:
        return self.s


def find_path(t: str, file: bool = False):
    """띄어쓰기가 들어간 경로도 ('D:\\내 사진\\방송 화면.png'): 따옴표 안 > 확장자까지(파일) > 명령 말 앞까지(폴더)."""
    m = _QUOTED_PATH.search(t)
    if m:
        return _M(m.group(1).strip())
    st = _PATH_START.search(t)
    if st:   # 실제로 있는 경로 중 가장 긴 것 ('D:\\녹화 폴더' 처럼 말과 겹치는 이름도)
        best = _longest_existing(t[st.start():], file)
        if best:
            return _M(best)
    m = (_FILE_PATH if file else _DIR_PATH).search(t)
    if m and m.group(1).strip():
        return _M(m.group(1).strip().rstrip(".,"))
    m = _WINPATH.search(t)
    return _M(m.group(1).rstrip(".,")) if m else None
_ORGANIZE = re.compile(r"(다운로드|내려받은|받은\s*파일)\S*\s*(폴더\S*)?\s*(정리|치워|분류)|정리\s*되돌려|정리한\s*거\s*되돌")
_EVENING = re.compile(r"(하루\s*(정리|마무리|요약|결산)|오늘\s*하루\s*어땠)")
_FOCUS = re.compile(r"(뽀모도로|집중\s*(모드|시간|타이머|시작|그만|끝|몇|남)|\d+\s*분\s*(동안\s*)?집중|^\s*집중\s*\d+\s*분\s*(만\s*)?(할게|하자|시작\S*|해\s*줘|해줘|맞춰\S*)?\s*$)")
_SREPORT = re.compile(r"(방송\s*(요약|정리|보고|결산|리포트|통계)|(오늘\s*)?방송\s*(어땠|몇\s*시간|몇\s*분|얼마나)|방송\s*(을|은)?\s*(몇\s*시간|몇\s*분|얼마나\s*오래)\s*(했|켰)|방송\s*(켠\s*지|시작한\s*지)\s*(얼마|몇)|방송\s*(시간|한\s*지)\s*(이|은)?\s*(얼마|몇)|방송\s*몇\s*(시간|분)\s*째)")
_MC = re.compile(r"((마크|마인크래프트)\s*서버|rcon)", re.I)
_GAME = re.compile(r"(게임\s*모드|이건\s*게임|이거\s*게임|게임\s*(중|하는\s*중)\s*(아니|이야|이에요))")
_OVERLAY = re.compile(r"(구석\s*(자비스\s*)?표시|화면\s*위\s*(자비스\s*)?표시|자비스\s*표시|오버레이)")
_HL = re.compile(r"(세로\s*클립|쇼츠\s*(만들|잘라|뽑)|숏츠\s*(만들|잘라|뽑)|하이라이트|명장면|여기\s*(클립|표시|체크)|클립\s*(따|표시|남겨)|^\s*클립\s*(하나\s*)?(좀\s*)?(만들어|따|떠|남겨)|^(방금|지금|이거|이\s*장면)\s*(거|것|장면)?\s*(클립|표시)\s*(해\s*줘|해줘|해|좀)?\s*$)")
_YT = re.compile(r"(유튜브|유튭|youtube)\s*(라이브|채팅|챗|방송)|슈퍼\s*챗|슈챗", re.I)
_DISCORD = re.compile(r"(디스코드|디코)")
_SNAP = re.compile(r"(화면|스크린\s*샷|스샷|캡처|캡쳐)\s*(을|를)?\s*(저장|찍어|남겨|기록|캡처|캡쳐)|"
                   r"(저장한|찍은|남긴|캡처한|캡쳐한)\s*(화면|스크린\s*샷|스샷|캡처|캡쳐)|(\d+)\s*번\s*(화면|스샷|캡처)")
_TIMER = re.compile(r"(타이머|알람|깨워|모닝콜|남은\s*시간|스톱\s*워치|초시계)")
_DUR = re.compile(r"(\d+)\s*(시간|분|초)")

PLACE_STOP = {"오늘", "내일", "모레", "지금", "이번", "주말", "날씨", "어때", "알려", "좀", "자비스", "현재", "밖", "우리", "동네",
              "주간", "일주일", "최저", "최고", "낮", "아침", "체감", "출근길", "퇴근길", "등굣길", "하굣길", "출근", "퇴근", "시간", "점심"}   # '주간 날씨', '내일 최저 기온' (전에는 '주간'·'최저'를 지역으로 봤음)


def weather_args(t: str) -> dict:
    day = 2 if "모레" in t else (1 if re.search(r"(내일|낼)", t) else 0)
    extra = {}
    if re.search(r"(이번\s*)?주말", t) and not re.search(r"(다음\s*주|담주)", t):   # '주말에 비 와?': 토·일 (오늘이 일요일이면 오늘만)
        from datetime import datetime as _dt

        wd = _dt.now().weekday()
        sat = (5 - wd) % 7
        extra = {"days": [0] if wd == 6 else [sat, sat + 1]}
        day = extra["days"][0]
    elif re.search(r"(이번\s*주|일주일|7일|한\s*주|주간)\s*(날씨|동안|비|예보)", t):
        extra = {"days": list(range(7))}
    elif re.search(r"(다음\s*주|담주)\s*(날씨|비|예보|에\s*비)", t):   # 예보는 오늘부터 7일까지라 다음 주는 그 안의 날만
        from datetime import datetime as _dt

        mon = 7 - _dt.now().weekday()
        extra = {"days": list(range(mon, 7)) or [6], "partial": True}
        day = extra["days"][0]
    elif re.search(r"(다음\s*주|담주)\s*[월화수목금토일]요일", t):   # '다음 주 토요일 날씨' (전에는 오늘 날씨)
        from datetime import datetime as _dt

        day = 7 - _dt.now().weekday() + "월화수목금토일".index(re.search(r"([월화수목금토일])요일", t).group(1))
    elif re.search(r"[월화수목금토일]요일", t) and not re.search(r"(다음\s*주|담주|지난|저번)", t):   # '토요일 일요일 날씨': 그 요일 (오늘부터 7일 안)
        from datetime import datetime as _dt

        wd = _dt.now().weekday()
        idx = ["월화수목금토일".index(c) for c in re.findall(r"([월화수목금토일])요일", t)]
        ds = [(idx[0] - wd) % 7]
        for a_, b_ in zip(idx, idx[1:]):   # '토요일 일요일': 말한 순서대로 이어지는 날 (일요일에 말하면 이번 토요일과 그다음 일요일)
            ds.append(ds[-1] + ((b_ - a_) % 7 or 7))
        ins = [d for d in ds if d <= 6]
        extra = ({"days": ins, "partial": True} if len(ins) < len(ds) else {"days": ds}) if len(ds) > 1 else {}
        day = ds[0]
    place = ""
    m0 = re.match(r"^\s*([가-힣]{2,10}?)(?:\s*(?:시|구|군))?(?:에는|에|엔|은|는)?\s+(?:(?:이번\s*|다음\s*주\s*)?(?:[월화수목금토일]요일|주말|오늘|내일|낼|모레)|(?:비|눈|우산|미세\s*먼지|황사)(?:\s|$))", t)
    if m0 and m0.group(1) not in PLACE_STOP and not re.fullmatch(r"(이번|다음|담주|오늘|내일|낼|모레|지금|[월화수목금토일]요일|주말|평일|혹시|오후|오전|아침|저녁|밤|낮|새벽|밖|바깥|요즘|요새|이따|이따가|나중|우리\s*동네|동네|여기|거기)(에|에는|엔|은|는)?", m0.group(1)):
        return {"place": m0.group(1), "day": day, **extra}   # '부산 토요일 날씨' (전에는 지역을 놓쳤음)
    m = re.search(r"([가-힣]{2,10}?)(?:\s*(?:시|구|군))?\s*(?:의\s*)?(?:오늘|내일|모레|지금)?\s*(?:(?:최저|최고|체감)\s*)?(?:날씨|기온)", t)
    if m and m.group(1) not in PLACE_STOP and not re.fullmatch(r"[월화수목금토일]요일|주말|평일|주중|이번\s*주|다음\s*주", m.group(1)):
        place = m.group(1)
    else:
        m = re.search(r"([가-힣]{2,10}?)(?:\s*(?:시|구|군))?\s*(?:에|은|는)\s*(?:오늘|내일|모레|지금)?\s*(?:비|눈|날씨|기온)", t) \
            or re.search(r"(?:오늘|내일|낼|모레|지금)\s+([가-힣]{2,10}?)(?:\s*(?:시|구|군))?\s*(?:에|에는|은|는)?\s*(?:비|눈|미세\s*먼지|기온)", t)
        if m and m.group(1) not in PLACE_STOP and not re.fullmatch(r"[월화수목금토일]요일|주말|평일|주중", m.group(1)):
            place = m.group(1)   # '내일 서울 비 와?' (전에는 지역을 못 봤음)
    if re.fullmatch(r"(오늘|내일|낼|모레|지금|혹시|오후|오전|아침|저녁|밤|낮|새벽|밖|바깥|요즘|요새|이따|이따가|나중|동네|여기|거기)(에|에는|엔|은|는)?", place):
        place = ""   # '오후에 비 와?', '밖에 비 와?', '낼에 비 와?': 때나 곳을 가리키는 말이지 지역 이름이 아님
    return {"place": place, "day": day, **extra}


def system_args(t: str) -> dict | None:
    """PC 상태 보기와 간단한 조작 (소리, 음악, 화면 잠금, 프로그램 닫기, 컴퓨터 끄기 예약, 인터넷 상태)."""
    bare = t.strip().rstrip(".!? ")
    m = re.fullmatch(r"(화면\s*)?밝기\s*(를|을)?\s*(최대|최대로|최고로|끝까지|제일\s*밝게|최소|최소로|제일\s*어둡게)\s*(로|으로)?\s*(해\s*줘|해줘|해|맞춰\S*|올려\S*|내려\S*)?", bare)
    if m:   # '밝기 최대로' 100, '밝기 최소로' 10 (0이면 화면이 안 보일 수 있어서). 전에는 못 알아들었음
        return {"op": "brightness", "value": 100 if re.search(r"(최대|최고|끝까지|밝게)", m.group(3)) else 10}
    m = re.fullmatch(r"(화면\s*)?밝기\s*(를|을)?\s*(좀\s*)?(조금|살짝|약간|많이|확)\s*(더\s*)?(올려|높여|밝게|내려|낮춰|줄여|어둡게)\s*(해\s*줘|해줘|줘)?", bare)
    if m:   # '밝기 조금 올려' 10, '밝기 많이 내려' 40
        n = 10 if m.group(4) in ("조금", "살짝", "약간") else 40
        return {"op": "brightness", "step": n if re.search(r"(올려|높여|밝게)", m.group(6)) else -n}
    m = re.fullmatch(r"밝기\s*(좀\s*)?((\d{1,3})\s*(%|퍼센트|프로)?\s*(으로|로)?|올려|높여|밝게|내려|낮춰|줄여|어둡게)\s*(해\s*줘|해줘|줘|맞춰\S*)?", bare)
    if m:   # '밝기 올려', '밝기 50으로': 불 이름이 없으면 화면 밝기
        if m.group(3):
            return {"op": "brightness", "value": max(0, min(100, int(m.group(3))))}
        return {"op": "brightness", "step": 20 if re.search(r"(올려|높여|밝게)", m.group(2)) else -20}
    if re.fullmatch(r"(재부팅|리부팅|재시작|다시\s*시작)\s*(해\s*줘|해줘|해|좀\s*해\s*줘)?", bare):
        return {"op": "restart", "minutes": 1}
    if re.fullmatch(r"(화면\s*)?(잠금|잠가|잠궈|잠가\s*줘|잠궈\s*줘|잠금\s*해\s*줘|잠금해\s*줘)|잠금\s*화면\s*(으로|로)?\s*(해|해\s*줘|해줘|띄워|띄워\s*줘|켜|켜\s*줘|바꿔\s*줘|만들어\s*줘)?", bare):
        return {"op": "lock"}
    if re.fullmatch(r"(절전|절전\s*모드|슬립|슬립\s*모드|잠자기|잠자기\s*모드)\s*(로|으로)?\s*(해|해\s*줘|해줘|들어가|들어가\s*줘|전환해\s*줘)?", bare):
        return {"op": "sleep"}
    m = re.fullmatch(r"(소리|볼륨|음량)\s*(\d{1,3})\s*(%|퍼센트|프로)?", bare)
    if m and int(m.group(2)) <= 100:
        return {"op": "volume_set", "value": int(m.group(2))}
    if re.fullmatch(r"(다크|라이트|어두운|밝은)\s*모드\s*(로|으로)?\s*(해\s*줘|해줘|해|바꿔\S*|켜\S*)?", bare):
        return {"op": "settings_page", "page": "colors", "said": "다크 모드" if re.search(r"(다크|어두운)", bare) else "라이트 모드"}
    if re.search(r"(화면|모니터|디스플레이)\s*(의)?\s*(밝기|좀\s*(밝게|어둡게)|더\s*(밝게|어둡게)|밝게|어둡게)", t):
        ms = re.search(r"(\d{1,3})\s*(%|퍼센트|프로)?\s*(만큼|정도)?\s*(더\s*)?(올려|높여|키워|내려|낮춰|줄여)", t)
        if ms:   # '화면 밝기 10 올려줘': 10만큼 (전에는 20씩)
            return {"op": "brightness", "step": int(ms.group(1)) if ms.group(5) in ("올려", "높여", "키워") else -int(ms.group(1))}
        m = re.search(r"(\d{1,3})\s*(%|퍼센트|프로)", t) or re.search(r"(\d{1,3})\s*(으로|로)(?![가-힣])", t) \
            or re.search(r"밝기\s*(\d{1,3})\s*(에\s*맞춰\S*|해\s*줘|해줘)?\s*$", t.strip().rstrip(".!? "))   # '화면 밝기 50' (전에는 화면 읽기로 갔음)
        if m:
            return {"op": "brightness", "value": max(0, min(100, int(m.group(1))))}
        if re.search(r"(올려|높여|키워|밝게|더\s*밝)", t):
            return {"op": "brightness", "step": 20}
        if re.search(r"(내려|낮춰|줄여|어둡게)", t):
            return {"op": "brightness", "step": -20}
        if re.search(r"(몇|얼마|어때|알려)", t):
            return {"op": "brightness"}
    if re.search(r"(컴퓨터|컴|pc|PC|피씨)\s*((을|를)\s*)?((?:\d+\s*시간\s*(?:\d+\s*분\s*)?|\d+\s*분\s*)(뒤에|후에|있다가|뒤|후|지나면|지나서)\s*"
                 r"|(?:오늘\s*|내일\s*|모레\s*)?(?:오전|오후|밤|저녁|새벽|아침|낮|점심)?\s*\d{1,2}\s*시(?:\s*반|\s*\d{1,2}\s*분)?\s*에\s*)?(끄기|종료|꺼|끄자|재시작|다시\s*시작|리부팅|재부팅)", t):
        if re.search(r"(취소|그만|안\s*꺼|하지\s*마)", t):
            return {"op": "shutdown_cancel"}
        if re.search(r"예약", t) and not _DELAY.search(t) and not re.search(r"\d\s*시", t):   # '컴퓨터 끄기 예약': 언제인지 물음 (1분 뒤로 하지 않음)
            return {"op": "notyet", "say": "언제 끌지 '30분 뒤에 컴퓨터 꺼줘'나 '밤 11시에 컴퓨터 꺼줘'처럼 말씀해 주세요. 지금 끄지는 않았어요."}
        m = _DELAY.search(t)
        mins = delay_minutes(m) if m else 1   # '1시간 30분 뒤에 컴퓨터 꺼줘' 는 90분 (전에는 30분)
        if not m:
            at = at_time(t) if re.search(r"\d\s*시", t) else None
            if at and at[0] > 0:
                import math, time as _time
                mins = max(1, math.ceil((at[0] - _time.time()) / 60))   # '밤 11시에 컴퓨터 꺼줘': 전에는 1분 뒤로 예약하려 했음
                if mins > 24 * 60:
                    return {"op": "notyet", "say": "컴퓨터 끄기는 24시간 안쪽으로만 예약해요."}
            elif at is not None or re.search(r"(자정|정오|내일|모레|이따|나중|시에)", t):
                return {"op": "notyet", "say": "언제 끌지 '30분 뒤에 컴퓨터 꺼줘'나 '밤 11시에 컴퓨터 꺼줘'처럼 말씀해 주세요. 지금 끄지는 않았어요."}
        return {"op": "restart" if re.search(r"(재시작|다시\s*시작|리부팅|재부팅)", t) else "shutdown", "minutes": mins}
    if re.search(r"(램|메모리|cpu|씨피유|그래픽\s*메모리)\S*\s*(을|를)?\s*(제일|가장)?\s*많이\s*(먹|쓰|잡아|차지)", t, re.I) or \
            re.search(r"(뭐|무슨\s*프로그램|어떤\s*프로그램)\S*\s*(때문에\s*)?(컴퓨터|컴|pc|피씨)?\S*\s*(느려|느리|버벅|무거|렉)", t, re.I) and not re.search(r"(인터넷|와이파이|wifi|네트워크|핑)", t, re.I):
        return {"op": "top", "by": "cpu" if re.search(r"(cpu|씨피유)", t, re.I) else "ram" if re.search(r"(램|메모리)", t) else "both"}
    m = re.search(r"(소리|볼륨|음량)\s*(을|를)?\s*(\d{1,3})\s*(%|퍼센트|프로)?\s*(으로|로|에)\s*(맞춰|해|바꿔|놔|설정)?\S*\s*$", t)
    if m and int(m.group(3)) <= 100:
        return {"op": "volume_set", "value": int(m.group(3))}
    if re.fullmatch(r"(소리|볼륨|음량)\s*(다시\s*)?(켜|살려|풀어)\S*|음소거\s*(풀어|꺼|해제)\S*", t.strip()):
        return {"op": "unmute"}
    if re.search(r"(cpu|씨피유)\s*(의\s*)?온도", t, re.I):   # 그래픽카드 온도는 상태 보기(nvidia-smi)에서
        return {"op": "cpu_temp"}
    m = re.match(r"^(.{1,12}?)\s*(이|가|은|는)?\s*(메모리|램|cpu|씨피유)\s*(를|을)?\s*(얼마나|몇|얼마)\s*(써|먹어|잡아|차지)", t, re.I)
    if m and not re.search(r"(컴퓨터|컴|pc|피씨|전체|지금)", m.group(1), re.I):   # '크롬이 메모리 얼마나 써'
        return {"op": "proc_mem", "name": m.group(1).strip()}
    if re.search(r"(제일|가장)\s*(무거운|많이\s*먹는|느린)\s*(프로그램|앱)", t):
        return {"op": "top", "by": "both"}
    if re.search(r"(컴퓨터|pc|피시|노트북|크롬|게임|창|화면)?\S*\s*(왜\s*)?(이렇게\s*|너무\s*|좀\s*)?(느려|느리|버벅|렉\s*(걸려|걸리|이|심해)|랙\s*(걸려|걸리)|무거워|버벅거려)", t, re.I) \
            and not re.search(r"(인터넷|와이파이|wifi|핑|네트워크|다운로드|업로드|메일|말|목소리|대답|자비스|너)", t, re.I):
        return {"op": "top", "by": "both"}   # '컴퓨터 느려', '크롬 왜 이렇게 무거워': 많이 쓰는 프로그램을 보여 줌 (보기만, 전에는 그냥 대화)
    if re.fullmatch(r"(지금\s*)?(핑|ping)\s*(이|은)?\s*(몇|얼마|어때|확인\S*|높아|낮아|괜찮아)\S*\s*\??", t.strip(), re.I):
        return {"op": "net"}   # '핑 몇이야': 인터넷 연결 확인
    mdf = re.search(r"([A-Za-z])\s*(드라이브|드)\s*(가|이)?\s*(꽉|가득|다)\s*(찼|차\s*있|찬)", t)
    if mdf:   # 'c드라이브 꽉 찼어?' (전에는 대화로 갔음)
        return {"op": "disk", "drive": mdf.group(1).upper()}
    if re.search(r"(윈도우|windows)\s*(업데이트|update)", t, re.I) and not re.search(r"(끄|꺼|막아|중지|하지\s*마|미뤄)", t):
        return {"op": "settings_page", "page": "windowsupdate", "said": "Windows 업데이트"}   # ms-settings:windowsupdate 화면만 엶 (설치는 직접)
    mp = re.search(r"((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}|\d{1,3}(?:\.\d{1,3}){3})\s*(에|으로|로|까지)?\s*(핑|ping|연결\s*(돼|되|잘\s*돼|되나|되니)|접속\s*(돼|되)|살아\s*있|응답)", t, re.I) \
        or re.search(r"(핑|ping)\s*(을|좀)?\s*(쳐|해|보내)\S*\s*((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}|\d{1,3}(?:\.\d{1,3}){3})", t, re.I)
    if mp and not re.search(r"(메일|@|http)", t):   # 'google.com 핑', '8.8.8.8 연결 돼?'
        h = mp.group(1) if re.match(r"[A-Za-z0-9]", mp.group(1) or "") else mp.group(4)
        return {"op": "ping", "host": h}
    if re.fullmatch(r"([A-Za-z]\s*드라이브|디스크|하드|저장\s*공간|용량)\s*(좀\s*)?(정리|청소|비우기|비워)\S*", t.strip().rstrip(".! ")):
        return {"op": "settings_page", "page": "storagesense", "said": "저장소(저장 공간 정리)"}   # 'C드라이브 정리해': 정리 화면만 엶, 자비스는 아무것도 지우지 않음 (전에는 상태만 봤음)
    md_ = re.fullmatch(r"([A-Za-z])\s*(드라이브|드)\s*(에|의)?\s*(남은\s*)?(공간|용량)?\s*(이|가|은|는)?\s*(얼마나?\s*)?(남았어|남았나|어때|확인\S*|몇\S*|알려\s*줘|알려줘|보여\s*줘|보여줘)?\s*\??", t.strip(), re.I)
    if md_ and (md_.group(5) or md_.group(8)):   # 'D드라이브 남은 용량', 'C드라이브 얼마나 남았어' (전에는 대화로 가거나 타이머 남은 시간을 찾았음)
        return {"op": "disk", "drive": md_.group(1).upper()}
    if re.fullmatch(r"(디스크|저장\s*공간|하드|용량|c\s*드라이브|ssd|hdd)\s*(남은\s*)?(공간|용량)?\s*(이|가|은|는)?\s*(얼마나?\s*)?(남았어|어때|확인|몇|알려\s*줘|보여\s*줘)?\S*\s*\??", t.strip(), re.I) \
            or re.fullmatch(r"(디스크|저장\s*공간|하드|c\s*드라이브|ssd|hdd)\s*(남은\s*)?(공간|용량)\s*(좀\s*)?(알려\s*줘|보여\s*줘|확인해\s*줘)?\s*\??", t.strip(), re.I):
        return {"op": "status"}
    if re.search(r"(인터넷|와이파이|wifi|네트워크)\s*속도", t, re.I):
        return {"op": "net"}
    if re.search(r"(아이피|ip)\s*(주소)?\s*(뭐|알려|몇|확인)", t, re.I):
        return {"op": "ip"}
    if re.search(r"(컴퓨터|컴|pc|피씨)\s*(켜진\s*지|켠\s*지)\s*(얼마|몇)|(마지막으로\s*)?(재부팅|다시\s*시작|껐다\s*켠)\S*\s*(게|거|건|것)?\s*(언제|몇)", t, re.I):
        return {"op": "uptime"}
    if re.search(r"(화면|모니터)\s*(해상도|크기)|모니터\s*(몇\s*개|개수)", t):
        return {"op": "display"}
    if re.search(r"(와이파이|wifi)\s*(이름|ssid)", t, re.I):
        return {"op": "wifi_name"}
    if re.search(r"배터리\s*(얼마|몇|남았|상태|어때|잔량|충전)|^(노트북|컴퓨터|컴|pc|PC|피씨)?\s*(은|는|이|가)?\s*충전\s*(중|되고|하고)\s*(있|이|야|이야|이니|돼|되)", t) and not re.search(r"(배터리\s*절약|절전)", t):
        return {"op": "battery"}
    if re.fullmatch(r"(소리\s*)?(음소거|뮤트)\s*(해\s*줘|해줘|해|좀)?\s*[.!]?", t.strip()):
        return {"op": "mute"}
    if re.search(r"(절전|슬립)\s*(모드)?\s*(로|으로)?\s*(좀\s*)?(해\s*줘|해$|해\s*봐|들어가\s*줘|바꿔|전환해|시켜|하자|켜\s*줘)|^(컴퓨터|컴|pc|PC|피씨)\s*(절전|재워)", t) and not re.search(r"(취소|하지\s*마)", t):
        return {"op": "sleep"}
    if re.search(r"(모니터|화면)\s*(만\s*)?(좀\s*)?(꺼|끄|off)", t, re.I) and not re.search(r"(녹화|잠금|잠가|표시|번역)", t):
        return {"op": "monitor_off"}
    if re.fullmatch(r"\s*(인터넷|와이파이|wifi|네트워크)\s*(이|가)?\s*(왜\s*)?(이렇게|너무|좀|자꾸|계속)?\s*(느려|느린\s*거\s*같아|느린\s*듯|끊겨|끊기네|끊김|안\s*돼|안\s*되네|안\s*돼요|렉\s*걸려|랙\s*걸려)\S*\s*[?？]?\s*", t, re.I):
        return {"op": "net"}   # '인터넷 왜 이렇게 느려': 연결·핑만 봄 (전에는 대화)
    if re.search(r"(인터넷|와이파이|wifi|네트워크|핑|랙\s*걸|렉\s*걸)\S*\s*(괜찮|상태|느려|느린|끊|어때|확인|재|좋|연결\s*(돼|되|됐|안|이\s*돼|잘))", t, re.I) \
            or re.fullmatch(r"\s*(인터넷|와이파이|wifi|네트워크)\s*(이|가)?\s*(돼|되니|되나|돼요|잘\s*돼|연결\s*확인|연결)\s*\??\s*|\s*핑\s*(테스트|재\s*줘|확인)\s*", t, re.I):   # '인터넷 돼?', '핑 테스트' (전에는 대화)
        return {"op": "net"}
    if re.search(r"(컴퓨터|컴|pc|피씨|내\s*pc|노트북)?\s*(사양|스펙|성능\s*정보)\s*(이|가|을|를|좀)?\s*(알려|보여|뭐|어때|확인|어떻게)", t, re.I):
        return {"op": "specs"}
    if _SYS_STATUS.search(t):
        return {"op": "status"}
    if re.fullmatch(r"\s*(지금\s*)?(화면\s*|모니터\s*)?밝기\s*(는|은|가|이)?\s*(지금\s*)?(몇\S*|얼마\S*|어느\s*정도\S*|어때\S*|알려\S*)?\s*", t.strip().rstrip("?？ ")):
        return {"op": "brightness"}   # '밝기 몇이야', '지금 밝기': 보기만 (전에는 대화)
    if re.fullmatch(r"(지금\s*)?(볼륨|소리|음량)\s*(은|이|가)?\s*(지금\s*)?(몇|몇\s*이야|몇이야|몇\s*퍼\S*|얼마\S*|어느\s*정도\S*|크기\s*\S*)?|(지금\s*)?(소리|볼륨|스피커)\s*(이|가)?\s*(꺼져|음소거\s*돼|음소거\s*되어|음소거된\s*거|안\s*나와)\s*(있어|있나|있니|있어요|있는\s*거야)?\s*\S*|음소거\s*(중|상태)\S*", t.strip().rstrip("?？ ")) \
            and (re.search(r"[?？]|몇|얼마|어느|있어|있나|있니|상태|중|거야|크기|안\s*나와", t) or re.fullmatch(r"\s*지금\s*(볼륨|소리|음량)\s*", t)):
        return {"op": "volume_get"}   # '볼륨 몇이야', '소리 꺼져 있어?' (전에는 대화거나 음소거를 했음)
    if _VOL.search(t):
        m = re.search(r"(\d{1,3})\s*(%|퍼센트|프로|칸)?", t)
        n = int(m.group(1)) if m else (5 if re.search(r"(조금|살짝|약간|쪼금|아주\s*조금)", t) else 20 if re.search(r"(많이|확|팍|훨씬|크게\s*확)", t) else 10)   # '볼륨 조금 올려' 5, '많이 줄여' 20 (전에는 모두 10)
        if re.search(r"(꺼|끄|음소거|뮤트|조용)", t):
            return {"op": "mute"}
        if re.search(r"(키워|올려|크게|높여)", t):
            return {"op": "volume_up", "amount": n}
        if re.search(r"(줄여|내려|작게|낮춰)", t):
            return {"op": "volume_down", "amount": n}
    m = re.fullmatch(r"(노래|음악)\s*(좀\s*)?(꺼|꺼줘|멈춰|멈춰줘|정지|그만)\S*", t.strip().rstrip(".! "))
    if m:   # '노래 꺼'·'정지'·'그만'은 정지 키 (재생/멈춤 키는 멈춰 있으면 오히려 틀어서), '멈춰'는 원래대로 재생/멈춤
        return {"op": "media_play_pause" if m.group(3).startswith("멈춰") else "media_stop"}
    m = re.fullmatch(r"(소리|볼륨)\s*(가|이)?\s*(너무\s*)?(커|크다|시끄러워|작아|작다|안\s*들려)", t.strip().rstrip(".! "))
    if m:
        return {"op": "volume_down" if re.search(r"(커|크다|시끄러워)", m.group(4)) else "volume_up", "amount": 10}
    if re.fullmatch(r"(일시\s*정지|재생|멈춤|다시\s*재생)\s*(해\s*줘|좀)?", t.strip().rstrip(".! ")):
        return {"op": "media_play_pause"}   # '일시정지': 음악·영상 재생/멈춤 키
    if re.fullmatch(r"(볼륨|소리)\s*(을|를)?\s*(반|절반|반으로|절반으로|최대|최대로|최고로|끝까지|최소|최소로|제일\s*작게)\s*(로|으로)?\s*(해|해줘|맞춰|맞춰줘|올려|올려줘|줄여|줄여줘|키워|키워줘)?", t.strip().rstrip(".! ")):
        v = 50 if "반" in t else (0 if re.search(r"(최소|제일\s*작게)", t) else 100)
        return {"op": "volume_set", "value": v}   # '볼륨 반으로' 50, '볼륨 최대로' 100
    if re.fullmatch(r"\s*(눈\s*보호|시력\s*보호|블루\s*라이트\s*차단)\s*(모드)?\s*(좀\s*)?(켜|꺼|해|설정)?\S*\s*", t):
        return {"op": "settings_page", "page": "nightlight", "said": "야간 모드"}   # '눈 보호 모드' (전에는 대화)
    if re.fullmatch(r"\s*(화면\s*)?(해상도|화면\s*회전|회전|배율|화면\s*배율|디스플레이\s*설정|모니터\s*설정)\s*(을|를|좀)?\s*(바꿔|돌려|설정|맞춰|변경|열어)?\S*\s*", t) and not re.fullmatch(r"\s*회전\s*", t):
        return {"op": "settings_page", "page": "display", "said": "디스플레이"}   # '해상도 바꿔', '화면 회전': 디스플레이 설정 화면만 엶 (전에는 대화·화면 읽기)
    if re.fullmatch(r"\s*(바탕\s*화면|배경\s*화면)\s*(사진|그림|이미지)\s*(을|를|좀)?\s*(바꿔|변경|설정)\S*\s*", t):
        return {"op": "settings_page", "page": "personalization-background", "said": "배경 화면"}
    sp2 = re.search(r"(야간\s*(모드|조명|라이트)|블루\s*라이트|마이크\s*설정|카메라\s*설정|웹캠\s*설정|전원\s*설정|절전\s*설정|기본\s*앱|저장\s*공간\s*설정|마우스\s*설정|키보드\s*설정|작업\s*표시줄\s*(설정|숨겨|숨기기|자동\s*숨기기)|배경\s*화면\s*(설정|바꿔|바꾸)|바탕\s*화면\s*배경|날짜\s*(와|및)?\s*시간\s*설정|(?<![\d가-힣])시간\s*설정|언어\s*설정)", t)
    if sp2 and re.search(r"(켜|꺼|끄|바꿔|바꾸|열어|설정|들어가|보여|확인|숨겨|숨기기)", t):
        w = re.sub(r"\s+", "", sp2.group(1))
        page = ("nightlight" if re.search(r"(야간|블루라이트)", w) else "privacy-microphone" if "마이크" in w else
                "privacy-webcam" if re.search(r"(카메라|웹캠)", w) else "powersleep" if re.search(r"(전원|절전)", w) else
                "defaultapps" if "기본앱" in w else "storagesense" if "저장" in w else "mousetouchpad" if "마우스" in w else
                "keyboard" if "키보드" in w else "taskbar" if "작업표시줄" in w else "personalization-background" if "배경" in w else
                "dateandtime" if "시간" in w else "regionlanguage")
        said = {"privacy-microphone": "마이크(앱 권한)", "privacy-webcam": "카메라(앱 권한)", "personalization-background": "배경 화면", "taskbar": "작업 표시줄",
                "nightlight": "야간 모드"}.get(page, sp2.group(1))
        return {"op": "settings_page", "page": page, "said": said}   # Microsoft 'Launch Windows Settings' 문서의 ms-settings: 주소
    if re.fullmatch(r"다른\s*이름\s*(으로)?\s*저장\S*", t.strip()):
        return {"op": "notyet", "say": "'다른 이름으로 저장'은 프로그램마다 단축키가 달라서 아직 못 해요. 메뉴의 '파일 > 다른 이름으로 저장'을 눌러 주세요. 그냥 저장은 '저장해'라고 하시면 Ctrl+S 를 눌러요."}
    if re.fullmatch(r"\s*(노래|음악|곡|영상)?\s*(한\s*곡\s*)?(반복|무한\s*반복|셔플|랜덤|무작위)\s*(재생|으로|모드)?\s*(켜|해|틀어|돌려)?\s*(줘|줄래|주세요)?\s*", t) \
            or re.fullmatch(r"\s*(\d{1,3}\s*초|\d{1,2}\s*분)\s*(앞으로|뒤로|넘겨|건너뛰어|되감아)\s*(가|가줘|줘|넘겨줘|감아줘)?\s*", t):
        return {"op": "notyet", "say": "반복·셔플과 몇 초 넘기기는 재생 앱마다 단축키가 달라서 아직 못 해요. 재생 중인 앱에서 눌러 주세요. 재생·멈춤·다음 곡·이전 곡은 할 수 있어요."}   # 전에는 '반복 재생'이 재생/멈춤을 눌렀음
    if re.search(r"(지금|방금)\s*(나오는|틀어진|재생\s*중인|흘러나오는)\s*(노래|음악|곡)|이\s*(노래|곡)\s*(제목|뭐야|누구)|^(노래|곡)\s*(제목|이름)\s*(이|은)?\s*(뭐|뭐야|뭐지|알려)", t):
        return {"op": "notyet", "say": "지금 나오는 노래 이름 알아보기는 아직 못 해요. 재생 중인 앱 화면에서 확인해 주세요."}
    if re.search(r"비행기\s*모드", t) and re.search(r"(켜|꺼|끄|바꿔|열어|설정|들어가|보여|확인|해\s*줘|모드\s*(로|으로)?\s*$)", t):
        return {"op": "settings_page", "page": "network-airplanemode", "said": "비행기 모드"}   # Microsoft 문서의 ms-settings:network-airplanemode (전에는 '비행기 모드' 프로그램을 열려 했음)
    hs = re.search(r"(모바일\s*)?(핫\s*스팟|핫스폿|테더링)|잠금\s*화면\s*(설정|배경|사진|바꿔|바꾸|꾸며)|배터리\s*(절약|세이버)", t)
    if hs and re.search(r"(켜|꺼|끄|바꿔|바꾸|열어|설정|들어가|보여|확인|해\s*줘|꾸며|$)", t) and not re.search(r"(비밀번호|암호)", t):
        page = ("lockscreen" if "잠금" in hs.group(0) else "batterysaver" if "배터리" in hs.group(0) else "network-mobilehotspot")
        said = {"lockscreen": "잠금 화면", "batterysaver": "배터리 절약", "network-mobilehotspot": "모바일 핫스팟"}[page]
        return {"op": "settings_page", "page": page, "said": said}   # Microsoft 'Launch the Windows Settings app' 문서의 ms-settings: 주소
    sp = re.search(r"(블루투스|와이파이|wi-?fi|와이\s*파이|다크\s*모드|라이트\s*모드|어두운\s*모드|밝은\s*모드|디스플레이\s*설정|소리\s*설정|알림\s*설정|윈도우\s*업데이트|업데이트\s*설정|앱\s*설정)", t, re.I)
    if sp and re.search(r"(켜|꺼|끄|바꿔|열어|설정|들어가|보여|확인|연결해|연결\s*좀|연결\s*해)", t) and not re.search(r"(이어폰|스피커|기기\s*연결|비밀번호)", t):
        w = sp.group(1).lower().replace(" ", "")
        page = ("bluetooth" if "블루투스" in w else "network-wifi" if re.search(r"(와이파이|wi-?fi)", w) else
                "colors" if "모드" in w else "display" if "디스플레이" in w else "sound" if "소리" in w else
                "notifications" if "알림" in w else "windowsupdate" if "업데이트" in w else "appsfeatures")
        return {"op": "settings_page", "page": page, "said": sp.group(1)}   # ms-settings: 화면만 열고 켜고 끄기는 직접
    if _MEDIA.search(t):
        m = re.search(r"^(.+?)\s*(?:의\s*)?(노래|음악|곡|플레이리스트|브금|bgm|영상|동영상|뮤비|뮤직\s*비디오)\s*(좀\s*)?(틀어|재생|들려|켜)", t, re.I) \
            or re.fullmatch(r"(조용한|신나는|잔잔한|공부할\s*때\s*듣는|잘\s*때\s*듣는|운동할\s*때\s*듣는|로파이)\s*(노래|음악|곡)()()", t.strip())
        if m and not re.search(r"^(다시|다음|이전|아무|그|이|저|방금|아까|녹화한|찍은|방금\s*녹화한|아까\s*녹화한)$", m.group(1).strip()) and not re.search(r"(멈춰|정지)", t):   # '마크 건축 영상 틀어줘'도 (전에는 재생/멈춤 키를 눌렀음)
            q = re.sub(r"^(유튜브|youtube|유튭)\s*(에서|에|으로|로)\s*", "", m.group(1).strip(), flags=re.I)
            return {"op": "play_search", "query": (q + " " + m.group(2)).strip()}
        if re.search(r"(다음\s*(곡|노래|거))", t):
            return {"op": "media_next"}
        if re.search(r"(이전\s*(곡|노래|거)|앞\s*(곡|노래))", t):
            return {"op": "media_prev"}
        if re.search(r"(멈춰|정지|일시\s*정지|틀어|재생|다시\s*틀|멈춤)", t):
            return {"op": "media_play_pause"}
    if re.search(r"(화면|컴퓨터|pc|PC)\s*(잠가|잠궈|잠금)", t):
        return {"op": "lock"}
    if re.fullmatch(r"(웹\s*)?(캠|카메라|웹캠|얼굴\s*캠)\s*(좀\s*)?(꺼|꺼\s*줘|꺼줘|켜|켜\s*줘|켜줘|가려|가려\s*줘|숨겨|숨겨\s*줘)\S*", t.strip().rstrip(".! ")):
        return {"op": "notyet", "say": "캠 화면 켜고 끄기는 아직 못 해요. OBS 에서 캠 소스의 눈 모양을 눌러 주세요 (장면을 바꾸려면 '대기 화면으로'처럼 말씀해 주세요). 아무것도 바꾸지 않았어요."}   # 전에는 '캠'이라는 프로그램을 닫으려 했음
    m = re.search(r"^(.+?)\s*(?:꺼|닫아|종료해|끝내)\s*(?:줘|주세요)?\s*$", t)
    if not m:   # '크롬 종료' (명사로 끝남, 전에는 대화): 아는 프로그램 이름일 때만 (닫기 전에 물음)
        from jarvis.parts.control import APP_ALIASES

        mz = re.fullmatch(r"\s*(.{1,15}?)\s*(프로그램|앱)?\s*종료\s*", t)
        if mz and (mz.group(1) in APP_ALIASES or mz.group(1).lower() in {k.lower() for k in APP_ALIASES}
                   or re.fullmatch(r"(롤|리그\s*오브\s*레전드|배그|배틀그라운드|발로란트|발로|오버워치|마크|마인크래프트|메이플|피파|로스트아크|로아)", mz.group(1))):
            return {"op": "close_app", "target": mz.group(1)}
    from jarvis.parts.home import KIND_WORDS as _KW

    if m and not re.search(r"(불|조명|전등|에어컨|tv|티비|보일러|히터|선풍기|플러그|난로)", t, re.I) and not any(w in t.replace(" ", "").lower() for ws in _KW.values() for w in ws if len(w) >= 2):
        target = re.sub(r"\s*(프로그램|창|앱)\s*(을|를)?$", "", m.group(1).strip(" 을를")).strip()
        target = re.sub(r"\s*(전부|다|모두)$", "", target).strip()   # '크롬 전부 닫아' -> 크롬
        if re.fullmatch(r"(전부|다|모두|모든|모든\s*(프로그램|창|앱)?|프로그램|창|앱|당장|지금|빨리|그냥|싹|싹\s*다|당장\s*다)?", target):
            return None   # '다 꺼줘', '모든 창 닫아': 무엇인지 모르는 말로 프로그램을 닫지 않음 (규칙에서 따로 답함)
        if re.fullmatch(r"(자비스|너|니|당신|야|어|아|음|저기요?|그\s*거|이\s*거|저\s*거|그\s*것|이\s*것|저\s*것)", target):   # '야 꺼', '그 거 꺼': 무엇인지 모름 (전에는 '야'라는 프로그램을 닫으려 했음)
            return None
        if re.fullmatch(r"(다시|도로|또|좀|그거|그것|이거|저거|그것도|그거도|그냥\s*다시|다시\s*좀|좀\s*다시|방금\s*거|아까\s*거|원래대로)", target):
            return None   # '다시 꺼줘': 앞 말에 이어서 (전에는 '다시'라는 프로그램을 닫으려 했음)
        if target:
            return {"op": "close_app", "target": target}
    return None


_EXT_WORDS = {
    "pdf": ["pdf"], "엑셀": ["xlsx", "xls", "csv"], "xlsx": ["xlsx"], "워드": ["docx", "doc"], "docx": ["docx"],
    "한글": ["hwp", "hwpx"], "hwp": ["hwp", "hwpx"], "ppt": ["pptx", "ppt"], "피피티": ["pptx", "ppt"],
    "사진": ["jpg", "jpeg", "png", "heic", "webp"], "그림": ["png", "jpg", "jpeg", "webp", "gif", "bmp"],
    "영상": ["mp4", "mkv", "mov", "avi", "webm"], "동영상": ["mp4", "mkv", "mov", "avi", "webm"],
    "음악": ["mp3", "wav", "flac", "m4a", "ogg"],
}


def find_file_args(t: str) -> dict:
    low = t.lower()
    exts: list[str] = []
    for w, es in _EXT_WORDS.items():
        if w in low:
            exts += [e for e in es if e not in exts]
    days = None
    if "오늘" in t:
        days = 1
    elif "어제" in t:
        days = 2
    elif re.search(r"(이번\s*주|최근|요즘)", t):
        days = 7
    elif re.search(r"(지난\s*주|저번\s*주)", t):
        days = 14   # 지난주 것까지 (파일 날짜로 고르지는 않고 2주 안)
    elif "이번 달" in t or "이번달" in t:
        days = 31
    folder = None
    mf = re.search(r"(바탕\s*화면|데스크톱|다운로드\s*폴더|다운로드에|다운로드에서|내\s*문서|문서\s*폴더|사진\s*폴더|음악\s*폴더|동영상\s*폴더)", t)
    q = re.sub(r"(이번\s*주|이번\s*달)", " ", t)
    if mf:   # '바탕화면에 있는 엑셀 파일': 그 폴더에서만 찾음 (전에는 '바탕화면'이란 이름을 찾았음)
        folder = re.sub(r"\s+", "", re.sub(r"(폴더|에서|에)$", "", mf.group(1).replace(" 폴더", "폴더")))
        folder = re.sub(r"폴더$", "", folder)
        q = q.replace(mf.group(1), " ")
    stop = {w.lower() for w in _EXT_WORDS} | {"파일", "문서", "파일들", "오늘", "어제", "이번주", "최근", "요즘", "이번달", "일주일", "받은", "만든", "저장한",
                                              "다운로드한", "다운받은", "다운", "내려받은", "내", "제", "컴퓨터", "pc", "중에", "찾아줘", "찾아", "찾아봐", "찾아줄래",
                                              "어디", "다", "전부", "모두", "싹", "보여줘", "보여", "목록", "지난주", "저번주", "지난", "저번", "주에", "이번주에", "있어", "있지", "있는", "있는지", "있니", "있나", "좀", "줘", "거", "것", "그", "에", "에서", "있던"}
    words = []
    for w in re.findall(r"[^\s.,?]+", q):   # 낱말 통째로만 뺌 (전에는 '회의록'의 '의'까지 빼서 '회 록'을 찾았음)
        w2 = re.sub(r"(에서|에|을|를|은|는|이|가|도)$", "", w) if len(w) > 2 and not w.lower().endswith(tuple(_EXT_WORDS)) else w
        if w.lower() in stop or w2.lower() in stop:
            continue
        words.append(w2 if w2 else w)
    out = {"op": "find", "query": " ".join(words).strip(), "exts": exts, "days": days}
    if folder:
        out["folder"] = folder
    return out


_ORD = {"첫": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10}


def ordinals(t: str) -> str:
    """'첫 번째 메일', '두번째 거' -> '1번 메일', '2번 거'."""
    return re.sub(r"(첫|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*(번째|번\s*째|째)", lambda m: f"{_ORD[m.group(1)]}번", t)


def _shop_args(t: str) -> dict | None:
    """'장보기 목록에 계란 추가', '장보기 목록': 장보기는 '장보기: 계란' 할 일로 둠 ('계란 샀어'로 끝냄)."""
    m = re.match(r"^(장보기|장\s*볼\s*거|살\s*거|쇼핑)\s*(목록|리스트)?\s*(에|에다|에다가)\s*(.+?)\s*(도\s*)?(추가|넣어|적어)\S*$", t.strip()) \
        or re.match(r"^()()()(.+?)\s*(도\s*)?(?:을|를)?\s*(?:장보기|장\s*볼\s*거|살\s*거)\s*(?:목록|리스트)?\s*(?:에|에다|에다가)\s*(추가|넣어|적어)\S*$", t.strip()) \
        or re.match(r"^(장보기|장\s*볼\s*거|살\s*거)\s*(목록|리스트)?\s*()(?:에\s*)?(?:추가|넣어|적어)\S*\s*[:：]?\s*(.+?)()()$", t.strip())
    if m:
        items = [p.strip() for p in re.split(r"\s*,\s*|(?<=\S)(?:이랑|랑|하고|와|과)\s+", m.group(4)) if p.strip()]
        return {"op": "add", "text": ", ".join("장보기: " + p for p in items)} if len(items) == 1 else {"op": "add", "text": ", ".join("장보기: " + p for p in items)}
    m = re.fullmatch(r"(장보기|장\s*볼\s*거|살\s*거)\s*(목록|리스트)?\s*(에서)\s*(.+?)\s*(은|는|을|를)?\s*(빼|지워|삭제해|없애)\S*", t.strip()) \
        or re.fullmatch(r"(.+?)\s*(은|는|을|를)?\s*(장보기|장\s*볼\s*거|살\s*거)\s*(목록|리스트)?\s*(에서)\s*(빼|지워|삭제해|없애)\S*", t.strip())
    if m:   # '장보기 목록에서 계란 빼' (전에는 못 알아들었음): 그 이름 하나면 '뺀 일'로 (지우지 않음)
        name = m.group(4) if m.group(1) in ("장보기",) or re.match(r"(장|살)", m.group(1)) else m.group(1)
        if not re.search(r"^(다|전부|모두|싹)$", name.strip()):
            return {"op": "drop_name", "name": name.strip(), "word": "장보기"}
    if re.fullmatch(r"(장보기|장\s*볼\s*거|살\s*거)\s*(목록|리스트)?\s*(뭐\s*있어|보여\s*줘|보여줘|알려\s*줘|뭐야)?\s*\??", t.strip()) \
            or re.fullmatch(r"쇼핑\s*(목록|리스트)\s*(좀\s*)?(뭐\s*있어|보여\s*줘|보여줘|보여|알려\s*줘|뭐야|읽어\s*줘)?\s*\??", t.strip()):   # '쇼핑 리스트 보여줘' (전에는 대화)
        return {"op": "list", "word": "장보기"}
    if re.fullmatch(r"(장보기|장\s*볼\s*거|살\s*거)\s*(목록|리스트)?\s*(은|는|을|를)?\s*(다|전부|모두|싹)?\s*(비워|지워|없애|빼|삭제해|초기화해?)\S*\s*", t.strip()):
        return {"op": "drop_all", "word": "장보기"}   # '장보기 목록 비워줘' (전에는 못 알아들었음): 묻고 장보기 것만 뺌
    if re.fullmatch(r"(장보기|장\s*볼\s*거)\s*(목록|리스트)?\s*(에서)?\s*(다|전부|모두)\s*(샀어|샀다|끝|완료)\S*\s*", t.strip()):
        return {"op": "done_all", "word": "장보기"}
    return None


def todo_args(t: str) -> dict:
    m = re.search(r"(\d+)\s*번", t)
    if m and re.search(r"(끝냈|끝났|했어|완료|다\s*했|체크|끝\s*$|끝$)", t):
        return {"op": "done", "number": int(m.group(1))}
    if m and re.search(r"(지워|빼|삭제|취소)", t):
        return {"op": "drop", "number": int(m.group(1))}
    if re.search(r"(다|전부|모두|싹)\s*(지워|빼|삭제|없애|비워)", t) or re.fullmatch(r"\s*할\s*일\s*(목록|리스트)?\s*(을|를|은|는)?\s*(비워|초기화해?)\S*\s*", t):
        return {"op": "drop_all"}   # '할 일 비워': 묻고 '뺀 일'로 (전에는 목록만 보여 줬음)
    cm = re.fullmatch(r"\s*할\s*일\s*[:：]\s*(.+?)\s*", t)
    if cm and not re.fullmatch(r"(뭐\s*있어|뭐야|목록|보여\s*줘)\S*", cm.group(1)):   # '할 일: 장보기' (전에는 목록만 보여 줬음)
        return {"op": "add", "text": cm.group(1).strip(" .,")}
    nm = re.fullmatch(r"할\s*일\s*(목록)?\s*에서\s*(.+?)\s*(을|를)?\s*(빼|지워|삭제해|없애)\S*|(.+?)\s*(을|를)?\s*할\s*일\s*(목록)?\s*에서\s*(빼|지워|삭제해|없애)\S*|(.+?)\s*할\s*일\s*(은|는|을|를)?\s*(빼|지워|삭제해|없애)\S*", t.strip())
    if nm:   # '우유 사기 할 일 지워': 그 이름 하나면 '뺀 일'로 (지우지 않음, 전에는 목록만 보여 줬음)
        return {"op": "drop_name", "name": (nm.group(2) or nm.group(5) or nm.group(9)).strip()}
    if re.search(r"(다|전부|모두)\s*(끝냈|끝났|했어|완료)", t):
        return {"op": "done_all"}
    if re.search(r"(기한\s*(지난|넘은|지나간)|밀린|늦은|못\s*한)", t):
        return {"op": "overdue"}
    if re.search(r"(급한|먼저\s*해야|기한\s*(가까운|빠른|임박))", t):
        return {"op": "urgent"}
    dm = re.search(r"((?:오늘|내일|모레|이번\s*주|다음\s*주)?\s*(?:[월화수목금토일]요일|오늘|내일|모레|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}\s*일))\s*까지\s*(로|으로)?\s*(바꿔|해|미뤄|옮겨|변경)?\S*\s*$", t)
    dl_ = re.match(r"^((?:이번\s*주\s*|다음\s*주\s*)?(?:[월화수목금토일]요일|오늘|내일|모레))\s*(까지\s*)?할\s*일\s*(에|로|으로)?\s*(추가해\S*|추가|넣어\S*|등록\S*)\s*[:：]?\s*(.+)$", t.strip())
    if dl_:   # '내일 할 일 추가 운동' -> '운동', 기한 내일 (전에는 '내일  추가 운동'이 할 일 이름이 됐음)
        return {"op": "add", "text": f"{dl_.group(1).strip()}까지 {dl_.group(5).strip(' .,')}"}
    lead = re.match(r"^할\s*일\s*(에|목록에)?\s*(추가해\S*|추가|넣어\S*|등록\S*)\s*[:：]?\s*(.+)$", t.strip())
    if lead:   # '할 일 추가 내일까지 보고서': 앞에 '할 일 추가'가 오면 넣기 (전에는 '할 일 추가'라는 할 일의 기한을 바꾸려 했음)
        return {"op": "add", "text": lead.group(3).strip(" .,")}
    if dm and (m or re.search(r"할\s*일", t)) and not (re.search(r"(추가|넣어|적어|등록)", t) and not re.search(r"(바꿔|변경|미뤄|당겨|옮겨|고쳐)", t)):   # '2번 할 일 내일까지', '보고서 할 일 금요일까지로 바꿔'
        name = re.sub(r"\s*(할\s*일|을|를|은|는)\s*$", "", t[:dm.start()].strip())
        name = re.sub(r"^\d+\s*번\s*", "", name).strip()
        return {"op": "set_due", "number": int(m.group(1)) if m else 0, "name": "" if m else name, "when": dm.group(1).strip()}
    if re.search(r"(추가|넣어|적어|등록|기억해|만들어)", t):
        if re.search(r"[:：]", t):
            after = re.split(r"[:：]", t, maxsplit=1)[1].strip(" .,")
            if after:
                return {"op": "add", "text": after}
        what = re.sub(r"(할\s*일|해야\s*할\s*(것|거|일)|투두|todo|목록|리스트)\s*(에|으로|로|에다)?\s*", " ", t, flags=re.I)
        what = re.sub(r"\s*(을|를)?\s*(추가|넣어|적어|등록|기억해|만들어)\S*\s*$", "", what)
        what = re.sub(r"\s*(을|를)?\s*(추가해\s*줘|추가해|추가|넣어\s*줘|넣어|적어\s*줘|적어|등록해\s*줘|등록해|등록)(?=\s+(\S+\s+)?\S*(까지|전에)|\s+\S*(요일|내일|모레))", "", what)   # '보고서 쓰기 넣어줘 금요일까지'
        what = re.sub(r"^\s*(추가|넣어|등록)\S*\s+", "", what)   # '할 일 추가 장보기' -> '장보기'
        what = re.sub(r"^\s*[:：]\s*|\s*[:：]\s*$", "", what.strip())
        return {"op": "add", "text": what.strip(" .,:") }
    mv2 = re.fullmatch(r"\s*(?:할\s*일\s*)?(\d+)\s*번\s*(?:할\s*일\s*)?(?:을|를|은|는)?\s*((?:이번\s*주\s*|다음\s*주\s*)?(?:[월화수목금토일]요일|오늘|내일|모레))\s*(?:로|으로)\s*(?:미뤄|옮겨|바꿔|넘겨|해)?\S*\s*", t)
    if mv2:   # '2번 할 일 내일로' (전에는 목록만 보여 줬음): 기한을 그날로
        return {"op": "set_due", "number": int(mv2.group(1)), "name": "", "when": mv2.group(2).strip()}
    if re.search(r"(지운|뺀|삭제한|취소한)\s*(할\s*일|거|것|일)", t):
        return {"op": "list", "all": False, "dropped": True}   # '지운 할 일 보여줘': 뺀 일 (지우지 않고 남겨 둔 것)
    dy = re.match(r"^\s*(내일|모레)\s*(까지\s*)?(할\s*일|해야\s*할\s*(일|것|거))", t)   # '오늘 할 일'은 남은 일 전부 그대로
    out_ = {"op": "list", "all": bool(re.search(r"(끝낸|한\s*일|지난|완료한|완료된|끝냈|다\s*한)", t))}
    if dy and not out_["all"]:
        out_["day"] = dy.group(1)   # '내일 할 일 보여줘': 기한이 그날인 것 (전에는 남은 일 전부)
    return out_


_OBS_SRC = re.compile(r"^\s*(?:obs|OBS|오비에스)?\s*(?:소스\s*)?(?P<src>(?:웹\s*)?캠|카메라|웹캠|얼굴\s*캠|캠\s*화면|[^\s]{1,12}\s*소스)\s*(?:을|를|좀)?\s*(?:좀\s*)?(?P<v>꺼|꺼\s*줘|꺼줘|켜|켜\s*줘|켜줘|가려|가려\s*줘|숨겨|숨겨\s*줘|보여\s*줘|보여줘|보이게\s*해\S*|띄워\S*)\s*[.!~]*\s*$"
                      r"|^\s*(?:obs|OBS|오비에스)\s*(?:소스\s*)?(?P<v2>숨겨|보여\s*줘|보여줘|꺼|켜)\s+(?P<src2>.{1,15}?)\s*$")


def obs_source_args(t: str) -> dict | None:
    """'웹캠 꺼', 'obs 소스 숨겨 웹캠': 지금 장면의 소스 하나를 보이게·안 보이게 (obs-websocket SetSceneItemEnabled)."""
    m_ = re.fullmatch(r"\s*(?:obs|OBS|오비에스)\s*(?:장면|씬)\s*(?:을|를)?\s*(.{1,12}?)\s*(?:으로|로)\s*(?:좀\s*)?(?:바꿔|전환|넘겨|변경)?\S*\s*", t)
    if m_ and not re.search(r"(무슨|어떤|어느|다음|이전|그)\s*$", m_.group(1)):   # 'obs 장면 게임으로' (전에는 대화)
        return {"op": "scene", "name": m_.group(1).strip(" .,")}
    if re.fullmatch(r"\s*(?:obs\s*)?(?:지금|현재)?\s*(?:obs\s*)?(?:장면|씬)\s*(?:이|은)?\s*(?:뭐야|뭐|뭐지|어디야|알려\s*줘|알려줘)\s*[?？]?\s*", t, re.I):
        return {"op": "scenes"}   # '지금 장면 뭐야': 지금 장면과 목록 (전에는 대화)
    m = _OBS_SRC.search(t.strip())
    if not m:
        return None
    src = (m.group("src") or m.group("src2") or "").strip()
    v = m.group("v") or m.group("v2") or ""
    src = re.sub(r"\s*소스$", "", src).strip()
    if re.fullmatch(r"(웹\s*)?캠|카메라|웹캠|얼굴\s*캠|캠\s*화면", src):
        src = "캠"
    if not src:
        return None
    return {"op": "source", "name": src, "want": "off" if re.match(r"(꺼|가려|숨겨)", v) else "on"}


def obs_args(t: str) -> dict | None:
    if re.fullmatch(r"\s*(obs|OBS|오비에스|방송)?\s*(씬|장면)\s*(을|를|좀)?\s*(바꿔|전환|변경|넘겨)\S*\s*", t):
        return {"op": "scenes"}   # 'OBS 장면 바꿔': 어느 장면인지 안 말했으니 목록만 (전에는 'OBS'라는 장면을 찾았음)
    if re.search(r"(obs|OBS|오비에스|방송)\s*녹화\S*\s*(파일|폴더)?\s*(은|는|이|가)?\s*(어디\s*(에\s*)?(있어|저장\S*)|어딨어|어디야)", t):
        return {"op": "record_dir"}   # 'obs 녹화 어디 저장돼': OBS 녹화 폴더 (GetRecordDirectory, 전에는 대화)
    sa = obs_source_args(t)
    if sa is not None:
        return sa
    if re.search(r"(방송|스트림|송출|스트리밍|녹화)", t) and re.search(r"(끝났|꺼졌|켜졌|시작했|시작됐|종료했|종료됐|껐|켰|켜져\s*있|꺼져\s*있|되고\s*있|나가고\s*있)", t):
        return {"op": "status"}   # '방송 끝났어?': 상태만 봄 (전에는 방송을 끄려 했음)
    m = re.search(r"(마이크|데스크톱\s*오디오|게임\s*소리|게임\s*사운드|브금|bgm|BGM)\s*(볼륨|소리|음량)?\s*(을|를|좀)?\s*(?:(\d{1,3})\s*(%|퍼센트)?\s*(?:으로|로)|(줄여|낮춰|작게|내려|키워|올려|크게|높여))", t)
    if m and not re.search(r"(꺼|켜|음소거)", t):   # '마이크 볼륨 줄여': OBS 그 소리만 (전에는 컴퓨터 전체 볼륨을 줄였음)
        name = re.sub(r"\s+", " ", m.group(1))
        name = {"게임 사운드": "게임 소리", "bgm": "브금", "BGM": "브금"}.get(name, name)
        if m.group(4):
            return {"op": "volume", "input": name, "percent": max(0, min(100, int(m.group(4))))}
        return {"op": "volume", "input": name, "step_db": -3.0 if re.match(r"(줄여|낮춰|작게|내려)", m.group(6)) else 3.0}
    if "녹화" in t:   # '방송 녹화 시작'은 녹화 (전에는 방송을 시작하려 했음)
        if re.search(r"(중이|하고\s*있|되고\s*있|상태)", t):
            return {"op": "status"}
        if re.search(r"(시작|켜|해줘|해)", t) and not re.search(r"(꺼|끄|종료|끝|멈춰|중지|그만)", t):
            return {"op": "start_record"}
        if re.search(r"(꺼|끄|종료|끝|멈춰|중지|그만)", t):
            return {"op": "stop_record"}
    m = re.search(r"^\s*(대기|시작|종료|엔딩|오프닝|휴식|쉬는\s*시간|잡담|게임|브레이크|잠시만)\s*화면\s*(?:으로|로)?\s*(?:좀\s*)?(바꿔|전환|넘겨|띄워|틀어|돌려)?\S*\s*$", t)
    if m and (m.group(2) or re.search(r"(으로|로)\s*$", t)):   # '대기 화면 띄워', '게임 화면으로': OBS 장면 (전에는 프로그램을 열거나 화면을 읽었음)
        return {"op": "scene", "name": m.group(1)}
    if re.search(r"(방송|스트림|송출|스트리밍)", t):
        if re.search(r"(켜|시작|틀어)", t) and not re.search(r"(그만|중지|중단)", t):
            return {"op": "start_stream"}
        if re.search(r"(꺼|끄|종료|끝|멈춰|그만|중지|중단)", t):
            return {"op": "stop_stream"}
        if re.search(r"(상태|중이|하고\s*있)", t):
            return {"op": "status"}
    if "녹화" in t:
        if re.search(r"(중이|하고\s*있|되고\s*있|상태)", t):
            return {"op": "status"}   # '녹화 중이야?' (전에는 대화로 갔음)
        if re.search(r"(시작|켜|해줘|해)", t) and not re.search(r"(꺼|끄|종료|끝|멈춰|중지|그만)", t):
            return {"op": "start_record"}
        if re.search(r"(꺼|끄|종료|끝|멈춰|중지|그만)", t):
            return {"op": "stop_record"}
    if re.search(r"(장면|씬)", t):
        if re.search(r"(목록|뭐\s*있|보여)", t):
            return {"op": "scenes"}
        m = re.search(r"([^\s]+(?:\s[^\s]+)?)\s*(?:장면|씬)\s*(?:으로|로)?\s*(?:바꿔|전환|넘겨|변경)", t) or \
            re.search(r"(?:장면|씬)\s*(?:을|를)?\s*(.+?)\s*(?:으로|로)\s*(?:바꿔|전환|넘겨|변경)", t) or \
            re.search(r"(?:장면|씬)\s*(?:을|를)?\s*(?:좀\s*)?(?:바꿔|전환|넘겨|변경)\S*\s+(.+?)\s*(?:으로|로)?$", t)
        if m:
            return {"op": "scene", "name": m.group(1).strip(" .,")}
        if re.fullmatch(r"(obs\s*)?(장면|씬)\s*(좀\s*)?(바꿔|전환|넘겨|변경)\S*\s*", t.strip(), re.I):
            return {"op": "scenes"}   # '씬 바꿔'만: 어느 장면인지 몰라서 목록만 보여 줌 (전에는 그냥 대화)
    if re.search(r"(리플레이|리플레이\s*버퍼|다시\s*보기\s*버퍼)\s*(를|을)?\s*(저장|따|남겨|떠)", t, re.I):
        return {"op": "save_replay"}   # '리플레이 저장': OBS 리플레이 버퍼를 파일로 (obs-websocket SaveReplayBuffer)
    t = re.sub(r"(데스크톱|데스크탑|데탑)\s*(오디오|소리|사운드)", "데스크톱 오디오", t)   # '데스크톱 소리 꺼': OBS 의 데스크톱 오디오 (전에는 컴퓨터 전체 소리를 껐음)
    m = re.search(r"^\s*(.{1,12}?)\s*(?:씬|장면)\s*(?:으로|로)\s*(?:좀\s*)?(?:바꿔|전환|넘겨|변경|가)?\S*\s*$", t)
    if m and not re.search(r"(무슨|어떤|어느|다음|이전|그)\s*$", m.group(1)):   # '게임 씬으로' (전에는 그냥 대화)
        return {"op": "scene", "name": m.group(1).strip(" .,")}
    m = re.search(r"^\s*(자리\s*비움|잠깐\s*자리\s*비움|잠시\s*자리\s*비움|대기|휴식|브레이크)\s*화면\s*(?:으로|로)?\s*(?:좀\s*)?(?:바꿔|전환|넘겨|띄워|틀어|돌려)?\S*\s*$", t)
    if m:   # '자리 비움 화면' (전에는 화면을 읽었음)
        return {"op": "scene", "name": re.sub(r"^(잠깐|잠시)\s*", "", m.group(1)).strip()}
    t = re.sub(r"^\s*(bgm|BGM|배경\s*음악)(?=\s*(을|를|좀)?\s*(꺼|켜|음소거))", "브금", t)   # '브금 꺼': OBS 의 브금 소리 (전에는 '브금' 프로그램을 닫으려 했음)
    if re.fullmatch(r"\s*(지금\s*)?(방송\s*)?(마이크|마이크\s*소리)\s*(가|이|는)?\s*(지금\s*)?(꺼져|켜져|음소거\s*(돼|되어|된\s*거|중)|살아|들어가고|잡히고|나가고)\s*(있어|있나|있니|있어요|있는\s*거야|야|이야|인가|있지)?\s*[?？]?\s*", t) \
            and (re.search(r"[?？]|있나|있니|있는\s*거|인가|있지", t) or re.search(r"(꺼져|켜져|음소거)\s*(있어|돼|중)", t)):
        return {"op": "mics"}   # '마이크 꺼져 있어?': 보기만 (전에는 마이크를 껐음)
    m = re.search(r"(마이크|데스크톱\s*오디오|게임\s*소리|^\s*브금)\s*(을|를|좀)?\s*(음소거\s*(를|을)?\s*(풀어|해제|꺼)|꺼|켜|음소거)", t)
    if m:   # '마이크 켜'는 켜기만, '마이크 꺼·음소거'는 끄기만 (전에는 둘 다 켜짐·꺼짐을 뒤집어서 켜진 마이크를 '켜'라고 하면 꺼졌음)
        want = "on" if re.match(r"(켜|음소거\s*(를|을)?\s*(풀어|해제|꺼))", m.group(3)) else "off"
        return {"op": "mute", "input": m.group(1).strip(), "want": want}
    if re.search(r"(obs|OBS|오비에스)", t) and re.search(r"(상태|어때)", t):
        return {"op": "status"}
    return None


def news_args(t: str) -> dict:
    n = re.search(r"(\d{1,2})\s*(개|건|가지|줄)", t)
    t2 = t[:n.start()] + " " + t[n.end():] if n else t
    topic = re.sub(r"(오늘|요즘|최근|최신|주요|뉴스|소식|헤드라인|기사|알려\S*|보여\S*|정리\S*|요약\S*|좀|줘|뭐\s*있어\S*|무슨|새로운|있어\S*|있나\S*|관련|에\s*대한|의|만)", " ", t2)
    out = {"topic": re.sub(r"\s+", " ", topic).strip(" .,?")}
    if n:
        out["count"] = max(1, min(10, int(n.group(1))))   # '주요 뉴스 3개'
    return out


def chzzk_args(t: str) -> dict:
    don = bool(re.search(r"(후원|도네)", t))
    if re.search(r"(그만|안)\s*읽|읽지\s*마|읽기\s*꺼", t):
        return {"op": "read_off", "what": "donation" if don else "chat"}
    if re.search(r"읽어", t):
        return {"op": "read_on", "what": "donation" if don else "chat"}
    if don:
        return {"op": "donations"}
    if re.search(r"(질문|물어\S*)\S*\s*.*(답|대답)|답\s*(초안|만들|써)", t):
        return {"op": "answers"}
    if re.search(r"(자주|많이)\s*(나오는|묻는|하는)?\s*질문|질문\s*(정리|뭐|모아)", t):
        return {"op": "faq"}
    if re.search(r"(요약|정리)", t):
        return {"op": "summary"}
    if re.search(r"(연결|상태|붙어)", t):
        return {"op": "status"}
    return {"op": "recent"}


_TEACH = re.compile(r"^(?:앞으로|다음부터는?|이제부터는?|이제|나중에도)?\s*(['\"“‘]?)(.{1,12}?)\1\s*(?:이?라고|하고)\s*(?:내가\s*)?(?:하면|말하면|부르면|외치면|하거든)\s*[,，]?\s*(?:너는|자비스는|넌)?\s*()(.+)$")


def routine_args(t: str) -> dict | None:
    m = re.match(r"^\s*(.+?)\s*(?:이|가)?\s*(?:켜지면|켜면|실행되면|열리면|시작되면)\s*(.+?)\s*루틴", t)
    if m:
        stop = bool(re.search(r"(그만|빼|취소|하지\s*마)", t))
        return {"op": "untrigger" if stop else "trigger", "program": m.group(1).strip(), "name": m.group(2).strip()}
    if re.search(r"자동\s*루틴\S*\s*(목록|뭐|보여)", t):
        return {"op": "triggers"}
    m = re.match(r"^\s*(?:방금|아까)\s*(?:한|했던)\s*(?:거|것|일)\S*\s*(?:(.{1,15}?)\s*루틴\s*(?:으로|로)|루틴\s*(?:으로|로))\s*(?:저장|만들어|등록)", t)
    if m:   # '방금 한 거 퇴근 루틴으로 저장해줘'
        return {"op": "save_last", "name": (m.group(1) or "").strip()}
    m = re.match(r"^\s*(.+?)\s*루틴\s*(?:에|에다|에다가)\s*(.+?)\s*(?:도\s*)?(?:추가|넣어|더\s*해|붙여)\S*\s*$", t)
    if m:   # '퇴근 루틴에 메모장 열기 추가' (전에는 루틴을 실행했음)
        return {"op": "add_step", "name": m.group(1).strip(), "step": m.group(2).strip()}
    m = re.match(r"^\s*(.+?)\s*루틴\S*\s*(?:을|를)?\s*(?:만들어|등록|저장|추가)\S*\s*[:：]?\s*(.+)$", t, re.S)
    if m and m.group(2).strip():
        return {"op": "create", "name": m.group(1).strip(), "body": m.group(2).strip()}
    if re.search(r"루틴\S*\s*(목록|뭐\s*있|보여)", t):
        return {"op": "list"}
    m = re.match(r"^\s*(.+?)\s*루틴\S*\s*(?:을|를)?\s*(지워|삭제|빼|없애)", t)
    if m:
        return {"op": "remove", "name": m.group(1).strip()}
    m = re.match(r"^\s*(.+?)\s*루틴\S*\s*(?:을|를)?\s*(실행|시작|돌려|해\s*줘|켜)?", t)
    if m and m.group(1).strip():
        return {"op": "run", "name": m.group(1).strip()}
    return None


def voice_args(t: str) -> dict:
    if re.search(r"(목록|뭐\s*있|종류|어떤)", t):
        return {"op": "list"}
    if re.search(r"(빠르게|빨리)", t):
        return {"op": "speed", "delta": 0.2}
    if re.search(r"(천천히|느리게|느릿)", t):
        return {"op": "speed", "delta": -0.2}
    if re.search(r"(윈도우|기본|원래)", t):
        return {"op": "set", "engine": "windows"}
    if re.search(r"남자|남성", t):
        return {"op": "set", "engine": "edge", "who": "남자"}
    if re.search(r"여자|여성", t):
        return {"op": "set", "engine": "edge", "who": "여자"}
    if re.search(r"(들려|시험|테스트|들어)", t):
        return {"op": "test"}
    return {"op": "list"}


def focus_args(t: str) -> dict:
    if re.search(r"(그만|끝내|멈춰|취소|꺼|해제|풀어)", t):
        return {"op": "stop"}
    if re.search(r"(방해\s*금지|조용히\s*(있어|해\s*줘)|말\s*(좀\s*)?걸지\s*마)", t):
        m = re.search(r"(\d{1,3})\s*(분|시간)", t)
        return {"op": "quiet", "minutes": (int(m.group(1)) * (60 if m.group(2) == "시간" else 1)) if m else 60}
    if re.search(r"(몇\s*분|얼마|남았)", t):
        return {"op": "status"}
    work = re.search(r"(\d+)\s*분\s*(동안\s*)?집중", t) or re.match(r"\s*집중\s*(\d+)\s*분", t)
    rest = re.search(r"(\d+)\s*분\s*(휴식|쉬)", t)
    cyc = re.search(r"(\d+)\s*(번|회|세트)", t)
    return {"op": "start", "work": int(work.group(1)) if work else 25, "rest": int(rest.group(1)) if rest else 5,
            "cycles": int(cyc.group(1)) if cyc else 4}


_MC_ITEM_IDS = {r"다이아(몬드)?": "diamond", r"철(괴)?": "iron_ingot", r"금(괴)?": "gold_ingot", r"에메랄드": "emerald", r"빵": "bread",
                r"스테이크|구운\s*소고기": "cooked_beef", r"횃불": "torch", r"엔더\s*진주": "ender_pearl", r"석탄": "coal", r"나무|원목": "oak_log",
                r"황금\s*사과": "golden_apple", r"사과": "apple", r"화살": "arrow", r"활": "bow", r"양동이": "bucket", r"네더라이트(\s*주괴)?": "netherite_ingot"}
_MC_ITEMS = r"(다이아몬드|다이아|철괴|철|금괴|금|에메랄드|빵|스테이크|구운\s*소고기|횃불|엔더\s*진주|석탄|원목|나무|황금\s*사과|사과|화살|활|양동이|네더라이트\s*주괴|네더라이트)"


def minecraft_args(t: str) -> dict:
    t = re.sub(r"^\s*(마크|마인크래프트)\s*(서버)?\s*(에서|에)?\s+(?=(?!(tps|tp|op|mspt)\b)[A-Za-z0-9_]{3,16}(\s|님|씨|을|를|한테|에게|의|$))", "", t, flags=re.I)   # '마크 steve 크리로 바꿔': 닉네임 앞 '마크' 떼기
    m = re.search(r"(?<![\w:])/([a-zA-Z][^\n]*?)\s*(?:보내|실행|쳐|입력|해\s*줘|$)", t)
    if m:
        return {"op": "command", "cmd": m.group(1).strip()}
    m = re.search(r"(?<![a-z])(tps|mspt|틱)(?![a-z])", t, re.I)
    if m and not re.search(r"(바꿔|맞춰|설정)", t):   # '서버 tps 얼마야': 페이퍼 /tps·/mspt (보기만, 묻지 않음)
        return {"op": "command", "cmd": "mspt" if m.group(1).lower() == "mspt" else "tps"}
    if re.search(r"화이트\s*리스트\s*(목록|누구|보여|뭐|확인|알려)", t):
        return {"op": "command", "cmd": "whitelist list"}
    if re.search(r"화이트\s*리스트", t) and re.search(r"(추가|넣어|등록|빼|제거|삭제)", t) and not re.search(r"([A-Za-z0-9_]{3,16})", t):
        return {"op": "notyet", "say": "화이트리스트에는 마크 닉네임(영문·숫자·_ 3~16자)으로 말씀해 주세요. 예: '화이트리스트에 Steve 추가'. 아무것도 바꾸지 않았어요."}
    mw_ = re.fullmatch(r"\s*([A-Za-z0-9_]{3,16})\s*(한테|에게|님한테)?\s*(귓속말|귓말|귓)\s*(로)?\s*(보내\S*\s*)?['\"“]?(.{1,80}?)['\"”]?\s*(이?라고)?\s*(보내\S*|해\S*|줘)?\s*", t)
    if mw_ and mw_.group(6).strip():   # 'Steve 귓속말 안녕': 바닐라 /tell (먼저 물음, 전에는 대화)
        return {"op": "command", "cmd": f"tell {mw_.group(1)} {mw_.group(6).strip()}"}
    m = re.search(r"(?:날씨|비)\s*(을|를|가|좀)?\s*(좀\s*)?(맑게|맑음|그치게|그쳐|그만\s*오게|안\s*오게|멈춰|비\s*오게|오게|내리게|비|천둥|번개)", t)
    if m:   # '마크 날씨 맑게', '마크 비 그쳐': 바닐라 /weather clear|rain|thunder (먼저 물음)
        return {"op": "command", "cmd": "weather " + ("clear" if re.search(r"(맑|그치|그쳐|그만|안\s*오|멈춰)", m.group(3)) else "thunder" if re.search(r"(천둥|번개)", m.group(3)) else "rain")}
    m = re.search(r"시간\s*(을|를)?\s*(좀\s*)?(낮|아침|밤|저녁|한밤|정오|자정)\s*(으로|로)?", t) \
        or re.fullmatch(r"\s*(마크|마인크래프트)\s*(좀\s*)?(낮|아침|밤|저녁|한밤|정오|자정)\s*(으로|로)\s*(바꿔|해|만들어|돌려)?\S*\s*", t)
    if m:   # '마크 낮으로'도 (전에는 대화)   # '마크 시간 낮으로': 바닐라 /time set day|night|noon|midnight (먼저 물음)
        return {"op": "command", "cmd": "time set " + {"낮": "day", "아침": "day", "밤": "night", "저녁": "night", "한밤": "midnight", "자정": "midnight", "정오": "noon"}[m.group(3)]}
    m = re.search(r"[\"'“‘](.+?)[\"'”’]\s*(?:라고|이라고)?\s*(?:말해|공지|알려|보내)", t)
    if m:
        return {"op": "command", "cmd": "say " + m.group(1).strip()}
    m = re.match(r"^\s*(마크|마인크래프트)\s*(서버\s*)?(에\s*)?(?:전체\s*)?공지\s*[:：]?\s+(?!(보내|해|띄워|좀))(.{2,80})$", t)
    if m:   # '마크 공지 오늘 이벤트 있어요': /say (보내기 전에 물음. 전에는 서버 상태만 봤음)
        return {"op": "command", "cmd": "say " + m.group(5).strip()}
    m = re.match(r"^\s*" + r"([A-Za-z0-9_]{3,16})" + r"\s*(을|를|님|씨)?\s*(좀\s*)?(나|저|내)\s*(한테|에게|쪽으로|옆으로)", t)
    if m:   # 'steve 나한테 tp': '나'가 마크에서 누구인지 몰라서 하지 않음
        return {"op": "notyet", "say": f"마크에서 '나'가 누구인지 몰라요. '{m.group(1)} alex한테 tp'처럼 닉네임으로 말씀해 주세요. 아무것도 하지 않았어요."}
    m = re.match(r"^\s*([A-Za-z0-9_]{3,16})\s*(을|를|님|씨)?\s*(좀\s*)?(크리에이티브|크리|서바이벌|서바|어드벤처|모험|관전|스펙테이터)\s*(모드)?\s*(로|으로)?\s*(좀\s*)?(바꿔|해|전환|만들어)?\S*\s*$", t, re.I)
    if m:   # 'steve 크리로 바꿔': /gamemode (먼저 물음, 전에는 그냥 대화)
        mode = {"크리": "creative", "크리에이티브": "creative", "서바": "survival", "서바이벌": "survival", "모험": "adventure", "어드벤처": "adventure", "관전": "spectator", "스펙테이터": "spectator"}[m.group(4)]
        return {"op": "command", "cmd": f"gamemode {mode} {m.group(1)}"}
    m = re.search(r"(공지|메시지|말)\s*(을|를)?\s*(좀\s*)?(보내|해|띄워)\s*(줘)?\s*[:：]?\s*(.{2,80})$", t)
    if m:   # '서버에 공지 보내 곧 재시작': /say (보내기 전에 물음)
        return {"op": "command", "cmd": "say " + m.group(6).strip()}
    _nm = r"([A-Za-z0-9_]{3,16})"   # 마크 닉네임 (영문·숫자·_ 3~16자)
    vf_ = re.search(r"(킥|추방|강퇴|밴|차단|영구\s*정지)\s*(해\s*줘|해줘|해|시켜\S*)?\s+" + _nm + r"\s*$", t)
    if vf_ and not re.search(r"(풀어|해제|언밴)", t):   # '마크 밴 steve', '마크 킥 steve' (시키는 말이 앞, 전에는 대화): 먼저 물음
        return {"op": "command", "cmd": ("ban " if re.match(r"(밴|차단|영구)", vf_.group(1)) else "kick ") + vf_.group(3)}
    m = re.search(_nm + r"\s*(을|를|님|씨)?\s*(좀\s*)?(킥|추방|강퇴|쫓아\s*내|내보내)", t)
    if m:   # '마크 서버에서 steve 킥해': /kick (먼저 물음)
        return {"op": "command", "cmd": "kick " + m.group(1)}
    m = re.search(_nm + r"\s*(을|를|님|씨)?\s*(좀\s*)?(밴|차단|영구\s*정지)", t)
    if m and not re.search(r"(풀어|해제|언밴)", t):
        return {"op": "command", "cmd": "ban " + m.group(1)}
    m = re.search(_nm + r"\s*(을|를|님|씨)?\s*(좀\s*)?(밴|차단)\s*(을|를)?\s*(풀어|해제)|" + _nm + r"\s*(을|를)?\s*언밴", t)
    if m:
        return {"op": "command", "cmd": "pardon " + (m.group(1) or m.group(6))}
    m = re.search(_nm + r"\s*(을|를|님|씨)?\s*(좀\s*)?(?:" + r"([A-Za-z0-9_]{3,16})\s*(?:한테|에게|로|으로)\s*)?(?:텔레포트|텔포|tp|순간\s*이동)(?:\s*(?:시켜|해))?\S*(?:\s+([A-Za-z0-9_]{3,16}))?", t, re.I)
    if m and (m.group(4) or m.group(5)) and m.group(1).lower() != "tp":   # 'steve 텔레포트 alex', 'steve alex한테 텔포': /tp (먼저 물음)
        return {"op": "command", "cmd": f"tp {m.group(1)} {m.group(4) or m.group(5)}"}
    m = re.search(_nm + r"\s*(한테|에게|님한테)?\s*" + _MC_ITEMS + r"\s*(?:(\d{1,4})\s*개)?\s*(좀\s*)?(줘|주세요|지급|줄래|줄\s*수|주실|주시|주라)", t, re.I)
    if m:   # 'steve 다이아 5개 줘': /give (먼저 물음). 아는 아이템 이름만 (모르는 건 하지 않음)
        item = next(v for k, v in _MC_ITEM_IDS.items() if re.fullmatch(k, m.group(3)))
        n = max(1, min(64, int(m.group(4)))) if m.group(4) else 1
        return {"op": "command", "cmd": f"give {m.group(1)} minecraft:{item} {n}"}
    if re.fullmatch(_nm + r"\s*(을|를|님|씨)?\s*(좀\s*)?(텔레포트|텔포|tp|순간\s*이동)\s*(시켜|해)?\S*", t.strip(), re.I):
        return {"op": "notyet", "say": "누구 옆으로 보낼지도 말씀해 주세요. 예: 'Steve 텔레포트 Alex'. 아무것도 하지 않았어요."}
    m = re.search(r"화이트\s*리스트\s*(에|에서)?\s*()(추가|넣어|등록|빼|제거|삭제)\S*\s+" + _nm, t)
    if m:   # '화이트리스트 추가 steve'
        return {"op": "command", "cmd": ("whitelist remove " if re.search(r"(빼|제거|삭제)", m.group(3)) else "whitelist add ") + m.group(4)}
    m = re.search(r"화이트\s*리스트\s*(에|에서)?\s*" + _nm + r"\s*(을|를|님)?\s*(추가|넣어|등록|빼|제거|삭제)", t) or \
        re.search(_nm + r"\s*(을|를|님)?\s*화이트\s*리스트\s*(에|에서)?\s*()(추가|넣어|등록|빼|제거|삭제)", t)
    if m:
        name, verb = m.group(2) if m.re.pattern.startswith("화이트") else m.group(1), m.group(4)
        return {"op": "command", "cmd": ("whitelist remove " if re.search(r"(빼|제거|삭제)", verb) else "whitelist add ") + name}
    m = re.search(_nm + r"\s*(한테|에게|님한테)?\s*(을|를)?\s*(오피|op|관리자\s*권한)\s*(을|를)?\s*(줘|주|줄|해)", t, re.I)
    if m:   # 관리자 권한은 큰일이라 먼저 물음
        return {"op": "command", "cmd": "op " + m.group(1)}
    m = re.search(_nm + r"\s*(한테서|에게서)?\s*(오피|op|관리자\s*권한)\s*(을|를)?\s*(빼|뺏|해제|회수)", t, re.I)
    if m:
        return {"op": "command", "cmd": "deop " + m.group(1)}
    m = re.search(_nm + r"\s*(의|한테|에게)?\s*(게임\s*모드|겜\s*모드|겜모)\s*(을|를)?\s*(크리에이티브|크리|서바이벌|서바|모험|어드벤처|관전|스펙테이터)", t, re.I)
    if m:   # 'steve 게임모드 크리에이티브': /gamemode (먼저 물음, 전에는 게임 모드 켜기로 갔음)
        mode = {"크리": "creative", "크리에이티브": "creative", "서바": "survival", "서바이벌": "survival", "모험": "adventure", "어드벤처": "adventure", "관전": "spectator", "스펙테이터": "spectator"}[m.group(5)]
        return {"op": "command", "cmd": f"gamemode {mode} {m.group(1)}"}
    m = re.search(r"난이도\s*(을|를)?\s*(좀\s*)?(평화|피스풀|쉬움|이지|보통|노멀|노말|어려움|하드)", t, re.I)
    if m:   # '마크 난이도 하드': /difficulty (먼저 물음)
        return {"op": "command", "cmd": "difficulty " + {"평화": "peaceful", "피스풀": "peaceful", "쉬움": "easy", "이지": "easy", "보통": "normal", "노멀": "normal", "노말": "normal", "어려움": "hard", "하드": "hard"}[m.group(3)]}
    if re.search(r"(월드|맵|서버)?\s*(을|를)?\s*(저장|세이브)\s*(해|해줘|해\s*줘|좀)?\s*$", t) and not re.search(r"(백업|파일|어디)", t):
        return {"op": "command", "cmd": "save-all"}   # '마크 서버 저장해': /save-all (먼저 물음, 전에는 상태만 봤음)
    if re.search(r"(재시작|재부팅|리부트|껐다\s*켜|다시\s*켜)", t):
        return {"op": "notyet", "say": "마크 서버 재시작은 아직 못 해요 (서버를 다시 켜는 실행 파일을 몰라요). 서버 창에서 직접 해 주세요."}
    if re.search(r"(서버)\s*(을|를|좀)?\s*(꺼|끄|종료|내려|stop)", t, re.I):
        return {"op": "notyet", "say": "마크 서버 끄기는 자비스가 하지 않아요 (접속한 사람이 튕겨요). 서버 창에서 직접 stop 해 주세요."}
    if re.search(r"서버\s*(을|를|좀)?\s*(켜(?!\s*져|졌|\s*있)|열어|실행(?!\s*중|\s*돼|\s*되)|시작|돌려)", t):   # '서버 켜져 있어?'는 상태 보기
        return {"op": "notyet", "say": "마크 서버 켜기는 아직 못 해요 (서버 실행 파일 위치를 몰라요). 서버를 켠 뒤 '마크 서버 상태'라고 해 주세요."}
    if re.search(r"플러그인\s*(을|를)?\s*(다시\s*불러|리로드|reload)", t, re.I):
        return {"op": "notyet", "say": "플러그인 다시 불러오기는 아직 못 해요. 서버를 직접 재시작해 주세요."}
    m = re.search(r"명령(?:어)?\s*[:：]?\s*(.+?)\s*(?:보내|실행|쳐|입력|해\s*줘)", t)
    if m:
        return {"op": "command", "cmd": m.group(1).strip()}
    if re.search(r"(에러|오류|로그)", t) and re.search(r"(알림|알려)", t) and re.search(r"(그만|끄|꺼|말아|하지\s*마|안\s*해도)", t):
        return {"op": "logwatch_off"}
    if re.search(r"(에러|오류)\S*\s*(가|이)?\s*(생기면|나면|뜨면|있으면|올라오면)", t) and re.search(r"(알려|알림)", t) \
            or re.search(r"(에러|오류)\s*알림\s*(켜|해\s*줘|시작)", t):
        return {"op": "logwatch_on"}
    if re.search(r"(로그|에러|오류|경고|렉|랙|버벅|밀린|밀려)", t):
        d = re.search(r"(어제|그저께|그제)", t)
        return {"op": "log", "day": {"어제": 1}.get(d.group(1), 2)} if d else {"op": "log"}
    host = re.search(r"((?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}|\d{1,3}(?:\.\d{1,3}){3})(?::(\d{2,5}))?", t)
    extra = {"host": host.group(1), "port": int(host.group(2)) if host.group(2) else None} if host else {}
    if re.search(r"(접속자|누구|몇\s*명|플레이어|사람)", t):
        return {"op": "players", **extra}
    return {"op": "status", **extra}


def game_args(t: str) -> dict:
    if re.search(r"(이건|이거|지금\s*이거)\s*게임", t):
        return {"op": "not_game" if re.search(r"(아니|아냐|아님)", t) else "is_game"}
    if re.search(r"자동", t):
        return {"op": "auto"}
    if re.search(r"(꺼|끄|끝|해제|그만)", t):
        return {"op": "off"}
    if re.search(r"(켜|시작|해\s*줘|들어가)", t):
        return {"op": "on"}
    return {"op": "status"}


def overlay_args(t: str) -> dict:
    if re.search(r"(꺼|끄|숨|치워|없애)", t):
        return {"op": "off"}
    return {"op": "on"}


def highlight_args(t: str) -> dict:
    if re.search(r"(잘라|자르|뽑아|만들어|추출)", t) and re.search(r"(클립|하이라이트|명장면|쇼츠|숏츠)", t):
        m = re.search(r"(어제|그저께)", t)
        return {"op": "clip", "day": {"어제": 1, "그저께": 2}.get(m.group(1), 0) if m else 0,
                "vertical": bool(re.search(r"(쇼츠|숏츠|세로|틱톡|릴스)", t))}
    if re.search(r"(목록|보여|몇\s*개|뭐\s*있|정리|찾아|어디\s*있)", t):   # '어제 방송 하이라이트 찾아줘'도 목록 (전에는 '찾아'라는 표시를 남겼음)
        return {"op": "list"}
    note = re.sub(r"(지금|여기|하이라이트|명장면|클립|표시\S*|체크\S*|남겨\S*|따\S*|저장\S*|기록\S*|찍어\S*|해\s*줘|줘|좀|(?<![가-힣])해$)", " ", t)   # '하이라이트 저장'의 '저장'은 메모가 아님
    return {"op": "mark", "note": re.sub(r"\s+", " ", note).strip(" .,:")}


def youtube_args(t: str) -> dict:
    url = _URL.search(t)
    if re.search(r"(슈퍼\s*챗|슈챗)", t):
        return {"op": "superchats"}
    if re.search(r"(그만|꺼|끊|중지|멈춰)", t):
        return {"op": "stop"}
    if re.search(r"(받아|연결|시작|켜|붙어)", t) or url:
        return {"op": "start", "video": url.group(0) if url else ""}
    if re.search(r"(자주|많이)\s*(나오는|묻는|하는)?\s*질문|질문\s*(정리|뭐|모아)", t):
        return {"op": "faq"}
    if re.search(r"(요약|정리)", t):
        return {"op": "summary"}
    return {"op": "recent"}


def snapshot_args(t: str) -> dict:
    m = re.search(r"(\d+)\s*번\s*(화면|스샷|캡처|캡쳐)", t)
    if m:
        return {"op": "describe", "number": int(m.group(1)), "task": t}
    if re.search(r"(저장한|찍은|남긴|캡처한|캡쳐한)", t):
        q = re.sub(r"(저장한|찍은|남긴|캡처한|캡쳐한|화면|스크린\s*샷|스샷|캡처|캡쳐|찾아\S*|보여\S*|목록|좀|줘|어제|오늘|최근|이번\s*주)", " ", t)
        days = 1 if "오늘" in t else 2 if "어제" in t else 7 if re.search(r"(최근|이번\s*주)", t) else None
        return {"op": "find", "query": re.sub(r"\s+", " ", q).strip(" .,"), "days": days}
    note = re.sub(r"(지금|전체|(?<![가-힣])온(?![가-힣])|화면|스크린\s*샷|스샷|캡처해|캡쳐해|캡처|캡쳐|을|를|저장\S*|찍어\S*|남겨\S*|기록\S*|해\s*줘|줘|(?<![가-힣])해(?![가-힣])|해$)", " ", t)
    return {"op": "save", "note": re.sub(r"\s+", " ", note).strip(" .,")}   # '전체 화면 캡처해'에 '전체 해' 같은 메모가 붙지 않음


def timer_args(t: str) -> dict:
    if re.search(r"(스톱\s*워치|초시계)", t):   # '스톱워치 시작', '스톱워치 몇 분 됐어', '스톱워치 멈춰' (시간만 셈, 울리지 않음)
        if re.search(r"(멈춰|정지|그만|끝|멈추|스톱(?!\s*워치)|꺼|종료)", t):
            return {"op": "stopwatch", "do": "stop"}
        if re.search(r"(시작|켜|재\s*줘|재줘|다시|처음부터|돌려)", t):
            return {"op": "stopwatch", "do": "start"}
        return {"op": "stopwatch", "do": "show"}
    if re.search(r"(남은\s*시간|몇\s*(개|분|시)|목록|뭐\s*있|보여|얼마\s*나?\s*남|언제\s*(울려|울리|야|맞춰))", t) and not _DUR.search(t):
        return {"op": "list"}   # '내일 알람 몇 시야' (전에는 '몇 시야'라는 알람을 만들려 했음)
    if re.search(r"(알람|모닝콜)\s*(의)?\s*(소리|음|벨\s*소리|노래|음악)\s*(을|를|좀)?\s*(바꿔|변경|설정|골라|바꾸|키워|줄여)", t):
        return {"op": "sound"}   # '알람 소리 바꿔' (전에는 '소리 바꿔'라는 알람을 만들려 했음)
    m = re.match(r"^((?:내일\s*|오늘\s*)?(?:오전|오후|아침|저녁|밤)?\s*\d{1,2}\s*시(?:\s*반|\s*\d{1,2}\s*분)?)\s*(?:에\s*맞춘\s*|에\s*맞춰\s*둔\s*|짜리\s*)?(?:알람|모닝콜)\s*(?:을|를|은|는)?\s*(.+?)\s*(?:으로|로)\s*(?:바꿔|옮겨|변경|미뤄|당겨)\S*\s*$", t.strip())
    if m and re.search(r"\d{1,2}\s*시", m.group(2)):   # '7시 알람 8시로 바꿔' (전에는 '로 바꿔'라는 새 알람을 만들었음)
        return {"op": "move", "src": m.group(1), "dst": m.group(2)}
    m = re.search(r"^(.*?\d{1,2}\s*시[^을를]*?)\s*(을|를|에서)\s*(.+?)\s*(으로|로)\s*(바꿔|옮겨|변경|미뤄|당겨)", t)
    if m and re.search(r"(알람|타이머|알림)", t):   # '알람 7시를 7시 반으로 바꿔줘'
        return {"op": "move", "src": m.group(1), "dst": m.group(3)}
    m = re.match(r"^(내일\s*|오늘\s*)?(알람|모닝콜)\s*(을|를)?\s*(.+?)\s*(으로|로)\s*(바꿔|옮겨|변경|미뤄|당겨)\S*\s*$", t.strip())
    if m and re.search(r"\d{1,2}\s*시", m.group(4)):   # '알람 7시 반으로 바꿔': 맞춰 둔 알람이 하나면 그것 (전에는 새 알람을 만들었음)
        return {"op": "move", "src": "", "dst": ((m.group(1) or "") + m.group(4)).strip()}
    m = re.search(r"(타이머|알람)\S*\s*(\d{1,3})\s*(분|초|시간)\s*(만\s*)?(더|연장|늘려|추가)", t)
    if m:   # '타이머 10분 더': 돌고 있는 타이머를 늘림 (전에는 '더'라는 새 타이머를 만들었음)
        return {"op": "extend", "seconds": int(m.group(2)) * {"시간": 3600, "분": 60, "초": 1}[m.group(3)]}
    if re.search(r"(타이머|알람)\S*\s*(일시\s*정지|잠깐\s*멈춰|멈춰\s*놔|다시\s*시작|이어서)", t):
        return {"op": "pause_refuse"}
    if re.fullmatch(r"(에어컨|선풍기|히터|온풍기|보일러|전기장판|티비|tv|TV|가습기|제습기)\s*(꺼짐\s*)?(타이머|예약)\s*(좀\s*)?(맞춰\s*줘|맞춰줘|맞춰|해\s*줘|해줘|걸어\s*줘|걸어줘)?", t.strip()):
        return {"op": "device_timer_hint", "device": re.match(r"\S+", t.strip()).group(0)}   # '에어컨 타이머': 몇 분 뒤에 끌지 물음 (전에는 '어컨'이라는 타이머)
    ms = re.fullmatch(r"\s*(알람|모닝콜)\s*(을|를|좀)?\s*(\d{1,3})\s*분\s*(만\s*)?(더\s*)?(늦춰|미뤄|뒤로|늦게|당겨|앞당겨|일찍|앞으로)\S*\s*", t)
    if ms:   # '알람 30분 늦춰': 맞춰 둔 알람 하나를 그만큼 옮김 (전에는 몇 시냐고 물었음)
        n = int(ms.group(3))
        return {"op": "shift", "minutes": -n if re.match(r"(당겨|앞당겨|일찍|앞으로)", ms.group(6)) else n}
    if re.search(r"(꺼|끄|취소|지워|멈춰|그만|없애)", t) or re.search(r"(타이머|알람|알림)\s*(을|를|좀)?\s*(종료|중지|정지|끝내|해제)\S*\s*$", t):   # '타이머 종료' (전에는 '종료'라는 타이머를 맞추려 했음)
        if re.match(r"^\s*(주말|토요일|일요일|평일|월요일|화요일|수요일|목요일|금요일)\s*(에는|엔|은|는|에|만|마다)?\s*(알람|모닝콜)", t.strip()):
            return {"op": "day_cancel_hint"}   # '주말엔 알람 꺼': 요일만 빼고 끄기는 못 함 (전에는 '주말엔' 알람을 찾았음)
        m = re.search(r"(\d+)\s*번", t)
        lm = re.match(r"^(.{1,10}?)\s*(타이머|알람|알림)", t.strip())
        label = lm.group(1).strip() if lm else ""
        if re.fullmatch(r"(\d+\s*번|모든|모두|전부|다|그|이|방금|아까|방금\s*거|내일|오늘|맞춘|모닝)?\s*", label):
            label = ""
        day = "tomorrow" if re.match(r"^내일", t.strip()) else ("today" if re.match(r"^오늘", t.strip()) else "")
        return {"op": "cancel", "number": int(m.group(1)) if m else 0, "all": bool(re.search(r"(다|전부|모두|모든)", t)), "label": label, "day": day}
    if len(re.findall(r"타이머", t)) >= 2 or re.search(r"타이머\s*(두|세|네|\d+)\s*(개|번)", t):
        return {"op": "hint", "say": "타이머는 한 번에 하나씩 맞춰요. '1분 타이머', '2분 타이머'처럼 따로 말씀해 주세요. 아무것도 맞추지 않았어요."}   # '1분 타이머랑 2분 타이머' (전에는 3분 하나를 맞췄음)
    t = re.sub(r"(?<![가-힣])반\s*시간", "30분", t)   # '반 시간 타이머' = 30분
    mc_ = re.search(r"(?<![가-힣])(아니|아냐|아니야)\s*,?\s+(?=.*\d+\s*(시간|분|초))", t)
    if mc_ and _DUR.search(t[:mc_.start()]):
        t = re.sub(r"\d+\s*(시간|분|초)\s*", "", t[:mc_.start()]) + " " + t[mc_.end():]   # '5분 타이머 아니 10분': 고쳐 말한 뒤쪽만 (전에는 15분을 맞췄음)
    secs = 0
    for n, unit in _DUR.findall(t):
        secs += int(n) * {"시간": 3600, "분": 60, "초": 1}[unit]
    label = re.sub(r"(\d+\s*(시간|분|초)\s*(짜리|만|동안)?\s*(뒤|후)?\s*(에)?|타이머|알람|맞춰\S*|설정\S*|추가\S*|등록\S*|넣어\S*|잡아\S*|해\s*줘|켜\S*|깨워\S*|모닝콜|"
                   r"오전|오후|아침|저녁|밤|새벽|내일|오늘|모레|낼|(이번\s*주|다음\s*주|담주)\s*|[월화수목금토일]요일\s*(에|날)?|\d{1,2}\s*월\s*\d{1,2}\s*일\s*(에|날)?|"
                   r"\d{1,2}\s*시(?!간)\s*(\d{1,2}\s*분|반)?|에\s*$)", " ", t)   # '금요일 8시 알람': 요일·날짜는 이름이 아님 (전에는 '금요일'이라는 알람)
    label = re.sub(r"\s*에$", "", re.sub(r"\s+", " ", label).strip(" .,")).strip(" .,")
    if re.fullmatch(r"(으로|로|전|까지|에|쯤|정도|주말|평일|에는|엔|반|짜리|만|동안|다시|하나|한\s*개)?", label):
        label = ""   # '알람 7시로 맞춰줘'의 '로', '7시까지 깨워줘'의 '까지'는 이름이 아님   # 끝의 '에'만 (전에는 '에어컨'의 '에'까지 뺐음)
    if secs and re.search(r"(타이머|뒤|후)", t) and not re.search(r"\d{1,2}\s*시(?!간)", t):
        return {"op": "add", "seconds": secs, "label": label}
    return {"op": "add_at", "label": label, "text": t}


def mail_args(t: str) -> dict:
    if re.search(r"(지워|삭제|없애|휴지통|버려)", t) and not re.search(r"(첨부|일정|할\s*일)", t):
        return {"op": "delete_refuse"}
    if re.search(r"스팸\S*\s*(메일\s*)?(좀\s*)?(정리|치워|비워|처리|막아|차단)", t):
        return {"op": "notyet", "say": "스팸 정리는 하지 않아요 (메일을 지우거나 옮기지 않아요). 메일 프로그램의 스팸함에서 직접 해 주세요. 아무것도 바꾸지 않았어요."}   # 전에는 안 읽은 메일 목록
    if re.fullmatch(r"\s*(\S{1,12}?)\s*(한테|에게|께)\s*(메일|이메일)\s*(좀\s*)?(써|써\s*줘|써줘|보내|보내\s*줘|보내줘|하나)?\S*\s*", t) \
            and not re.search(r"(온|받은|왔)", t):
        return {"op": "send", "to": "", "text": t}   # '김팀장한테 메일': 보내기 (보내기 전에 늘 물음, 전에는 김팀장이 보낸 메일을 찾았음)
    mt = re.search(r"(\d+)\s*번\s*(메일|이메일)?\s*(을|를|좀)?\s*(영어로|한국어로|한글로|일본어로)?\s*(번역|해석)", t)
    if mt:   # '2번 메일 번역해': 그 메일을 읽고 번역 (전에는 안 읽은 메일 목록)
        return {"op": "read", "number": int(mt.group(1)), "translate": True}
    if re.search(r"(이|그|방금|아까)\s*(메일|이메일)\s*(을|를|좀)?\s*(영어로|한국어로|한글로|일본어로)?\s*(번역|해석)", t):
        return {"op": "read", "number": 0, "translate": True}
    if re.search(r"(답장|회신)\s*(안|못)\s*(한|했던|보낸)\s*(메일|이메일|거)|(답장|회신)\s*(을|를)?\s*안\s*(한|했던)", t):
        return {"op": "unanswered"}   # '답장 안 한 메일' (전에는 몇 번 메일에 답장할지 물었음)
    if re.search(r"(광고|홍보|스팸|뉴스레터|알림\s*메일)\S*\s*(메일|이메일)?\s*(은|는|을|를)?\s*(빼고|말고|제외하고|거르고)", t):
        return {"op": "no_promo"}   # '광고 메일 빼고 보여줘': 보내기 전용 주소·광고 표시 메일은 빼고 (지우지 않음)
    dm = re.search(r"(지난\s*주|저번\s*주|지난주|저번주)\s*(에)?\s*(온|받은|들어온|도착한)?\s*(메일|이메일)", t)
    if dm and not re.search(r"(안\s*읽은|읽지\s*않은)", t):   # '지난주 메일' (전에는 '지난주'라는 사람의 메일을 찾았음)
        return {"op": "day", "when": "lastweek"}
    if re.search(r"(이|그|방금|아까)\s*(메일|이메일)", t) and re.search(r"(누가|누구|보낸\s*사람|언제|몇\s*시|며칠|제목)", t) and not re.search(r"(답장|회신|보내\s*줘|첨부)", t):
        return {"op": "info", "number": 0}   # 방금 읽은 메일
    m = re.search(r"(\d+)\s*번\s*(메일|이메일)?", t)
    if m and re.search(r"요약", t):
        return {"op": "read", "number": int(m.group(1)), "summary": True}
    if m and re.search(r"첨부", t) and re.search(r"(뭐|뭔지|무슨|어떤|목록|이름|있어|있나|몇\s*개|보여|알려)", t) and not re.search(r"(저장|받아|내려\s*받|다운|열어)", t):
        return {"op": "attach_list", "number": int(m.group(1))}
    if m and re.search(r"(누가|누구|보낸\s*사람|언제|몇\s*시|며칠|제목\s*(이|은|뭐|알려))", t) and not re.search(r"(답장|회신|보내\s*줘|첨부)", t):
        return {"op": "info", "number": int(m.group(1))}
    if re.search(r"(몇\s*(개|통|건|개나|통이나)|얼마나\s*(왔|있|쌓))", t) and not re.search(r"(보낸\s*(메일|이메일)|첨부)", t):
        w = re.search(r"^(.+?)\s*(한테서|에게서|에서|으로부터|한테|이|가|님|씨)?\s*(온|보낸)\s*(메일|이메일)", t)
        who = re.sub(r"(님|씨)$", "", w.group(1).strip(" ,.")) if w else ""
        if who and re.fullmatch(r"(새로|새|안\s*읽은|읽지\s*않은|오늘|어제|최근|요즘|이번\s*주|지금까지)", who):
            who = ""
        today = bool(re.search(r"오늘", t))
        return {"op": "count", "name": who, "today": today and not who, "unread_only": not today and not who}
    if re.search(r"(중요|먼저|바로)", t) and re.search(r"(보낸\s*사람|사람)\s*(목록|누구|보여)", t):
        return {"op": "vip_list"}
    m = re.search(r"^(.+?)\s*(한테서|에게서|에서|으로부터|한테|이|가)?\s*(온\s*)?(메일|이메일)\s*(이\s*|가\s*)?(오면|들어오면|도착하면)\s*(바로|먼저|꼭)?\s*(알려|말해)", t)
    if m:
        return {"op": "vip_add", "name": m.group(1).strip(" ,.")}
    m = re.search(r"^(.+?)\s*(메일|이메일)\s*(알림|먼저\s*알리기|중요)\s*(에서)?\s*(빼|그만|꺼|지워|안\s*해)", t)
    if m:
        return {"op": "vip_remove", "name": m.group(1).strip(" ,.")}
    m = re.match(r"^(\S{1,12}?)\s*(이|가|님이|씨가|께서)\s*보낸\s*(메일|이메일)", t.strip())
    if m and not re.fullmatch(r"(내|제|나|저|우리|내가|제가)", m.group(1)):   # '김팀장이 보낸 메일 열어줘' (전에는 내가 보낸 메일함으로 갔음)
        return {"op": "from", "name": m.group(1), "read": bool(re.search(r"(읽어|열어|보여|뭐|내용|알려)", t)), "summary": bool(re.search(r"요약", t))}
    if re.search(r"(가장|제일)?\s*(최근|최신)\s*(에\s*온\s*)?(메일|이메일)\s*(좀\s*)?(읽어|열어|뭐|내용)", t) or re.search(r"(마지막으로|방금)\s*온\s*(메일|이메일)\s*(좀\s*)?(읽어|열어|뭐)", t):
        return {"op": "read_latest"}   # '가장 최근 메일 읽어줘' (전에는 목록만 보여 줌)
    if re.search(r"^(맨\s*)?마지막\s*(메일|이메일|거)\s*(좀\s*)?(읽어|열어)", t.strip()):
        return {"op": "read", "number": -1}   # 보여 드린 목록의 마지막 (전에는 '마지막'이라는 사람을 찾음)
    if re.search(r"(보낸\s*(메일|이메일|편지)|메일\S*\s*보낸\s*(거|것|기록|내역)|보낸\s*메일함|보낸편지함)", t) and not re.search(r"(답장|다시\s*보내|써\s*줘)", t) \
            and not re.search(r"(한테서|에게서|에서)\s*(온|보낸)", t):
        return {"op": "sent", "days": 1 if re.search(r"오늘", t) else (2 if re.search(r"어제", t) else 7)}
    if re.search(r"(별표|중요|깃발)\s*(한|된|표시한|표시된|단|친)\s*(메일|이메일|거)", t) and not re.search(r"\d+\s*번", t):
        return {"op": "flagged"}   # '별표한 메일 보여줘' (전에는 '별표한'이라는 사람 메일을 찾았음)
    if re.search(r"(별표|중요\s*(표시|메일로|로\s*표시)|깃발|스타)", t) and not re.search(r"(만\s*(보여|알려|읽어)|^\s*(별표|중요)\S*\s*(메일|이메일)\S*\s*(만|뭐|보여|있))", t):
        m = re.search(r"(\d+)\s*번", t)   # '2번 메일 별표 해줘': IMAP \Flagged (전에는 메일 목록만 보여 줬음)
        return {"op": "mark", "flag": "flagged", "on": not re.search(r"(빼|해제|풀어|없애|지워|취소)", t), "number": int(m.group(1)) if m else 0}
    if re.search(r"(보관|아카이브|archive|폴더로|편지함으로)\S*\s*(해|옮겨|넣어|이동)?", t, re.I) and re.search(r"(메일|\d+\s*번)", t) and not re.search(r"(보관한|보관된|보관함\s*(보여|열어|확인))", t):
        return {"op": "archive_refuse"}
    if re.search(r"(읽음|안\s*읽음|읽지\s*않음)\s*(으로|처리|표시|상태)", t):
        m = re.search(r"(\d+)\s*번", t)
        unseen = bool(re.search(r"(안\s*읽음|읽지\s*않음)", t))
        return {"op": "mark", "seen": not unseen, "number": int(m.group(1)) if m else 0,
                "all": bool(not m and re.search(r"(다|전부|모두|모든)", t))}
    if re.search(r"첨부", t) and re.search(r"(저장|받아|내려\s*받|다운)", t):
        m = re.search(r"(\d+)\s*번", t)
        f = re.search(r"([^\s'\"]+\.[A-Za-z0-9]{1,8})\s*(만|파일만)", t)
        return {"op": "attach_save", "number": int(m.group(1)) if m else 0, "only": f.group(1).strip() if f else ""}
    if re.search(r"(전달|포워드|forward)\s*(해|좀|해\s*줘|해줘|하고|해서)?", t, re.I) and not re.search(r"(일정|초대|파일\s*전달|링크)", t):
        return {"op": "notyet", "say": "메일 전달은 아직 못 해요 (첨부 파일과 앞의 메일까지 다른 사람에게 가는 일이라 만들지 않았어요). 메일 앱에서 전달해 주세요. 아무것도 보내지 않았어요."}
    if re.search(r"(답장|회신)", t):
        m = re.search(r"(\d+)\s*번", t)
        return {"op": "reply", "number": int(m.group(1)) if m else 0, "text": t}
    if re.search(r"(보내|전송|써\s*줘|작성)", t) or re.fullmatch(r"(새\s*)?메일\s*(쓰기|쓸래|쓸게|써)", t.strip()) \
            or re.search(r"(한테|에게|께)\s*(메일|이메일)\s*(을|를|좀)?\s*(써|쓰자|쓸래)(\s|$)", t):   # '김팀장한테 메일 써 회의 늦어요' (전에는 안 읽은 메일 보기)
        m = _ADDR.search(t)
        return {"op": "send", "to": m.group(0) if m else "", "text": t}
    m = re.search(r"(\d+)\s*번", t)
    if m and re.search(r"(읽어|열어|보여|내용|자세히)", t):
        return {"op": "read", "number": int(m.group(1))}
    if re.search(r"(방금|아까|그|이)\s*(메일|이메일)\s*(을|를)?\s*(좀\s*)?(다시\s*)?(요약|읽어|열어|보여|내용)", t):
        return {"op": "read", "number": 0, "summary": bool(re.search(r"요약", t))}   # '방금 메일 요약해줘': 방금 읽은 메일 (없으면 가장 최근 안 읽은 메일)
    if re.search(r"(첨부\s*(파일)?\s*(이|가)?\s*(있는|달린|붙은|온)|파일\s*(이|가)?\s*(첨부된|붙은|달린))\s*(메일|이메일)", t) and not re.search(r"(저장|받아|내려|다운)", t):
        return {"op": "attach"}
    m = re.match(r"^(.+?)\s*(한테서\s*온|에게서\s*온|에서\s*온|한테\s*온|에게\s*온|이\s*보낸|가\s*보낸)?\s*(메일|이메일)\s*(을|를|은|는)?\s*(좀\s*)?(읽어|열어|보여|뭐래|뭐라고\s*왔|내용|요약)", t.strip())
    if m and not re.search(r"(새|안\s*읽은|읽지\s*않은|오늘|어제|최근|중요한?|모든|전부|받은|보낸|이|그|방금|아까|\d+\s*번)$", m.group(1).strip()) \
            and not re.search(r"(오늘|어제|최근|이번\s*주)", m.group(1)):   # '김팀장 메일 읽어줘', '쿠팡 메일 뭐래'
        return {"op": "from", "name": re.sub(r"(님|씨)$", "", m.group(1).strip(" ,.")), "read": True, "summary": bool(re.search(r"요약", t))}
    if re.search(r"(찾아|검색)", t):
        q = _MAIL.sub("", t)
        q = re.sub(r"(에서|중에|관련|온|받은|찾아\S*|검색\S*|줘|좀)", " ", q)
        return {"op": "search", "query": re.sub(r"\s+", " ", q).strip(" .,")}
    m = re.search(r"^(.+?)\s*(이|가)?\s*(들어간|들어\s*있는|들어있는|관련된?|에\s*관한|얘기\s*있는)\s*(메일|이메일)", t)
    if m:
        return {"op": "search", "query": m.group(1).strip(" ,.'\"")}
    if re.search(r"(중요한?|별표|깃발|플래그)\s*(표시한|표시된|친|단|된|한)?\s*(메일|이메일)", t) and not re.search(r"(보낸\s*사람|알려\s*줘\s*$.*오면)", t):
        return {"op": "flagged"}
    m = re.match(r"^(.+?)\s*(한테서|에게서|에서|으로부터)\s*(온|보낸)\s*(메일|이메일)\s*(좀\s*)?(보여|알려|찾아|목록)?\S*\s*\??$", t.strip()) \
        or re.match(r"^(.+?)\s*(한테|에게)\s*(온)\s*(메일|이메일)\s*(좀\s*)?(보여|알려|찾아|목록)?\S*\s*\??$", t.strip())   # '엄마한테 온 메일' (전에는 안 읽은 메일 목록)
    if m and not re.search(r"^(오늘|어제|최근|요즘|이번\s*주)$", m.group(1).strip()):   # '쿠팡에서 온 메일'
        return {"op": "from", "name": re.sub(r"(님|씨)$", "", m.group(1).strip(" ,."))}
    m = re.search(r"(안\s*읽은|읽지\s*않은|새)\s*(메일|이메일)\s*(\d{1,2})\s*(개|통)\s*만", t)
    if m:   # '읽지 않은 메일 3개만'
        return {"op": "recent", "unread_only": True, "limit": max(1, min(30, int(m.group(3))))}
    m = re.search(r"(최근|요즘)\s*(메일|이메일)\s*(\d{1,2})\s*(개|통)", t)
    if m:
        return {"op": "recent", "unread_only": False, "limit": max(1, min(30, int(m.group(3))))}
    dm = re.search(r"(오늘|어제|그저께|그제|이번\s*주)\s*(에)?\s*(온|받은|들어온|도착한)?\s*(메일|이메일)", t)
    if dm and not re.search(r"(안\s*읽은|읽지\s*않은)", t):   # '어제 온 메일 보여줘': 그날 온 것 전부 (읽은 것도)
        w = dm.group(1).replace(" ", "")
        return {"op": "day", "when": {"오늘": "today", "어제": "yesterday", "그저께": "2days", "그제": "2days"}.get(w, "week")}
    m = re.search(r"^(.+?)\s*(한테서|에게서|에서|으로부터|한테|에게|이|가|님|씨)?\s*(온\s*|보낸\s*)?(메일|이메일)\s*(왔|있|온\s*거|없|와\s*있|들어왔)", t)
    if m:
        who = re.sub(r"(님|씨)$", "", m.group(1).strip(" ,."))
        if who and not re.search(r"^(새|안\s*읽은|읽지\s*않은|오늘|어제|최근|중요한?|모든|전부|다른|무슨|어떤|요즘|이번\s*주|급한)$", who):
            return {"op": "from", "name": who}
    m = re.fullmatch(r"(\S{1,12})\s*(님|씨)?\s*(메일|이메일)\s*[?？]?", t.strip())
    if m and not re.fullmatch(r"(새|안읽은|내|제|오늘|어제|최근|중요|중요한|모든|전부|다른|무슨|어떤|요즘|급한|받은|보낸|회사|개인|네이버|구글|지메일|다음|업무)", m.group(1)):
        return {"op": "from", "name": re.sub(r"(님|씨)$", "", m.group(1)) or m.group(1)}   # '쿠팡 메일' (전에는 안 읽은 메일 목록)
    return {"op": "recent", "unread_only": not re.search(r"(전부|다\s*보여|모든|최근)", t)}


_MOVE_TO = re.compile(r"((?:(?:오늘|내일|낼|모레|글피|다음\s*주|담주|이번\s*주)\s*)?(?:[월화수목금토일]요일\s*)?(?:\d{1,2}\s*월\s*)?(?:\d{1,2}\s*일\s*)?"
                      r"(?:오전|오후|아침|저녁|밤|새벽|낮)?\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분|\s*반)?"
                      r"|(?:오늘|내일|낼|모레|글피|다음\s*주\s*[월화수목금토일]요일|[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일))"
                      r"\s*(으로|로)\s*(옮겨|바꿔|변경|미뤄|당겨|옮기|이동)")


def move_args(t: str) -> dict | None:
    bm = re.fullmatch(r"\s*(.{0,12}?(회의|미팅|약속|예약|진료|치과|병원|수업|면접|상담|일정))\s*(을|를|은|는)?\s*((?:오늘|내일|모레|다음\s*주|[월화수목금토일]요일)?\s*(?:오전|오후|아침|저녁|밤)?\s*(?:\d{1,2}\s*시(?:\s*반|\s*\d{1,2}\s*분)?|[월화수목금토일]요일|내일|모레))\s*(으로|로)\s*", t)
    if bm:   # '3시 회의 4시로' (옮기라는 말 없이): 옮기기로 보고 늘 그렇듯 옮기기 전에 물음 (전에는 대화)
        return {"op": "move", "text": t.strip() + " 옮겨", "src": bm.group(1).strip(), "dst": bm.group(4).strip()}
    """'내일 치과 일정 4시로 옮겨줘' → 옮길 일정(앞부분)과 새 시각(뒷부분)."""
    t = re.sub(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])", r"\1시 \2분", t)   # '4:30으로 옮겨줘'
    t = re.sub(r"(\d{1,2}\s*시(?:\s*\d{1,2}\s*분|\s*반)?)\s*에\s*(하자|할게|하는\s*걸로|합시다)\S*\s*$", r"\1로 옮겨줘", t)   # '팀 회의 4시에 하자'
    t = re.sub(r"(다음\s*날|다음날|그\s*다음\s*날)\s*(으로|로)\s*(옮겨|미뤄|바꿔)", r"하루 미뤄", t)   # '다음 날로 옮겨줘'
    m = re.search(r"(하루|이틀|사흘|일주일|(\d{1,2})\s*일)\s*(만\s*)?(뒤로|늦게|미뤄|앞으로|일찍|앞당겨|당겨)\s*(미뤄|옮겨|당겨|바꿔|해)?\S*\s*$", t)
    if m and re.search(r"(일정|약속|스케줄|회의|미팅|진료|치과|병원|수업|면접|미용실|회식|모임)", t[:m.start()]):   # '치과 하루 미뤄줘'
        n = {"하루": 1, "이틀": 2, "사흘": 3, "일주일": 7}.get(m.group(1)) or int(m.group(2))
        return {"op": "move", "text": t, "src": t[:m.start()].strip(), "dst": "", "delta_min": (-1 if re.search(r"(앞으로|일찍|당겨)", m.group(4)) else 1) * n * 1440}
    m = re.search(r"(?:(\d{1,3}|한|두|세|네)\s*시간\s*(?:(\d{1,2})\s*분|(반))?|(\d{1,3})\s*분)\s*(만\s*)?(뒤로|늦게|늦춰|늦추|미뤄|앞으로|일찍|앞당겨|당겨)\s*(미뤄|옮겨|당겨|바꿔|해)?\S*\s*$", t)
    if m and re.search(r"(일정|약속|스케줄|회의|미팅|진료|치과|병원|수업|면접|미용실|회식|모임|상담|레슨|과외|식사)", t[:m.start()]):   # '치과 일정 1시간 30분 뒤로 미뤄줘' (전에는 30분만), '30분 늦춰줘'
        h = m.group(1)
        n = ((int(h) if h.isdigit() else {"한": 1, "두": 2, "세": 3, "네": 4}[h]) * 60 + (int(m.group(2)) if m.group(2) else 30 if m.group(3) else 0)) if h else int(m.group(4))
        return {"op": "move", "text": t, "src": t[:m.start()].strip(), "dst": "", "delta_min": -n if re.search(r"(앞으로|일찍|당겨)", m.group(6)) else n}
    m = _MOVE_TO.search(t)
    if not m or not re.search(r"(일정|약속|스케줄|회의|미팅|진료|치과|병원|수업|면접|미용실|회식|모임|상담|레슨|과외|식사)", t[:m.start()]):   # '치과 4시로 옮겨줘'
        return None
    return {"op": "move", "text": t, "src": t[:m.start()].strip(), "dst": m.group(1).strip()}


_FIND_STOP = r"(일정|약속|스케줄|예약|다음|첫|처음|마지막|오늘|내일|낼|모레|이번|이번\s*주|다음\s*주|주말|회의\s*끝|그거|그게|이거|뭐|생일|방송|택배)"


def find_word(t: str) -> str | None:
    """'치과 일정 언제야', '다음 치과 언제야', '팀 회의 언제 있어' -> 찾을 말 ('치과'). 아니면 None."""
    s = t.strip().rstrip("?.! ")
    m = re.match(r"^(?:다음(?!\s*(?:주|달))\s*|그\s*다음\s*)?(.+?)\s*(일정|약속|예약|스케줄)?\s*(?:은|는|이|가)?\s*(언제야|언제지|언제예요|언제에요|언제\s*있(어|지|나|더라)?|언제더라|며칠이야|며칠이지|몇\s*일이야|언제|며칠|"
                 r"몇\s*시야|몇\s*시지|몇\s*시였지|몇\s*시였어|몇\s*시더라|몇\s*시에\s*(해|있어|시작해|하지|봐)|몇\s*시|어디서\s*(해|하지|있어|봐)|어디야|어디지|어디였지|어디더라|어디서|언제였지|언제였어)$", s)
    if not m:
        return None
    word = re.sub(r"^((오늘|내일|낼|모레|글피|이번\s*주|다음\s*주|담주|이번\s*달|다음\s*달|[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일)\s*(에|에는)?\s*)+", "", m.group(1).strip()).strip()
    word = re.sub(r"(?:\s+의)?\s+(장소|위치|자리)$", "", word).strip()   # '회의 장소 어디야' -> '회의' (장소는 일정에 적힌 곳을 보여 줌)
    if not (m.group(2) or s.startswith("다음") or re.search(r"(회의|미팅|약속|진료|병원|치과|면접|수업|회식|송년회|신년회|모임|파티|결혼식|미용실|공연|콘서트|발표|세미나|강의)", word)):
        return None   # '생일 언제야' 같은 건 일정 찾기가 아님
    if not word or re.fullmatch(_FIND_STOP, word) or re.search(r"(끝나|시작|마감|추석|설날|크리스마스|성탄)", word) or len(word) > 15:
        return None
    return word


_CAL_AT = re.compile(r"^(?:(오늘|내일|낼|모레)\s*)?(오전|오후|아침|저녁|밤|낮|새벽)?\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분|\s*(반))?\s*(?:에|쯤|쯤에|에는|엔)?\s*"
                     r"(뭐|무슨\s*(일|일정|약속|회의)|일정|약속|회의|미팅|스케줄)\s*(이|가|은|는)?\s*(있|잡혀|알려|보여|뭐|돼)\S*\s*[?？]?$")


def calendar_args(t: str) -> dict:
    if re.fullmatch(r"(일정|약속|스케줄)\s*(을|를)?\s*(다|전부|모두)\s*(보여|알려)\S*", t.strip()):
        return {"op": "list", "text": "앞으로 일주일 일정"}   # '일정 다 보여줘': 오늘부터 7일 (이번 주로 하면 일요일엔 오늘만 나왔음)
    mv = move_args(t)
    if mv:
        return mv
    if re.search(r"(겹치|겹쳐|충돌|중복|시간\s*같은)", t):
        return {"op": "conflicts", "text": t}
    ma = _CAL_AT.match(t.strip())
    if ma and int(ma.group(3)) <= 24:   # '3시에 뭐 있어': 그 시각의 일정 (전에는 다음 3시가 든 날 일정을 다 보였음)
        return {"op": "at", "day": {"오늘": 0, "내일": 1, "낼": 1, "모레": 2}.get(ma.group(1) or "", 0), "part": ma.group(2) or "",
                "hour": int(ma.group(3)), "minute": 30 if ma.group(5) else int(ma.group(4) or 0), "text": t,
                **({"word": re.sub(r"^무슨\s*", "", ma.group(6))} if re.search(r"(회의|미팅)", ma.group(6)) else {})}   # '3시 회의 있어?': 회의가 든 것만
    if not re.search(r"(추가|잡아|넣어|등록|취소|지워|삭제|옮겨)", t):
        if re.search(r"(몇\s*시간|총\s*시간|시간\s*합|합쳐서|다\s*합하면)", t) and not re.search(r"(남았|걸려|뒤|후)", t):
            return {"op": "hours", "text": t}
        if re.search(r"(지금|현재)\s*(진행\s*중|하는\s*중|하고\s*있는)\S*\s*(일정|약속|회의|미팅)|지금\s*(무슨|어떤)\s*(일정|회의)", t):
            return {"op": "now", "text": t}
        if re.search(r"(남은|남아\s*있는|아직\s*안\s*한|이따가?|앞으로\s*있는)\s*(일정|약속|스케줄|회의)", t):
            return {"op": "list", "after_now": True, "text": t}
        m = re.search(r"^(?:다음|그\s*다음)?\s*(.+?)\s*(?:일정|약속)?\s*(?:까지|시작까지)\s*(?:얼마나|몇\s*(?:분|시간))\s*(?:남았|남아|있어|걸려)", t)
        if m and not re.fullmatch(r"(일정|약속|스케줄|퇴근|점심|저녁|방송|오늘|내일)", m.group(1).strip()):
            return {"op": "find", "word": m.group(1).strip(), "remain": True, "text": t}
        if re.search(r"(다음\s*(일정|약속|스케줄))\S*\s*까지\s*(얼마나|몇)", t):
            return {"op": "next", "text": t}
        m = re.search(r"(?:일정\s*(?:중에|중|에서)\s*)?(\S+?)\s*(?:일정)?\s*만\s*(보여|알려|골라)", t)
        if m and m.group(1) not in ("일정", "오늘", "내일", "이번", "주"):
            return {"op": "list", "word": m.group(1).strip(), "text": t}
        m = re.search(r"(\S+?)\s*(?:일정|약속)?\s*(몇\s*개|몇\s*번|몇\s*건|몇\s*개나|얼마나\s*있)", t)
        if m:
            w = m.group(1).strip()
            stop = re.fullmatch(r"(일정|약속|스케줄|주|달|오늘|내일|낼|모레|이번|다음|담주|이번주|다음주|이번달|다음달|\S*요일|\d+\s*일)", w)
            return {"op": "count", "word": "" if stop else w, "text": t}
        fw = find_word(t)
        if fw:
            return {"op": "find", "word": fw, "text": t}
        m = re.match(r"^(.{1,15}?)\s*(끝나고|끝나면|다음에|다음엔|후에|뒤에)\s*(는|엔|에는)?\s*(뭐|무슨\s*(일|일정|약속))\s*(있|해|하)", t)
        if m and not re.search(r"(밥|퇴근|운동|방송|\d+\s*(분|시간))", m.group(1)):   # '회의 끝나고 뭐 있어': 그 일정 바로 다음 일정
            return {"op": "find", "word": re.sub(r"\s*(이|가|은|는)$", "", m.group(1).strip()), "after": True, "text": t}
        if re.search(r"몇\s*시(에|까지)?\s*(일어나야|나가야|출발해야|준비해야)", t):
            return {"op": "first", "text": t}   # '내일 몇 시에 일어나야 돼': 그날 첫 일정
        if re.search(r"(첫|처음|맨\s*처음|제일\s*처음)\s*(번째\s*)?(일정|약속|스케줄|회의)", t):
            return {"op": "first", "text": t}
        if re.search(r"(마지막|맨\s*끝)\s*(일정|약속|스케줄|회의)|일정\S*\s*(끝나는|마치는)\s*(시간|때)|일정\S*\s*(언제|몇\s*시에?)\s*(끝나|끝|마쳐)|^(오늘|내일|낼|모레)\s*(은|는)?\s*몇\s*시에?\s*(끝나|끝)", t):
            return {"op": "last", "text": t}
    if re.search(r"(다음|가장\s*가까운|제일\s*빠른|곧\s*있는)\s*(일정|약속|스케줄)", t) and not re.search(r"다음\s*(주|달|날)", t) \
            and not re.search(r"(추가|잡아|넣어|등록|취소|지워|삭제)", t):
        return {"op": "next", "text": t}
    if re.search(r"(추가|잡아|넣어|등록|만들어|기록해|적어)", t):
        return {"op": "add", "text": t}
    if re.search(r"(취소|지워|삭제|빼\s*줘|없애)", t):
        return {"op": "delete", "text": t}
    return {"op": "list", "text": t}


_AT = re.compile(r"((?:오늘|내일|낼|모레)\s*)?((?:오전|오후|아침|저녁|밤|새벽|낮)\s*)?(\d{1,2})\s*시(?!간)(?:\s*(\d{1,2})\s*분|\s*(반))?\s*(?:에|쯤에?|쯤|정각에?|되면)?\s*")


def at_time(t: str, now=None):
    """'10시에', '밤 10시에', '내일 아침 7시 반에' -> (그 시각 timestamp, 시각 말을 뺀 나머지). 오전·오후를 안 말하면 지금부터 가장 가까운 때."""
    from datetime import datetime, timedelta

    t = re.sub(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])", r"\1시 \2분", t)   # '21:15에 거실 불 꺼줘' (전에는 시각을 못 보고 바로 껐음)
    m = _AT.search(t)
    if not m:
        return None
    now = now or datetime.now()
    roll7 = False
    day, part, h = (m.group(1) or "").strip(), (m.group(2) or "").strip(), int(m.group(3))
    mi = 30 if m.group(5) else int(m.group(4) or 0)
    if h > 24 or mi > 59:
        return None
    base = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days={"오늘": 0, "내일": 1, "낼": 1, "모레": 2}.get(day, 0))
    wd_ = re.search(r"(이번\s*주|다음\s*주|담주|다다음\s*주|이번|다음|오는)?\s*([월화수목금토일])요일\s*(?:에|날)?\s*", t[:m.start()] + " ")   # '이번 토요일'의 '이번'도 같이 뗌 (전에는 '이번 에어컨'이 됐음)
    md_ = re.search(r"(?:(\d{4})\s*년\s*)?(\d{1,2})\s*월\s*(\d{1,2})\s*일\s*(?:에|날)?\s*", t[:m.start()] + " ")
    if not day and (wd_ or md_):   # '금요일 8시에 불 꺼', '1월 3일 8시에': 그날 (전에는 날을 버리고 오늘 저녁으로 잡았음)
        today0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if md_:
            y = int(md_.group(1)) if md_.group(1) else now.year
            try:
                d0 = today0.replace(year=y, month=int(md_.group(2)), day=int(md_.group(3)))
            except ValueError:
                return None
            if not md_.group(1) and d0 < today0:
                d0 = d0.replace(year=y + 1)
            cut = md_
        else:
            wk = "월화수목금토일".index(wd_.group(2))
            ahead = (wk - now.weekday()) % 7
            pre = re.sub(r"\s+", "", wd_.group(1) or "")
            if pre in ("다음주", "담주") or (pre == "다음" and ahead == 0):   # '다음 월요일'(오늘이 월요일이면 다음 주)
                ahead = (wk - now.weekday()) + 7
            elif pre == "다다음주":
                ahead = (wk - now.weekday()) + 14
            roll7 = ahead == 0 and pre in ("", "오는")   # '수요일 10시에'를 수요일 11시에 말하면 다음 주 수요일 (전에는 지난 시각이라 다시 말해 달라고 했음)
            d0 = today0 + timedelta(days=ahead)
            cut = wd_
        base, day = d0, "날"
        t = t[:cut.start()] + " " + t[min(cut.end(), m.start()):]
        m = _AT.search(t)
        if not m:
            return None
    if part in ("오전", "아침", "새벽"):
        hours = [h % 12]
    elif part in ("오후", "저녁", "밤", "낮"):
        hours = [24 if (part == "밤" and h == 12) else (h if h >= 12 else h + 12)]
    elif h >= 13 or h == 0:
        hours = [h]
    else:
        hours = [h % 12, h % 12 + 12]   # '10시': 10시와 22시 중 지금부터 가까운 쪽
    cands = sorted(base + timedelta(hours=hh, minutes=mi) for hh in hours)
    if not day:
        cands += [c + timedelta(days=1) for c in cands]
    future = [c for c in cands if c > now]
    if not future and roll7:
        future = [c + timedelta(days=7) for c in cands if c + timedelta(days=7) > now]
    rest = re.sub(r"\s+", " ", (t[:m.start()] + " " + t[m.end():]).strip())
    return (future[0].timestamp() if future else 0.0), rest   # 0: 이미 지난 시각 (바로 하지 않고 다시 말해 달라고 함)


_DELAY = re.compile(r"(?:(\d{1,4})\s*시간\s*(?:(\d{1,4})\s*분\s*)?|(\d{1,4})\s*분\s*)(뒤|후|있다가|지나면|지나서)(\s*에(?=\s|$))?\s*")


def delay_minutes(m: re.Match) -> int:
    """_DELAY 맞춘 것 -> 분. '1시간 30분 뒤' 는 90 (전에는 30분만 셌음)."""
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0) + int(m.group(3) or 0)


_WSNAP = [("max", r"(최대화|크게\s*(해|키워|만들어|띄워)|전체\s*화면으로|꽉\s*차게)"), ("min", r"(최소화|내려\s*(줘|놔)|작업\s*표시줄로)"),
         ("restore", r"(원래\s*(크기|대로)|이전\s*크기)"),
         ("left", r"(왼쪽|좌측)\s*(반|절반|으로|에)"), ("right", r"(오른쪽|우측)\s*(반|절반|으로|에)"),
         ("top", r"(위쪽|위)\s*(반|절반)"), ("bottom", r"(아래쪽|아래)\s*(반|절반)")]


_KEYS = [  # (말, 키, 이름) — 앞 창에 누름 (자비스 채팅 창이면 안 누름)
    # 윈도우 돋보기: 켜기·확대 Win + '+', 축소 Win + '-', 끄기 Win + Esc (마이크로소프트 도움말)
    (r"(돋보기|화면\s*확대(경|기)?)\s*(를|을|좀)?\s*(꺼|끄|닫아|종료)|확대\s*(그만|끝|꺼)", "win+esc", "돋보기 끄기"),
    # 마이크로소프트 '윈도우 바로 가기 키': Win+Shift+왼쪽/오른쪽 = 창을 다른 모니터로, Win+N = 알림 센터, Alt+Tab = 창 전환
    (r"다른\s*창(으로)?(\s*(가|넘겨|바꿔|전환))?", "alt+tab", "창 전환"),
    (r"시작\s*메뉴(\s*(열어|띄워|켜))?", "win", "시작 메뉴"),
    (r"(돋보기\s*(를|을|좀)?\s*(켜|열어|실행|띄워)|화면\s*(좀\s*)?(확대|크게\s*(보여|키워))|돋보기\s*(더\s*)?(확대|크게))", "win+oem_plus", "돋보기 확대"),
    (r"(화면\s*(좀\s*)?(축소|작게\s*(보여|줄여))|돋보기\s*(좀\s*)?(축소|작게))", "win+oem_minus", "돋보기 축소"),
    # 브라우저 글자 크기: Ctrl + '+', Ctrl + '-', Ctrl + 0 (크롬 도움말)
    (r"(글자|글씨|페이지)\s*(크기\s*)?(를|을|좀)?\s*(원래대로|원래\s*크기|기본\s*크기)", "ctrl+0", "글자 원래 크기"),
    (r"(글자|글씨|페이지)\s*(크기\s*)?(를|을|좀)?\s*(더\s*)?(크게|키워|확대)|^(줌\s*인|zoom\s*in)\s*(해\s*줘|해줘|해)?$", "ctrl+oem_plus", "글자 크게"),
    (r"^(줌\s*아웃|zoom\s*out)\s*(해\s*줘|해줘|해)?$", "ctrl+oem_minus", "글자 작게"),   # '줌 인', '줌 아웃' (전에는 대화로 갔음)
    (r"^(다음\s*페이지|페이지\s*다운|page\s*down)\s*(로|으로)?\s*(넘겨|가|가\s*줘|넘겨\s*줘|넘겨줘|가줘)?$", "pagedown", "다음 페이지"),
    (r"^(이전\s*페이지|앞\s*페이지|페이지\s*업|page\s*up)\s*(로|으로)?\s*(넘겨|가|가\s*줘|넘겨\s*줘|넘겨줘|가줘)?$", "pageup", "이전 페이지"),
    (r"(글자|글씨|페이지)\s*(크기\s*)?(를|을|좀)?\s*(더\s*)?(작게|줄여|축소)", "ctrl+oem_minus", "글자 작게"),
    (r"(엔터|enter)\s*(키)?\s*(눌러|쳐|좀\s*쳐)", "enter", "엔터"), (r"(esc|이에스씨|이스케이프)\s*(키)?\s*(눌러|쳐)", "esc", "Esc"),
    (r"탭\s*키\s*(눌러|쳐)|^탭\s*(눌러|쳐)", "tab", "탭"), (r"(스페이스|스페이스\s*바)\s*(키)?\s*(눌러|쳐)", "space", "스페이스"),
    (r"(백스페이스|백\s*스페이스)\s*(키)?\s*(눌러|쳐)", "backspace", "백스페이스"),
    (r"^(화면\s*|페이지\s*|브라우저\s*)?뒤로\s*(가기|가\s*줘|가줘|가)", "alt+left", "뒤로 가기"),
    (r"^(화면\s*|페이지\s*|브라우저\s*)?앞으로\s*(가기|가\s*줘|가줘)", "alt+right", "앞으로 가기"),
    (r"^(페이지\s*|문서\s*|화면\s*)?맨\s*(위|처음)\s*(로|으로)", "ctrl+home", "맨 위로"), (r"^(페이지\s*|문서\s*|화면\s*)?맨\s*(아래|끝|밑)\s*(로|으로)", "ctrl+end", "맨 아래로"),
    (r"(페이지\s*다운|한\s*페이지\s*(내려|아래로))", "page_down", "한 페이지 아래"), (r"(페이지\s*업|한\s*페이지\s*(올려|위로))", "page_up", "한 페이지 위"),
    (r"(위|위쪽)\s*(화살표|방향키)\s*(눌러|쳐)?", "up", "위 화살표"), (r"(아래|아래쪽)\s*(화살표|방향키)\s*(눌러|쳐)?", "down", "아래 화살표"),
    (r"(왼쪽)\s*(화살표|방향키)\s*(눌러|쳐)?", "left", "왼쪽 화살표"), (r"(오른쪽)\s*(화살표|방향키)\s*(눌러|쳐)?", "right", "오른쪽 화살표"),
]


_KO_MOD = {"컨트롤": "ctrl", "ctrl": "ctrl", "알트": "alt", "alt": "alt", "시프트": "shift", "쉬프트": "shift", "shift": "shift", "윈도우": "win", "윈": "win", "win": "win"}
_KO_KEY = {"엔터": "enter", "탭": "tab", "스페이스": "space", "스페이스바": "space", "삭제": "delete", "딜리트": "delete", "del": "delete", "delete": "delete",
           "이에스씨": "esc", "esc": "esc", "백스페이스": "backspace", "홈": "home", "엔드": "end"}


def ko_hotkey(t: str) -> str | None:
    """'컨트롤 c 눌러줘', 'ctrl z', 'f5 키 눌러', '알트 f4 눌러', 'delete 눌러' -> 'ctrl+c', 'ctrl+z', 'f5', 'alt+f4', 'delete'. 아니면 None."""
    s = t.strip().rstrip(".! ").lower()
    mods = "|".join(sorted(map(re.escape, _KO_MOD), key=len, reverse=True))
    keys = "|".join(sorted(map(re.escape, _KO_KEY), key=len, reverse=True))
    m = re.fullmatch(rf"((?:(?:{mods})\s*\+?\s*)*)((?:{keys})|f\d{{1,2}}|[a-z0-9])\s*(키|버튼)?\s*(를|을|좀)?\s*(한\s*번\s*)?(눌러|쳐|눌러\s*줘|쳐\s*줘|눌러줘|쳐줘|눌러\s*주세요|쳐\s*주세요)?", s)
    if not m:
        return None
    mod_txt, key = m.group(1), m.group(2)
    pressed = m.group(6)
    mod_list = [_KO_MOD[w] for w in re.findall(mods, mod_txt)] if mod_txt else []
    if not mod_list and not pressed:   # 'f5', 'c' 만 말하면 키가 아님 ('ctrl z' 는 됨)
        return None
    if not mod_list and re.fullmatch(r"[a-z0-9]", key):   # 'a 눌러'는 글자 입력이라 여기서 안 받음
        return None
    if mod_list and mod_list[0] == "win" and not pressed and mod_txt.strip().startswith(("윈도우", "윈")):
        return None   # '윈도우 r' 처럼 누르란 말이 없으면 안 받음
    key = _KO_KEY.get(key, key)
    return "+".join(dict.fromkeys(mod_list + [key]))


def key_args(t: str) -> dict | None:
    """'엔터 쳐줘', 'esc 눌러줘', '뒤로 가기', '페이지 맨 위로'. 짧은 말만."""
    s = t.strip()
    if re.fullmatch(r"(마우스\s*)?(오른쪽|우)\s*(클릭|버튼)\s*(해\s*줘|눌러\S*)?|우클릭\s*(해\s*줘)?", s):
        return {"op": "click_here", "button": "right"}   # 마우스가 지금 있는 곳에서
    if re.fullmatch(r"(마우스\s*)?(더블\s*클릭|두\s*번\s*클릭)\s*(해\s*줘)?|(마우스\s*)?(왼쪽\s*)?클릭\s*(해\s*줘)?", s):
        return {"op": "click_here", "button": "double" if re.search(r"(더블|두\s*번)", s) else "left"}
    bare = {r"알트\s*탭": ("alt+tab", "창 전환"), r"alt\s*tab": ("alt+tab", "창 전환"), r"윈도우\s*키": ("win", "시작 메뉴"),
            r"확대(해|해\s*줘)?": ("ctrl+oem_plus", "확대"), r"축소(해|해\s*줘)?": ("ctrl+oem_minus", "축소"), r"원래\s*크기(로)?": ("ctrl+0", "원래 크기"),
            r"새\s*탭(\s*(열어|열어줘|띄워|띄워줘|만들어|만들어줘))?": ("ctrl+t", "새 탭"), r"(찾기|찾기\s*창)\s*(열어|열어줘|띄워|띄워줘)": ("ctrl+f", "찾기"),
            r"(인쇄|프린트)\s*(해|해줘|창\s*열어|창\s*열어줘)?": ("ctrl+p", "인쇄 창 열기"),
            r"(이거\s*|이\s*페이지\s*|이\s*문서\s*)?(pdf|피디에프)\s*(로|으로)\s*(저장|인쇄|뽑아|만들어)\S*": ("ctrl+p", "인쇄 창 열기 (프린터에서 'PDF로 저장'을 고르세요)"), r"(이전|전|아까)\s*창(으로)?": ("alt+tab", "창 전환"),
            r"(시계|시간)\s*(보여|보여줘|띄워|띄워줘)": ("__clock__", ""),
            r"(이\s*|지금\s*)?창\s*(을|를)?\s*(좀\s*)?(다른|옆|두\s*번째|2번|오른쪽)\s*모니터\s*(로|으로|에)\s*(옮겨|보내|넘겨)?\S*": ("win+shift+right", "창을 오른쪽 모니터로"),
            r"(이\s*|지금\s*)?창\s*(을|를)?\s*(좀\s*)?(왼쪽|첫\s*번째|1번)\s*모니터\s*(로|으로|에)\s*(옮겨|보내|넘겨)?\S*": ("win+shift+left", "창을 왼쪽 모니터로"),
            r"(윈도우\s*)?알림\s*(센터|창)\s*(좀\s*)?(열어|띄워|보여)?\S*": ("win+n", "알림 센터"),
            r"(부분|영역|일부)\s*(캡처|캡쳐|스크린\s*샷|스샷)\s*(해|해줘|해\s*줘|할래|좀)?|캡처\s*도구\s*(열어|열어줘|띄워|띄워줘)?": ("win+shift+s", "부분 캡처 (끌어서 고르면 클립보드에 담겨요)"),   # Microsoft 'Windows 바로 가기 키' 문서
            r"(크롬|엣지|웨일|브라우저)\s*(의)?\s*탭\s*(하나)?\s*(좀\s*)?(닫아|닫아줘|닫아\s*줘|꺼|꺼줘|꺼\s*줘)": ("ctrl+w", "탭 닫기"),
            r"일시\s*정지|멈춤": ("__media__", "")}
    for pat, (key, label) in bare.items():
        if re.fullmatch(pat, s.rstrip(".! ").lower()):
            if key in ("__media__", "__clock__"):
                return None
            br_ = re.match(r"(크롬|엣지|웨일)", s) if key == "ctrl+w" else None
            return {"op": "shortcut", "key": key, "label": label, "app": br_.group(1) if br_ else ""}   # '크롬 탭 닫아': 크롬 창을 앞으로 한 뒤 (전에는 크롬 전체를 닫으려 했음)
    bare = {"엔터": ("enter", "엔터"), "enter": ("enter", "엔터"), "esc": ("esc", "Esc"), "이에스씨": ("esc", "Esc"), "탭": ("tab", "탭"),
            "뒤로": ("alt+left", "뒤로 가기"), "앞으로": ("alt+right", "앞으로 가기"), "스페이스": ("space", "스페이스"), "백스페이스": ("backspace", "백스페이스")}
    k = s.rstrip(".! ").lower()
    if k in bare:   # '엔터', '뒤로' 처럼 키 이름만
        return {"op": "shortcut", "key": bare[k][0], "label": bare[k][1], "app": ""}
    if len(s) > 24 or re.search(r"(일정|메일|알림|파일|폴더|기억|창\s|채팅|읽어|알려|번역|찾아)", s):
        return None
    m = re.match(r"^((?P<app>\S+)\s*(에서|창에서)\s*)?(?P<rest>.+)$", s)
    app = (m.group("app") or "") if m else ""
    rest = m.group("rest") if m else s
    if app in ("화면", "여기", "페이지", "브라우저"):
        app, rest = "", s
    for pat, key, label in _KEYS:
        if re.search(pat, rest, re.I):
            return {"op": "shortcut", "key": key, "label": label, "app": app}
    return None


def fact_statement(t: str) -> tuple[str, str] | None:
    """'내 차는 소나타야', '아니 내 차는 소나타야', '내가 좋아하는 색은 파랑이야' -> (주제 '내 차', 말 '내 차는 소나타야'). 물음은 아님."""
    s = re.sub(r"^(아니|아냐|아니야)\s*[,.]?\s*", "", t.strip().rstrip(".!~ "))
    if "?" in t or len(s) > 50:
        return None
    m = re.match(r"^((?:내|제|나의|저의|우리)\s+\S.{0,14}|(?:내가|제가)\s+\S.{0,14}"
                 r"|(?:엄마|아빠|어머니|아버지|누나|언니|형|오빠|동생|남동생|여동생|할머니|할아버지|아내|남편|와이프|여친|남친|여자\s*친구|남자\s*친구)\s*\S.{0,10})"
                 r"\s*(은|는)\s+(.{1,30}?)\s*(이야|야|예요|에요|이에요|입니다|임|이거든|거든|이라고|라고)$", s) \
        or re.match(r"^((?:(?:내|제)\s+|(?:엄마|아빠|어머니|아버지|누나|언니|형|오빠|동생|아내|남편|와이프|여친|남친)\s*)\S{1,8}(?:\s\S{1,6})?)\s*(은|는)\s+(\d{1,2}\s*월\s*\d{1,2}\s*일|\d[\d\-가-힣 ]{2,15})()$", s)
    if not m or re.search(r"(뭐|뭘|어디|언제|누구|몇|어때|어떤|무슨)", m.group(3)):
        return None
    return m.group(1).strip(), s


def named_act_args(t: str) -> dict | None:
    """'검색창에 날씨 쳐줘', '확인 버튼 눌러줘': 화면에서 그 이름이 든 칸·단추 (번호 대신 이름)."""
    s = t.strip()
    if s.startswith("화면에서") or re.match(r"^\d{1,3}\s*번", s):   # '화면에서 ~'는 화면 조작, '2번 ~'은 번호로 하기
        return None
    m = re.match(r"^(\S{1,12}?)\s*(창|칸|입력\s*창|입력\s*칸|입력란)\s*(에|에다|에다가)\s*['\"“]?(.+?)['\"”]?\s*(이?라고\s*)?(써|쓰|쳐|치|입력|적어)\S*(\s*(엔터|enter))?$", s, re.I)
    if m and not re.search(r"(채팅|자비스|메일)", m.group(1)):
        text = re.sub(r"\s*(치고|쓰고|입력하고)$", "", m.group(4)).strip()
        return {"op": "type_named", "name": m.group(1).strip(), "text": text, "submit": bool(re.search(r"(엔터|enter)", s, re.I))}
    m = re.match(r"^(\S{1,12}(?:\s\S{1,12})?)\s*(버튼|단추|메뉴|링크|탭|아이콘)\s*(을|를|좀)?\s*(눌러|클릭)\S*$", s)
    if m and not re.search(r"(새|탭\s*닫|뒤로|앞으로)", m.group(1)) and not re.match(r"^\d", m.group(1)) \
            and not re.fullmatch(r"(컨트롤|알트|시프트|쉬프트|ctrl|alt|shift|윈도우|win)(\s*\+?\s*(컨트롤|알트|시프트|쉬프트|ctrl|alt|shift))*", m.group(1).strip(), re.I):
        return {"op": "click_named", "name": m.group(1).strip()}   # '시프트 탭 눌러'는 키 (단추 이름이 아님)
    return None


def number_act_args(t: str) -> dict | None:
    """'화면 봐줘'로 보여 준 번호로 바로 하기."""
    s = t.strip()
    m = re.match(r"^(\d{1,3})\s*번\s*부터\s*(\d{1,3})\s*번\s*까지\s*(다|전부|차례로|하나씩)?\s*(눌러|클릭)", s)
    if m and 0 < int(m.group(2)) - int(m.group(1)) < 10:
        return {"op": "click_many", "numbers": list(range(int(m.group(1)), int(m.group(2)) + 1))}
    if re.match(r"^\d{1,3}\s*번\s*(이랑|하고|과|와|,|그리고)\s*\d", s) and re.search(r"(눌러|클릭)", s) and not re.search(r"(메일|파일|알림|기억)", s):
        nums = [int(x) for x in re.findall(r"(\d{1,3})\s*번", s)]
        if 2 <= len(nums) <= 10:
            return {"op": "click_many", "numbers": nums}
    # 묻는 말은 읽기만 (전에는 '3번 칸에 뭐라고 써 있어'가 칸에 '뭐'를 썼음)
    if re.match(r"^(화면에서\s*)?\d{1,3}\s*번\s*(칸|입력\s*칸|단추|버튼)?\s*(에|에는|은|는|이|의)?\s*(뭐라고|뭐|무슨\s*(글|말|글자)|어떤\s*(글|말|글자)|글자)\s*(가|는|이)?\s*"
                r"(써|적혀|쓰여|있|들어|야|예요|에요|뭐)", s) and not re.search(r"(써\s*줘|입력해|쳐\s*줘|적어\s*줘)", s):
        return {"op": "read_text", "number": int(re.search(r"(\d{1,3})\s*번", s).group(1))}
    m = re.match(r"^(화면에서\s*)?(\d{1,3})\s*번\s*(칸|입력\s*칸)?\s*(을|를|의\s*글자를?|에\s*있는\s*글자를?)?\s*(비워|비우|싹\s*지워|지워|깨끗이)", s)
    if m:
        return {"op": "clear_field", "number": int(m.group(2))}
    m = re.match(r"^(화면에서\s*)?(\d{1,3})\s*번\s*(을|를)?\s*(누르고|눌러서|눌러\s*놓고|클릭하고|클릭해서)\s*(.+)$", s)
    if m:   # '3번 누르고 엔터', '2번 눌러서 저장'
        rest = m.group(5).strip()
        ka = key_args(rest) or shortcut_args(rest)
        if ka is None and re.fullmatch(r"(엔터|enter)\s*(쳐|눌러)?\S*", rest, re.I):
            ka = {"key": "enter", "label": "엔터"}
        if ka is not None and ka.get("key"):
            return {"op": "click_then", "number": int(m.group(2)), "key": ka["key"], "label": ka.get("label", ka["key"])}
    m = re.match(r"^(화면에서\s*)?(\d{1,3})\s*번\s*(칸|입력\s*칸)?\s*(에|에다|에다가)\s*[\"'“‘]?(.+?)[\"'”’]?\s*(이?라고\s*)?(써|쓰|입력|쳐|치)\S*\s*(엔터|enter)?", s, re.I)
    if m:
        text = re.sub(r"\s*(치고|쓰고|입력하고)$", "", m.group(5)).strip()
        submit = bool(m.group(8) or re.search(r"(엔터|enter)", s, re.I))
        return {"op": "type_into", "number": int(m.group(2)), "text": text, "submit": submit}
    m = re.match(r"^(화면에서\s*)?(\d{1,3})\s*번\s*(의|에\s*있는|에\s*쓰인)?\s*(글자|글씨|텍스트|이름|글)\s*(을|를|좀)?\s*(복사|클립보드)", s)
    if m:
        return {"op": "copy_text", "number": int(m.group(2))}
    m = re.match(r"^(화면에서\s*)?(\d{1,3})\s*번\s*(에|위에|위로|으로|쪽에|쪽으로)?\s*(마우스|커서|포인터)\s*(를|을)?\s*(올려|갖다\s*대|가져가|옮겨|대)", s)
    if m:
        return {"op": "hover", "number": int(m.group(2))}
    m = re.match(r"^(화면에서\s*)?(\d{1,3})\s*번\s*(?P<name>[^\s\d]{1,12}?)\s*(버튼|단추|메뉴|링크|아이콘|탭)?\s*(을|를)?\s*(눌러|클릭)\S*$", s)
    if m and m.group("name") and not re.fullmatch(r"(을|를|에|에서|두|오른쪽|우|오른|더블|칸|메일|이메일|파일|알림|기억|일정|글자|글씨)", m.group("name")):
        name = m.group("name")
        return {"op": "click", "number": int(m.group(2)), "name": "" if re.fullmatch(r"(버튼|단추|메뉴|링크|아이콘|탭)", name) else name}
    m = re.match(r"^(화면에서\s*)?(\d{1,3})\s*번\s*(을|를|에|에서)?\s*(두\s*번\s*(눌러|클릭)|더블\s*클릭|오른쪽\s*(으로\s*)?(클릭|눌러)|우\s*클릭|오른\s*클릭|눌러|클릭)", s)
    if m:
        how = m.group(4)
        op = "double_click" if re.search(r"(두\s*번|더블)", how) else ("right_click" if re.search(r"(오른|우\s*클)", how) else "click")
        return {"op": op, "number": int(m.group(2))}
    return None


def snap_args(t: str) -> dict | None:
    """'이 창 최대화해줘', '크롬 창 왼쪽 반으로', '메모장 창 최소화'. 창이라는 말이 있어야 함."""
    nm = re.fullmatch(r"(\S{1,12})\s*(을|를)?\s*(좀\s*)?(최소화|최대화)\s*(해|해줘|시켜|시켜줘)?", t.strip().rstrip(".! "))
    if nm and "창" not in t:   # '크롬 최소화해': 아는 프로그램 이름일 때만 (창이라는 말 없이)
        from jarvis.parts.control import APP_ALIASES

        if nm.group(1) in APP_ALIASES or nm.group(1).lower() in APP_ALIASES:
            return {"how": "min" if nm.group(4) == "최소화" else "max", "name": nm.group(1)}
    na = re.fullmatch(r"(\S{1,12})\s*(을|를)?\s*(좀\s*)?(왼쪽|좌측|오른쪽|우측)\s*(반|절반|으로|에)\S*(\s*(놔|붙여|보내|옮겨)\S*)?", t.strip().rstrip(".! "))
    if na and "창" not in t:   # '크롬 오른쪽 반': 아는 프로그램 이름일 때만 (전에는 대화)
        from jarvis.parts.control import APP_ALIASES

        if na.group(1) in APP_ALIASES or na.group(1).lower() in APP_ALIASES:
            return {"how": "left" if na.group(4) in ("왼쪽", "좌측") else "right", "name": na.group(1)}
    m = re.search(r"^(.*?)\s*창\s*(을|를|은|는)?\s*", t)
    if not m or "창" not in t or re.search(r"(채팅\s*창|입력\s*창|창문|(모든|모두|전부)\s*창)", t):
        return None
    if re.fullmatch(r"(이|지금|현재|앞에\s*있는|맨\s*앞|맨\s*앞에\s*있는|이\s*앞|지금\s*보는)?", m.group(1).strip()) \
            and re.search(r"창\s*(을|를|은|는)?\s*(좀\s*)?(닫아|꺼\s*줘|꺼|종료|끝내)", t):
        return {"how": "close", "name": ""}   # '이 창 닫아줘': 앞 창만 (이름을 말하면 프로그램 닫기 쪽으로)
    for how, pat in _WSNAP:
        if re.search(pat, t):
            name = m.group(1).strip()
            name = "" if re.fullmatch(r"(이|지금|현재|앞에\s*있는|맨\s*앞)?", name) else name
            return {"how": how, "name": name}
    return None


_UIWORD = r"(단추|버튼|메뉴|입력\s*칸|칸|아이콘|탭|링크|체크\s*박스|체크박스)"


def locate_args(t: str) -> dict | None:
    """'화면에서 저장 단추 어디 있어?', '로그인 버튼 어디야', '화면에서 설정 찾아줘'(누르라는 말이 없을 때)."""
    if re.search(r"(파일|폴더|문서|사진|메일|일정|약속|폰|휴대폰|열쇠|지갑)", t):
        return None
    ask_where = re.search(r"(어디\s*(에\s*)?(있어|있지|있니|있나|있어요|야|예요|지)|위치\s*(가|는)?\s*(어디|알려))", t)
    find = re.search(r"찾아\s*(줘|봐|줄래)", t) and t.startswith("화면에서") and re.search(_UIWORD, t) \
        and not re.search(r"(눌러|클릭|입력|쳐|열어|닫아|켜|꺼|해\s*줘|골라|선택)", t)
    if not (ask_where or find):
        return None
    if re.search(r"(스크롤|내려서|올려서|내리고|올리고|열고|열어서|들어가서|넘겨서|눌러서|클릭해서|켜고|켜서)", t):
        return None   # 찾기 전에 할 일이 있으면 보기만으로는 못 함 → 화면 조작
    if not (t.startswith("화면") or re.search(_UIWORD, t)):
        return None
    what = re.sub(r"^(화면|이\s*화면|지금\s*화면)\s*(에서|에)?\s*", "", t)
    what = re.sub(r"\s*(이|가|은|는|을|를)?\s*(어디\S*.*|위치\S*.*|찾아\S*.*)$", "", what)
    what = re.sub(r"\s*" + _UIWORD + r"\s*$", "", what).strip(" ?.,'\"")
    return {"name": what} if what else None


def home_undo_args(t: str) -> dict | None:
    """'방금 켠 거 다시 꺼줘', '방금 한 거 되돌려줘', '되돌려줘': 자비스가 방금 켜거나 끈 기기 하나만 반대로."""
    s = t.strip().rstrip(".!?~ ")
    if re.fullmatch(r"(그거\s*)?(다시\s*)?되돌려\s*(줘|줄래|주세요)?|방금\s*(거|그거)\s*(되돌려|취소)\S*", s):
        return {"op": "undo", "expect": ""}
    m = re.match(r"^(방금|아까|조금\s*전에)\s*(자비스가\s*|네가\s*)?(켠|끈|한|틀어\s*놓은|열어\s*놓은|잠근)\s*(?P<noun>.{0,20}?)\s*(을|를|은|는)?\s*(좀\s*)?"
                 r"(다시\s*(꺼|켜|열어|닫아)|되돌려|원래대로|취소)", s)
    if not m:
        return None
    did = m.group(3)
    expect = "on" if did.startswith(("켠", "틀어", "열어")) else ("off" if did in ("끈", "잠근") else "")
    noun = m.group("noun").strip()
    noun = "" if re.fullmatch(r"(거|것|기기|그거|그것|일)?", noun) else noun
    return {"op": "undo", "expect": expect, "device": noun}


def _drop_do(p: str, kinds) -> str:
    """'선풍기도', '거실 불도' -> '선풍기', '거실 불' (기기 종류 말 뒤의 '도'만)."""
    if p.endswith("도") and any(p[:-1].lower().endswith(w) for w in kinds):
        return p[:-1]
    return p


def split_devices(dev: str) -> list[str]:
    """'거실 불이랑 안방 불', '거실하고 안방 불' -> ['거실 불', '안방 불']. 하나면 [dev]."""
    from jarvis.parts.home import KIND_WORDS

    kinds = [w for ws in KIND_WORDS.values() for w in ws]
    dev = re.sub(r"\s*(둘|셋|세|두|네)?\s*(개|가지)?\s*(다|모두|전부)$", "", dev.strip()) or dev   # '에어컨 선풍기 둘 다'
    parts = [_drop_do(p.strip(" ,"), kinds) for p in re.split(r"(?<=\S)(?:이랑|랑|하고)\s+|\s*,\s*|\s+(?:그리고|및)\s+", dev) if p.strip(" ,")]   # '선풍기도'
    if len(parts) == 1:
        toks = parts[0].split()
        if len(toks) >= 2 and all(any(tk.lower().endswith(w) for w in kinds) for tk in toks):   # '에어컨 선풍기': 기기 이름만 나란히
            parts = toks
    if len(parts) < 2:
        return parts or [dev]
    last_kind = next((w for w in kinds if parts[-1].endswith(w)), "")
    return [p if any(w in p for w in kinds) or not last_kind else f"{p} {last_kind}" for p in parts]


_IF_STATE = re.compile(r"^(?P<dev>.+?)\s*(?:이|가)?\s*(?:지금\s*)?(?P<st>켜져|꺼져|열려|닫혀|잠겨)\s*(?:있|있으)\S*?(?:면|으면)\s*,?\s*(?P<rest>.+)$")


def is_light_word(t: str) -> bool:
    from jarvis.parts.home import KIND_WORDS as _KWL

    return any(w in t.lower() for w in _KWL["light"])


def home_args(t: str) -> dict | None:
    """'거실 불 꺼줘', '에어컨 24도로 맞춰', '스탠드 밝기 30%' 같은 말."""
    from jarvis.parts.home import KIND_WORDS

    low = t.lower()
    ua = home_undo_args(t)
    if ua is not None:
        return ua
    q_ = t.strip().rstrip("?？!. ")
    if re.fullmatch(r"(실내\s*|방\s*|집\s*)?온도\s*(좀\s*)?(\d{1,2}\s*도\s*)?(낮춰|올려|내려|높여|올려\s*줘|낮춰\s*줘|내려\s*줘|높여\s*줘|맞춰\S*)", q_):
        return {"op": "hint", "say": "어느 기기 온도를 바꿀까요? '에어컨 2도 낮춰', '보일러 25도'처럼 기기 이름을 같이 말씀해 주세요. 아무것도 바꾸지 않았어요."}   # 전에는 대화
    if re.fullmatch(r"(가습기|제습기)\s*(좀\s*)?(약하게|세게|강하게|약으로|강으로|중으로|세기\s*\S+|단계\s*\S+|\d\s*단)\S*", q_):
        return {"op": "hint", "say": "그 기기 세기는 아직 못 바꿔요. 켜고 끄기('가습기 꺼')는 할 수 있어요. 아무것도 바꾸지 않았어요."}   # 전에는 대화
    mw_ = re.fullmatch(r"(세탁기|건조기|식기\s*세척기|식세기|밥솥|전기밥솥)\s*(은|는|이|가)?\s*(다\s*)?(끝났어|끝났나|됐어|됐나|돌아가|돌고\s*있어|멈췄어|상태)\S*", q_)
    if mw_:   # '세탁기 끝났어?': 상태 보기만 (전에는 대화)
        return {"op": "state", "device": mw_.group(1)}
    sm_ = re.search(r"\s*(을|를|은|는|이|가)?\s*(켜|꺼|틀어|열어)\s*(놨|놓았|둔|뒀|두었)(었)?(나|지|니|어|던가)$", q_)
    if sm_ and q_[:sm_.start()].strip() and any(w in q_[:sm_.start()].lower() for ws in KIND_WORDS.values() for w in ws):   # '에어컨 켜 놨었나': 켜 두었는지 묻는 말 -> 상태 보기 (전에는 켰음)
        return {"op": "state", "device": q_[:sm_.start()].strip()}
    if re.match(r"(켜진|켜져\s*있는|꺼진|꺼져\s*있는)\s+\S", q_) and re.search(r"(뭐야|뭐|뭐뭐|있어|있나|어디|어디야|몇\s*개)$", q_):
        return {"op": "list", "on_only": q_.startswith("켜")}   # '켜진 에어컨 뭐야': 보기만 (전에는 켰음)
    if re.search(r"(낫나|나을까|할까|잘까|말까|볼까|끌까|켤까|었나|았나|어디$|전기세|얼마나\s*아껴|몇\s*시에\s*(꺼져|켜져|꺼지|켜지)|(꺼|켜)지나$)", q_):
        return None   # '불 끄는 게 낫나', '에어컨 켜고 잘까', '불 몇 시에 꺼져': 묻거나 망설이는 말은 하지 않음 (전에는 끄거나 켰음)
    hm_ = re.search(r"\s*(을|를|좀)?\s*(반만|절반만|반쯤)\s*(켜|밝게)", t)
    if hm_ and is_light_word(t) and not re.search(r"(화면|모니터|디스플레이|노트북)", t):   # '거실 불 반만 켜줘' (전에는 그냥 켰음)
        dev = t[:hm_.start()].strip(" ,.을를은는이가")
        if dev:
            return {"op": "act", "device": dev, "action": "brightness", "value": 50}
    fm = re.search(r"(\d{1,3})\s*(분|시간)\s*(동안|만|정도만?)\s*", t)
    if fm and not re.search(r"(뒤|후|있다가|지나면)", t):   # '거실 불 30분 동안 켜줘': 지금 켜고 30분 뒤에 끔
        rest = (t[:fm.start()] + " " + t[fm.end():]).strip()
        h = home_args(rest)
        if h is not None and h.get("op") == "act" and h.get("action") in ("on", "off"):
            return {**h, "for_min": int(fm.group(1)) * (60 if fm.group(2) == "시간" else 1)}
    t = re.sub(r"(^|\s)(지금|다시|빨리|얼른|당장|어서|바로)(?=\s)", " ", t).strip() or t   # '지금 선풍기 꺼', '선풍기 다시 켜줘'
    m = _IF_STATE.match(t.strip())
    if m:   # '에어컨 꺼져 있으면 켜줘': 상태를 먼저 보고 맞을 때만 (전에는 '꺼져'를 보고 끄라는 말로 알아들었음)
        rest = m.group("rest")
        if _HOME_OFF.search(rest):
            action = "off"
        elif _HOME_ON.search(rest):
            action = "on"
        else:
            return None
        st = {"켜져": "on", "꺼져": "off", "열려": "on", "닫혀": "off", "잠겨": "locked"}[m.group("st")]
        dev = m.group("dev").strip(" ,.은는이가")
        if dev and any(w in dev.lower() for ws in KIND_WORDS.values() for w in ws):
            return {"op": "act", "device": dev, "action": action, "value": None, "if_state": st}
    hm = re.search(r"(언제\s*(켰|껐|켜졌|꺼졌|켜진|꺼진|열었|닫았|열렸|닫혔|잠갔|잠겼|틀었|켠|끈)"
                   r"|몇\s*시간\s*(동안|이나|째)?\s*(켜져|꺼져|틀어져|열려|켜\s*놨|틀어\s*놨)"
                   r"|얼마나\s*(오래|오랫동안)?\s*(켜져|틀어져|열려|켜\s*놨|틀어\s*놨))", t)
    if hm:
        from jarvis.parts.home import KIND_WORDS as _KW

        dev = re.sub(r"\s*(은|는|이|가|을|를|좀|오늘|어제)?\s*$", "", t[:hm.start()].strip()).strip(" ,.")
        if dev and any(w in dev.lower() for ws in _KW.values() for w in ws):
            off_word = re.search(r"(껐|꺼졌|꺼진|닫았|닫혔|잠갔|잠겼|끈)", hm.group(0))
            return {"op": "history", "device": dev, "ask": "duration" if re.search(r"(몇\s*시간|얼마나)", hm.group(0)) else ("off" if off_word else "on")}
    if re.search(r"(켜진|켜져\s*있는|켜\s*있는|켜\s*놓은|켜\s*놨던|켜\s*둔)\s*(거|것|기기|게|건|애들)\S*\s*(뭐|뭐야|뭐\s*있|있어|목록|다\s*(알려|보여)|알려|보여)", t) \
            and not re.search(r"(프로그램|창|앱|탭|컴퓨터|pc|PC)", t):
        return {"op": "list", "on_only": True}   # '집에 켜진 거 뭐야', '지금 켜져 있는 기기 뭐 있어'
    if re.search(r"(기기|스마트홈|집\s*안)\s*(목록|상태|뭐|어때)", t):
        return {"op": "list"}
    mb_ = re.fullmatch(r"((거실|안방|큰방|작은방|부엌|주방|화장실|욕실|현관|침실|서재|베란다|아이방)\s*)?(불|조명|전등|스탠드|무드등|에어컨|선풍기|가습기|제습기|공기\s*청정기|보일러|히터|커튼|블라인드|창문|티비|tv|도어락|현관문)\s*(은|는|좀)?\s*\??", t.strip().rstrip(".!~ "), re.I)
    if mb_:   # '에어컨', '거실 불'만 말하면 상태만 봄 (켜거나 끄지 않음, 전에는 그냥 대화)
        return {"op": "state", "device": re.sub(r"\s*(은|는|좀)$", "", t.strip().rstrip(".!~? ")).strip()}
    ms_ = re.fullmatch(r"(.{1,12}?)\s*(은|는|이|가)?\s*(지금\s*)?(돌아가|작동\s*중|작동해|돌고\s*있어|무슨\s*모드|어떤\s*모드|모드\s*뭐|상태\s*어때|상태\s*뭐)\S*\s*\??", t.strip().rstrip(".!"))
    if ms_ and any(w in ms_.group(1).lower() for ws in KIND_WORDS.values() for w in ws):   # '선풍기 돌아가?', '에어컨 무슨 모드야': 상태만 봄
        return {"op": "state", "device": ms_.group(1).strip()}
    mt_ = re.fullmatch(r"(.{1,12}?)\s*(의\s*)?(온도|밝기|상태|모드)\s*(좀\s*)?(알려\s*줘|알려줘|보여\s*줘|보여줘|확인해\s*줘|확인해줘|말해\s*줘|말해줘)", t.strip().rstrip(".!? "))
    if mt_ and any(w in mt_.group(1).lower() for ws in KIND_WORDS.values() for w in ws):   # '에어컨 온도 알려줘': 상태만 봄 (전에는 그냥 대화)
        return {"op": "state", "device": mt_.group(1).strip()}
    if re.fullmatch(r"(집에\s*|지금\s*)?(켜진|켜져\s*있는)\s*(거|것|기기|기계|전자\s*제품)\s*(들)?\s*(을|를)?\s*(다|전부|모두|싹)\s*(꺼|꺼\s*줘|꺼줘|끄자|끄기)\S*", t.strip().rstrip(".! ")) \
            or re.fullmatch(r"(우리\s*)?집\s*(에|에\s*있는|안)?\s*(거|것|기기|기계|전자\s*제품)?\s*(들)?\s*(을|를)?\s*(다|전부|모두|싹)\s*(꺼|꺼\s*줘|꺼줘|끄자|끄기)\S*", t.strip().rstrip(".! ")) \
            or re.fullmatch(r"(집에\s*)?(다|전부|싹)\s*(끄고|꺼\s*놓고)\s*(자자|잘게|잔다|잘래|잘\s*거야|나갈게|나간다|간다)", t.strip().rstrip(".! ")):
        return {"op": "all_off"}   # '집에 켜진 거 다 꺼' (전에는 '집에 켜진 거'라는 프로그램을 닫으려 했음): 먼저 묻고 끔
    if re.search(r"(켜져|꺼져|열려|닫혀|잠겨|풀려)\s*(있|있어|있나|있니|있는지)|(잠겼|켜졌|꺼졌|열렸|닫혔|잠갔|껐|켰|닫았|열었)(어|나|니|지|는지)\s*\??$|몇\s*도|밝기\s*(몇|얼마)|상태|어때|\?$", t) \
            and not re.search(r"(줘|줄래|줄\s*수|주세요|주라|주실|주시겠|해라|하자|맞춰|바꿔|켜\s*봐|꺼\s*봐)", t):
        if not any(w in low for ws in KIND_WORDS.values() for w in ws) or re.search(r"(그래픽|gpu|cpu|씨피유|컴퓨터|pc|피시|램|메모리|디스크|노트북)", low):
            return None
        dev = re.sub(r"(\s*(지금|혹시|잘)?\s*((켜져|꺼져|열려|닫혀|잠겨|풀려)\s*(있\S*)?|(잠겼|켜졌|꺼졌|열렸|닫혔|잠갔|껐|켰|닫았|열었)\S*|몇\s*도\S*(\s*(돼|되어|맞춰져|맞춰|설정돼)\s*\S*)?|밝기\s*(몇|얼마)\S*|상태\S*|어때\S*))+\s*\??$", "", t).strip(" .,?")
        dev = re.sub(r"\s*(은|는|이|가|을|를)$", "", dev) if len(dev) > 2 else dev   # 끝 토씨만 ('가스'의 '가'는 그대로)
        return {"op": "state", "device": dev}
    if re.search(r"(화면|모니터|디스플레이)\s*(의)?\s*(밝기|좀\s*(밝게|어둡게)|밝게|어둡게)", t):
        return None   # 화면 밝기는 PC 쪽 (system brightness)
    bm = re.search(r"\s*(의)?\s*밝기\s*(을|를)?\s*(\d{1,3})\s*(%|퍼센트|프로)?\s*(만큼|정도)?\s*(더\s*)?(올려|높여|키워|내려|낮춰|줄여)", t)
    if bm and not re.search(r"(화면|모니터|디스플레이|노트북)", t):   # '거실 불 밝기 10% 올려줘': 10%만큼 (전에는 밝기를 10%로 맞췄음)
        dev = t[:bm.start()].strip(" ,.을를은는이가")
        n = min(100, int(bm.group(3)))
        if dev:
            return {"op": "act", "device": dev, "action": "brightness_step", "value": n if bm.group(7) in ("올려", "높여", "키워") else -n}
    xm = re.search(r"\s*(을|를|좀)?\s*(최대로|최대한|제일|가장|끝까지|최고로|최소로|최소한)\s*(밝게|어둡게)", t) or re.search(r"\s*(을|를|좀)?\s*(반만|절반만|반쯤)\s*(켜|밝게)", t)
    if xm and is_light_word(t) and not re.search(r"(화면|모니터|디스플레이|노트북)", t):   # '거실 불 최대로 밝게', '거실 불 반만 켜줘'
        dev = t[:xm.start()].strip(" ,.을를은는이가")
        val = 50 if re.search(r"(반만|절반만|반쯤)", xm.group(0)) else (1 if ("어둡게" in xm.group(0) or "최소" in xm.group(0)) else 100)
        if dev:
            return {"op": "act", "device": dev, "action": "brightness", "value": val}
    # 조금씩: '스탠드 밝기 올려줘', '거실 불 좀 어둡게', '에어컨 온도 올려줘' (숫자를 안 말했을 때)
    if not re.search(r"\d", t):
        step = None
        if re.search(r"(밝기\s*(좀\s*)?(올려|높여|키워|더)|더\s*밝게|좀\s*밝게|밝게\s*(해|해줘|줘|좀)?\s*$)", t):
            step = ("brightness_step", 20)
        elif re.search(r"(밝기\s*(좀\s*)?(내려|낮춰|줄여)|어둡게|덜\s*밝게)", t):
            step = ("brightness_step", -20)
        elif re.search(r"(온도\s*(좀\s*)?(올려|높여)|더\s*따뜻하게|좀\s*따뜻하게|덜\s*시원하게)", t):
            step = ("temp_step", 1)
        elif re.search(r"(온도\s*(좀\s*)?(내려|낮춰)|더\s*시원하게|좀\s*시원하게)", t):
            step = ("temp_step", -1)
        if step and not re.search(r"(화면|모니터|디스플레이|노트북)", t):
            dev = re.sub(r"\s*(의)?\s*(밝기|온도)?\s*(을|를|은|는|좀)?\s*(좀\s*)?(더\s*|덜\s*)?(올려|높여|키워|내려|낮춰|줄여|밝게|어둡게|따뜻하게|시원하게)\S*.*$", "", t).strip(" ,.")
            if dev:
                return {"op": "act", "device": dev, "action": step[0], "value": step[1]}
    from jarvis.parts.home import KIND_WORDS as _KW2

    is_light = any(w in low for w in _KW2["light"])
    if is_light and not re.search(r"(화면|모니터|노트북)", t):
        t = re.sub(r"\s*(의\s*)?(색깔?|색상|컬러)\s*(을|를)?\s*(?=(빨간|빨강|파란|파랑|초록|녹색|노란|노랑|보라|주황|분홍|핑크|하얀|흰|하양|따뜻한|따듯한|차가운|시원한))", " ", t)   # '불 색 파랑' (전에는 대화)
        t = re.sub(r"(빨강|파랑|노랑|하양|초록|녹색|보라|주황|분홍|핑크)\s*$", r"\1색", t)
        if re.fullmatch(r"(.{0,12}?)\s*(의\s*)?(색깔?|색상|컬러|불빛)\s*(을|를|좀)?\s*(바꿔|바꾸|변경)\S*\s*", t):   # '불 색 바꿔': 무슨 색인지 물음 (전에는 대화)
            return {"op": "hint", "say": "무슨 색으로 바꿀까요? '거실 불 파란색으로'나 '거실 불 따뜻한 색으로'처럼 말씀해 주세요. 아무것도 바꾸지 않았어요."}
        cm = re.search(r"(빨간|빨강|파란|파랑|초록|녹색|노란|노랑|보라|주황|분홍|핑크|하얀|흰|하양)\s*(색|빛)?\s*(으로|로|(?<=[색빛])(?=\s*(으로\s*)?(해\s*줘|해줘|바꿔\S*|켜\S*)?\s*$))", t)   # '거실 불 빨간색' ('로' 없이도)
        tm = re.search(r"(따뜻한|따듯한|전구|주광|차가운|시원한|밝은\s*흰)\s*(색|빛)\s*(으로|로|(?=\s*(으로\s*)?(해\s*줘|해줘|바꿔\S*)?\s*$))", t)   # '거실 불 따뜻한 색' (전에는 '로'가 있어야 했음)
        mx = re.search(r"\s*(을|를)?\s*(밝기\s*)?(최대|최고|제일\s*밝게|가장\s*밝게|최소|최저|제일\s*어둡게|가장\s*어둡게)\s*(로|으로)?\s*(해\s*줘|해줘|켜\S*|맞춰\S*)?\s*$", t)
        if mx and not cm and not tm:   # '거실 불 최대로' 100%, '거실 불 최소로' 1% (전에는 대화로 갔음)
            dev = t[:mx.start()].strip(" ,.을를은는이가")
            if dev:
                return {"op": "act", "device": dev, "action": "brightness", "value": 1 if re.search(r"(최소|최저|어둡게)", mx.group(3)) else 100}
        if cm or tm:   # '거실 불 빨간색으로', '안방 불 따뜻한 색으로' (홈어시스턴트 light.turn_on color_name / color_temp_kelvin)
            dev = t[:(cm or tm).start()].strip(" ,.을를은는이가")
            if tm:
                warm = tm.group(1) in ("따뜻한", "따듯한", "전구")
                return {"op": "act", "device": dev, "action": "color_temp", "value": 2700 if warm else 6500}
            name = {"빨간": "red", "빨강": "red", "파란": "blue", "파랑": "blue", "초록": "green", "녹색": "green", "노란": "yellow",
                    "노랑": "yellow", "보라": "purple", "주황": "orange", "분홍": "pink", "핑크": "pink", "하얀": "white", "흰": "white", "하양": "white"}[cm.group(1)]
            return {"op": "act", "device": dev, "action": "color", "value": name}
    if re.fullmatch(r"(지금\s*)?(집|집\s*안|실내|방|거실|안방)\s*(의\s*)?(온도|기온)\s*(는|가)?\s*(몇\s*도\S*|어때\S*|얼마\S*|알려\S*)?\s*\??", t.strip()):
        return {"op": "temps"}   # '집 안 온도': 에어컨·온도계가 알려 주는 실내 온도
    if re.search(r"(에어컨|냉난방기|히터|보일러)", low) and re.search(r"(바람|풍량|풍속)\s*(을|를|좀)?\s*(더\s*)?(세게|강하게|약하게|살살|올려|내려|높여|낮춰|자동)", t):
        return {"op": "hint", "say": "에어컨 바람 세기는 아직 못 바꿔요. 온도('에어컨 2도 낮춰')나 모드('에어컨 제습 모드')는 바꿀 수 있어요. 아무것도 바꾸지 않았어요."}
    mh = re.match(r"^(.{1,12}?)\s*(이|가|은|는)?\s*(너무|좀|넘|많이|엄청)?\s*(추워|춥다|춥네|추운데|더워|덥다|덥네|더운데)\S*\s*[.!?]*$", t.strip())
    if mh and re.search(r"(에어컨|냉난방기|히터|보일러|난방)", mh.group(1)):   # '에어컨 너무 추워': 말만 하고 바꾸지는 않음 (전에는 날씨로 갔음)
        up = mh.group(4).startswith("추") or mh.group(4).startswith("춥")
        dv = re.search(r"((거실|안방|방|침실)\s*)?(에어컨|냉난방기|히터|보일러|난방기?)", mh.group(1)).group(0)
        return {"op": "hint", "say": f"온도를 {'올릴' if up else '내릴'}까요? '{dv} 온도 {'올려' if up else '내려'}'라고 해 주세요. 아무것도 바꾸지 않았어요."}
    m = re.search(r"(바람\s*)?(을|를)?\s*(좀\s*)?(더\s*)?(세게|강하게|약하게|살살|세기\s*(올려|높여|내려|낮춰))\s*(해\s*줘|해줘|틀어\S*|해)?\s*$", t)
    if m and re.search(r"(선풍기|서큘레이터|공기\s*청정기)", low) and not re.search(r"(켜|꺼|끄)", t[:m.start()]):   # '선풍기 세게'
        dev = re.sub(r"\s*(바람|의|을|를|좀)?\s*$", "", t[:m.start()].strip()).strip(" ,.")
        return {"op": "act", "device": dev, "action": "speed_down" if re.search(r"(약하게|살살|내려|낮춰)", m.group(0)) else "speed_up", "value": None}
    if m and re.search(r"(에어컨|냉난방기|히터|난방기|보일러)", low) and not re.search(r"(켜|꺼|끄)", t[:m.start()]):   # '에어컨 세게': 바람 세기는 기기마다 달라 온도로
        return {"op": "hint", "say": f"에어컨 바람 세기는 기기마다 달라서 바꾸지 못해요. '에어컨 온도 {'내려' if not re.search(r'(약하게|살살|내려|낮춰)', m.group(0)) else '올려'}'처럼 온도로 말해 주세요. 아무것도 바꾸지 않았어요."}
    mp = re.fullmatch(r"\s*(.{0,12}?(선풍기|서큘레이터|공기\s*청정기|환풍기))\s*(의)?\s*(바람|풍량|세기|속도)?\s*(을|를)?\s*(\d{1,3})\s*(%|퍼센트|프로)?\s*(으로|로)?\s*(맞춰|해|바꿔)?\S*\s*", t)
    if mp and 1 <= int(mp.group(6)) <= 100 and (mp.group(4) or mp.group(7)):   # '선풍기 50%': fan.set_percentage (홈어시스턴트 문서, 0~100)
        return {"op": "act", "device": mp.group(1).strip(), "action": "fan_percent", "value": int(mp.group(6))}
    if re.fullmatch(r"\s*(.{0,12}?(선풍기|서큘레이터))\s*(을|를)?\s*(\d\s*단|미풍|약풍|강풍|중풍|터보)\s*(으로|로)?\s*(해|틀어|바꿔|맞춰)?\S*\s*", t):
        return {"op": "hint", "say": "선풍기 '몇 단'은 기기마다 단 수가 달라서 바로 맞추지 못해요. '선풍기 50%'나 '선풍기 세게/약하게'로 말씀해 주세요. 아무것도 바꾸지 않았어요."}
    m = re.search(r"^(.{0,12}?(선풍기|서큘레이터))\s*(의)?\s*(좌우\s*)?(회전|회전\s*기능|도리도리)\s*(을|를)?\s*(좀\s*)?(켜|시켜|해|돌려|멈춰|꺼|그만|중지|멈춰|정지)?\s*(줘|해\s*줘|해줘|줄래)?\s*[.!~]*$", t)
    if m:   # '선풍기 회전', '선풍기 회전 멈춰' (홈어시스턴트 fan.oscillate, oscillating true/false). 전에는 못 알아들었음
        return {"op": "act", "device": m.group(1).strip(), "action": "oscillate", "value": not bool(m.group(8) and re.match(r"(멈춰|꺼|그만|중지|정지)", m.group(8)))}
    m = re.search(r"^(.{0,12}?(불|조명|전등|스탠드|무드등))\s*(을|를)?\s*(절반|반)만\s*(켜\S*|밝게\S*)?\s*[.!~]*$", t)
    if m:   # '거실 불 반만': 밝기 50%
        return {"op": "act", "device": m.group(1).strip(), "action": "brightness", "value": 50}
    m = re.search(r"(소리|볼륨|음량)\s*(좀\s*)?(키워|올려|높여|크게|줄여|내려|낮춰|작게)\S*\s*$", t)
    if m and re.search(r"(스피커|티비|tv|텔레비전)", low):   # '거실 스피커 볼륨 올려': 집 기기 소리
        dev = re.sub(r"\s*(의|을|를)?\s*$", "", t[:m.start()].strip()).strip(" ,.")
        return {"op": "act", "device": dev, "action": "volume_up" if re.search(r"(키워|올려|높여|크게)", m.group(3)) else "volume_down", "value": None}
    if re.search(r"(아무도\s*없(을|으면)|집에\s*(아무도\s*)?없으면|나가면|외출하면|들어오면|집에\s*오면|도착하면|퇴근하면|출근하면|일어나면|잠들면|자면|씻고\s*나면)", t) and re.search(r"(켜|꺼|끄|열어|닫아|잠가)", t):
        return {"op": "presence"}   # 집에 누가 있는지 아는 기기가 없어서 못 함
    m = re.search(r"(냉방|난방|제습|송풍|자동)\s*(모드)?\s*(으로|로)?\s*(바꿔|돌려|해|틀어|켜|맞춰|변경)?\S*\s*$", t)
    if m and any(w in low for w in _KW2["climate"]) and not re.search(r"(\?|있어|있니|중이)", t[m.end() - 2:] + t[-2:]):
        dev = re.sub(r"\s*(을|를|은|는|좀)\s*$", "", t[:m.start()].strip()).strip(" ,.") or "에어컨"
        mode = {"냉방": "cool", "난방": "heat", "제습": "dry", "송풍": "fan_only", "자동": "auto"}[m.group(1)]
        return {"op": "act", "device": dev, "action": "hvac_mode", "value": mode}
    m = re.search(r"(\d{1,2})\s*도\s*(만\s*)?(더\s*)?(올려|높여|내려|낮춰)", t)
    if m and any(w in low for w in _KW2["climate"]):   # '에어컨 1도 올려': 지금 온도에서 1도 (전에는 1도로 맞췄음)
        dev = t[:m.start()].strip(" ,.을를은는이가")
        dev = re.sub(r"\s*(온도)\s*$", "", dev).strip() or dev
        n = int(m.group(1))
        return {"op": "act", "device": dev, "action": "temp_step", "value": n if m.group(4) in ("올려", "높여") else -n}
    m = re.search(r"(따뜻하게|따뜻한\s*(색|빛)으로|노랗게|주황빛으로|차갑게|차가운\s*(색|빛)으로|하얗게|흰\s*(색|빛)으로)\s*(해|바꿔|켜|맞춰)?\S*\s*$", t)
    if m and any(w in low for w in KIND_WORDS["light"]):   # '안방 불 따뜻하게': 색온도 (2700K / 6500K)
        dev = re.sub(r"\s*(을|를|좀)\s*$", "", t[:m.start()].strip()).strip(" ,.")
        warm = bool(re.search(r"(따뜻|노랗|주황)", m.group(1)))
        return {"op": "act", "device": dev, "action": "color_temp", "value": 2700 if warm else 6500}
    level = re.search(r"밝기\s*\d{1,3}\s*(%|퍼센트|프로)", t)
    if re.match(r"^(현관\s*)?문\s*(좀\s*)?(잠가|잠궈|잠가\s*줘|잠가\s*둬|잠궈\s*줘|잠가줘)", t.strip()):
        return {"op": "act", "device": "현관문" if "현관" in t else "도어락", "action": "off", "value": None}   # '문 잠가 둬': 도어락 잠그기
    if not any(w in low for ws in KIND_WORDS.values() for w in ws):
        return None   # '밝기 70%'처럼 기기 이름이 없으면 화면 밝기 (전에는 이름 없는 집 기기를 찾았음)
    m = re.search(r"(\d{1,3})\s*(%|퍼센트|프로)", t) or re.search(r"밝기\s*(\d{1,3})\s*(으로|로)?", t)
    if m and ("밝" in t or is_light):   # '거실 불 50%로', '거실 불 밝기 50으로'도 밝기
        action, value = "brightness", int(m.group(1))
    else:
        m = re.search(r"(?<![\d.])(\d{1,3}(?:\.\d)?)\s*도", t)   # '에어컨 100도'는 100도 (전에는 끝 두 자리 '00'만 읽어 0도라고 했음, 범위 밖이라 바꾸지 않음)
        if m and re.search(r"(에어컨|온도|난방|보일러|히터)", t):
            action, value = "temperature", float(m.group(1))
        elif _HOME_OFF.search(t):
            action, value = "off", None
        elif _HOME_ON.search(t):
            action, value = "on", None
        else:
            return None
    dev = re.sub(r"(\d{1,3}(?:\.\d)?)\s*(%|퍼센트|프로|도)\s*(로|으로)?", "", t)
    dev = re.sub(r"(밝기|온도)\s*(를|을)?(\s*\d{1,3}(?:\.\d)?\s*(로|으로)?(?=\s|$))?", "", dev)   # '불 밝기 30': 기기는 '불' (전에는 '불 30'을 찾았음)
    dev = _HOME_VERB.sub("", dev).strip(" .,을를")
    return {"op": "act", "device": dev, "action": action, "value": value}


_POS = ("잘했", "고마워", "고맙", "좋아", "맞아", "정확")
_NEG = ("틀렸", "아니야", "아니잖", "별로", "잘못", "다시 해")


def topic_of(text: str) -> str:
    ts = [t for t in tokens(text) if len(t) >= 2]
    return ts[0] if ts else ""


SHORTCUTS = [  # (말, 키, 이름) — 앞에 떠 있는 창에 누름
    (r"저장", "ctrl+s", "저장"), (r"(실행\s*취소|되돌리기)", "ctrl+z", "실행 취소"),
    (r"다시\s*실행", "ctrl+y", "다시 실행"), (r"((텍스트|글자|글)\s*)?(전체|모두|전부|다)\s*선택", "ctrl+a", "전체 선택"),
    (r"복사", "ctrl+c", "복사"), (r"붙여\s*넣기|붙여\s*넣어", "ctrl+v", "붙여넣기"), (r"잘라\s*내기|잘라\s*내", "ctrl+x", "잘라내기"),
    (r"새\s*탭", "ctrl+t", "새 탭"), (r"탭\s*닫(기|아)?", "ctrl+w", "탭 닫기"), (r"새로\s*고침", "f5", "새로 고침"),
    (r"찾기\s*창", "ctrl+f", "찾기 창"), (r"(페이지\s*(에서\s*)?)?찾기", "ctrl+f", "찾기 창"),   # 크롬 도움말: Ctrl+F 찾기
    (r"다시\s*하기|다시\s*실행|되돌리기\s*취소|redo", "ctrl+y", "다시 실행"),
    (r"(닫은\s*)?탭\s*(을|를)?\s*(다시|도로)\s*(열어|살려|띄워|복구)\S*", "ctrl+shift+t", "닫은 탭 다시 열기"),   # '탭 다시 열어' (전에는 '탭 다시' 프로그램을 열려 했음)
    (r"(크롬\s*|브라우저\s*|엣지\s*)?개발자\s*도구(\s*(열어|켜|띄워)\S*)?", "f12", "개발자 도구"),   # 크롬 도움말: F12
    (r"(페이지\s*)?(소스\s*(코드)?|html)\s*보기(\s*(열어|띄워)\S*)?", "ctrl+u", "페이지 소스 보기"),   # 크롬 도움말: Ctrl+U
    (r"(페이지|웹\s*페이지|이\s*페이지)\s*저장(\s*해\S*)?", "ctrl+s", "페이지 저장"),   # 크롬 도움말: Ctrl+S
    (r"(윈도우\s*)?음성\s*(입력|타이핑|받아\s*쓰기)(\s*(켜|열어|해)\S*)?", "win+h", "음성 입력"),   # Microsoft 단축키 문서: Win+H 음성 입력
    (r"(닫힌|방금\s*닫은|아까\s*닫은|닫았던)\s*탭(\s*(을|를))?(\s*(다시|도로))?(\s*(열어|살려|띄워|복구))?", "ctrl+shift+t", "닫은 탭 다시 열기"),   # 크롬 도움말: Ctrl+Shift+T
    (r"페이지\s*(아래|밑)\s*(로|으로)?", "page_down", "한 페이지 아래"), (r"페이지\s*위\s*(로|으로)?", "page_up", "한 페이지 위"),
    (r"(크롬\s*|브라우저\s*|엣지\s*)?새\s*창(\s*(열어|띄워))?", "ctrl+n", "새 창"),   # 크롬·엣지 도움말: Ctrl+N
    (r"(시크릿|인\s*프라이빗|비공개)\s*(창|모드)(\s*(열어|켜|띄워))?", "ctrl+shift+n", "시크릿 창"),   # 크롬 시크릿·엣지 InPrivate: Ctrl+Shift+N
    (r"(즐겨\s*찾기|북마크)\s*(에\s*)?(추가|등록|해)", "ctrl+d", "즐겨찾기 추가"),   # 크롬·엣지: Ctrl+D
    (r"다음\s*탭(으로)?", "ctrl+tab", "다음 탭"), (r"이전\s*탭(으로)?|앞\s*탭(으로)?", "ctrl+shift+tab", "이전 탭"),
    (r"주소\s*창(으로)?(\s*가)?", "ctrl+l", "주소창"),   # 크롬 도움말: Ctrl+L
    (r"(이모지|이모티콘)\s*(창|패널|입력)?(\s*(열어|띄워|보여))?", "win+oem_period", "이모지 창"),   # Microsoft 단축키: Windows 로고 키 + 마침표
    (r"(돋보기|화면\s*돋보기)(\s*(켜|열어|띄워))?", "win+oem_plus", "돋보기"),   # Microsoft 단축키: Windows 로고 키 + 더하기
    (r"(내레이터|화면\s*읽어\s*주는\s*기능)(\s*(켜|열어))?", "win+ctrl+enter", "내레이터"),   # Microsoft 단축키: Windows 로고 키 + Ctrl + Enter (다시 누르면 꺼짐)
    (r"클립\s*보드\s*(기록|목록|히스토리)(\s*(열어|띄워|보여))?", "win+v", "클립보드 기록"),   # Microsoft 단축키: Windows 로고 키 + V
    (r"(?=.*(내린|최소화|모든|전부|다시))(내린|최소화한|최소화된)?\s*(모든\s*|전부\s*)?창\s*(을|를)?\s*(다\s*)?(다시\s*)?(열어|띄워|올려|되돌려|복원)", "win+shift+m", "최소화한 창 되돌리기"),   # Microsoft 단축키: Win+Shift+M (최소화한 창 되돌리기)
    (r"(접근성|손쉬운\s*사용|고대비|화면\s*키보드|화상\s*키보드)(\s*(설정|열어|켜|보여))?", "win+u", "접근성 설정"),   # Microsoft 단축키: Win+U (설정의 접근성 화면)
    (r"(크롬\s*|브라우저\s*|엣지\s*)?(방문\s*기록|인터넷\s*기록)(\s*(을|를)?\s*(보여|열어|띄워))?", "ctrl+h", "방문 기록"),   # 크롬 도움말: Ctrl+H 새 탭에서 방문 기록 페이지
    (r"(크롬\s*|브라우저\s*|엣지\s*)?다운로드\s*(목록|페이지|기록|내역)(\s*(을|를)?\s*(보여|열어|띄워))?", "ctrl+j", "다운로드 목록"),   # 크롬 도움말: Ctrl+J 다운로드 페이지
    (r"(모든|모두|전부|다)\s*창\s*(을\s*)?(다\s*)?(최소화|내려)", "win+m", "모든 창 최소화"),   # Microsoft: Win+M
    (r"(북마크|즐겨\s*찾기)\s*(관리자|관리|목록)(\s*(열어|띄워|보여))?|북마크(\s*(열어|띄워|보여))?", "ctrl+shift+o", "북마크 관리자"),   # 크롬 도움말: Ctrl+Shift+O 북마크 관리자
    (r"(페이지\s*)?(확대|크게)", "ctrl+oem_plus", "페이지 확대"), (r"(페이지\s*)?(축소|작게)", "ctrl+oem_minus", "페이지 축소"),   # 크롬 도움말: Ctrl + '+', Ctrl + '-' ('크롬 확대해')
    (r"(작업\s*보기|열린\s*창\s*(다\s*)?보기|타임\s*라인)(\s*(열어|띄워|보여))?", "win+tab", "작업 보기"),   # Microsoft 단축키: Win+Tab 작업 보기
    (r"(가상\s*)?(데스크톱|데스크탑|바탕\s*화면)\s*(하나\s*)?(새로|더|추가)\s*(만들어|열어|추가)?|새\s*(가상\s*)?(데스크톱|데스크탑)(\s*(만들어|열어|추가))?", "win+ctrl+d", "새 가상 데스크톱"),   # Microsoft: Win+Ctrl+D
    (r"(다음|오른쪽)\s*(가상\s*)?(데스크톱|데스크탑)(으로|로)?(\s*(가|넘어가|전환|바꿔))?|(가상\s*)?(데스크톱|데스크탑)\s*(전환|바꿔|넘겨)", "win+ctrl+right", "오른쪽 가상 데스크톱"),   # Microsoft: Win+Ctrl+오른쪽
    (r"(이전|왼쪽|앞)\s*(가상\s*)?(데스크톱|데스크탑)(으로|로)?(\s*(가|넘어가|전환|바꿔))?", "win+ctrl+left", "왼쪽 가상 데스크톱"),   # Microsoft: Win+Ctrl+왼쪽
]
_SHORT_TAIL = r"\s*(줘|해|해\s*줘|해줘|해\s*주세요|눌러\s*줘|열어\s*줘|열어줘|해\s*봐|좀\s*해\s*줘)?\s*[.!]?$"


def shortcut_args(t: str) -> dict | None:
    """'저장해줘', '크롬에서 새 탭 열어줘'. 짧은 말만 (긴 말은 다른 뜻일 수 있어서)."""
    m = re.match(r"^((?P<app>\S+)\s*(에서|창에서)\s*)?(이거\s*|지금\s*)?(?P<what>.+?)" + _SHORT_TAIL, t.strip())
    m2 = re.match(r"^(크롬|엣지|웨일|메모장|파이어폭스)\s+(?P<what>새\s*탭|탭\s*닫기|다음\s*탭|이전\s*탭|(?:시크릿|인\s*프라이빗)\s*(?:창|모드)|북마크(?:\s*관리자)?|확대|축소|페이지\s*(?:확대|축소))" + r"(\s*(열어|켜|띄워|보여))?" + _SHORT_TAIL, t.strip())
    if m2:   # '크롬 새 탭'
        for pat, key, label in SHORTCUTS:
            if re.fullmatch(pat, m2.group("what").strip()):
                return {"op": "shortcut", "key": key, "label": label, "app": m2.group(1)}
    if not m or len(t) > 30:
        return None
    what = m.group("what").strip()
    if (m.group("app") or "") in ("화면", "여기", "거기", "브라우저에서"):   # '화면에서 저장 눌러줘'는 화면 보고 단추 누르기
        return None
    for pat, key, label in SHORTCUTS:
        if re.fullmatch(pat + r"(\s*(하기|키))?", what):
            return {"op": "shortcut", "key": key, "label": label, "app": (m.group("app") or "").strip()}
    return None


_NATIVE = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10, "열한": 11, "열두": 12}
_SINO_D = {"일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9}
_SINO = r"((?:이|삼|사|오|육|칠|팔|구)?십(?:일|이|삼|사|오|육|칠|팔|구)?|일|이|삼|사|오|육|칠|팔|구|백)"


def _sino(w: str) -> int:
    if w == "백":
        return 100
    if "십" in w:
        a, _, b = w.partition("십")
        return (_SINO_D.get(a, 1) if a else 1) * 10 + (_SINO_D.get(b, 0) if b else 0)
    return _SINO_D[w]


def korean_numbers(t: str) -> str:
    """'다섯 시', '한 시간 반', '삼십 분', '이십사 도', '볼륨 오십' -> 숫자. 시각·시간·분·초·도·퍼센트 앞이나 볼륨·밝기 뒤만 바꿈."""
    nat = "|".join(sorted(_NATIVE, key=len, reverse=True))
    end = r"(?=(에|반|쯤|까지|부터|정각|은|는|이|가|으로|로|만|동안|짜리|마다|뒤|후|\s|$|\d|[?.!]))"
    t = re.sub(rf"(?<![가-힣])({nat})\s*(시간|시){end}", lambda m: f"{_NATIVE[m.group(1)]}{m.group(2)}", t)
    t = re.sub(rf"(?<![가-힣]){_SINO}\s*(분|초)(?=\s*(뒤|후|동안|타이머|알람|만|짜리|마다|있다가|있다|이따|지나면|지나서|전에|전|간|$|[?.!])|(에|으로|로)\s)",
               lambda m: f"{_sino(m.group(1))}{m.group(2)}", t)
    if re.search(r"(에어컨|온도|난방|보일러|히터|기온|섭씨|화씨|냉방)", t):
        t = re.sub(rf"(?<![가-힣]){_SINO}\s*도(?=(로|으로|에|만|$|\s|[?.!]))", lambda m: f"{_sino(m.group(1))}도", t)
        t = re.sub(r"(?<![가-힣])(열|스물|스무|서른)\s*(하나|한|둘|두|셋|세|넷|네|다섯|여섯|일곱|여덟|아홉)?\s*도(?=(로|으로|에|만|$|\s|[?.!]))",
                   lambda m: f"{ {'열': 10, '스물': 20, '스무': 20, '서른': 30}[m.group(1)] + {'하나': 1, '한': 1, '둘': 2, '두': 2, '셋': 3, '세': 3, '넷': 4, '네': 4, '다섯': 5, '여섯': 6, '일곱': 7, '여덟': 8, '아홉': 9}.get(m.group(2) or '', 0)}도", t)   # '에어컨 스물다섯 도' (전에는 못 알아들었음)
    t = re.sub(rf"(?<![가-힣]){_SINO}\s*(퍼센트|프로)", lambda m: f"{_sino(m.group(1))}{m.group(2)}", t)
    t = re.sub(rf"((?:볼륨|밝기|소리|음량)\s*(?:을|를)?\s*){_SINO}(?=\s*(으로|로|에|$|퍼센트|프로|%))", lambda m: f"{m.group(1)}{_sino(m.group(2))}", t)
    t = re.sub(r"(\d+)\s*시간\s*반", r"\1시간 30분", t)   # '한 시간 반' -> '1시간 30분'
    t = re.sub(r"(?<![가-힣])정오", "낮 12시", t)
    t = re.sub(r"(?<![가-힣])자정", "0시", t)
    return t


_EN_THING = {"light": "불", "lights": "불", "the light": "불", "the lights": "불", "ac": "에어컨", "air conditioner": "에어컨", "aircon": "에어컨",
             "fan": "선풍기", "tv": "티비", "chrome": "크롬", "notepad": "메모장", "calculator": "계산기", "music": "음악", "youtube": "유튜브"}


def _english(t: str) -> str:
    """자주 쓰는 영어 명령만 한국어로 ('turn on the light', 'open chrome', 'what time is it'). 언어 부품 없이도 되게."""
    s = t.strip().lower().rstrip(".!? ")
    if not re.fullmatch(r"[a-z0-9 ,'\-]+", s):
        return t
    m = re.fullmatch(r"(?:please\s+)?turn\s+(on|off)\s+(?:the\s+)?(.+?)(?:\s+please)?", s) or re.fullmatch(r"(?:please\s+)?turn\s+(?:the\s+)?(.+?)\s+(on|off)", s)
    if m:
        on_off, thing = (m.group(1), m.group(2)) if m.group(1) in ("on", "off") else (m.group(2), m.group(1))
        thing = _EN_THING.get(thing, thing)
        rm = re.fullmatch(r"(?:the\s+)?(living\s*room|bedroom|kitchen|bathroom|hallway|office|study)\s+(.+)", thing)
        if rm:   # 'turn on the living room light' -> '거실 불 켜줘' (전에는 화면 조작으로 갔음)
            thing = {"living room": "거실", "livingroom": "거실", "bedroom": "안방", "kitchen": "부엌", "bathroom": "화장실", "hallway": "현관",
                     "office": "서재", "study": "서재"}[re.sub(r"\s+", " ", rm.group(1))] + " " + _EN_THING.get(rm.group(2), rm.group(2))
        if re.search(r"[a-z]", thing):
            return t
        return f"{thing} {'켜줘' if on_off == 'on' else '꺼줘'}"
    m = re.fullmatch(r"(?:please\s+)?(open|launch|start|close)\s+(?:the\s+)?(.+)", s)
    if m and m.group(2) in _EN_THING:
        return f"{_EN_THING[m.group(2)]} {'닫아줘' if m.group(1) == 'close' else '열어줘'}"
    if re.fullmatch(r"what(?:'s| is)?\s+(?:the\s+)?time(?:\s+is\s+it)?(?:\s+now)?|what time is it", s):
        return "지금 몇 시야"
    m = re.fullmatch(r"set\s+(?:a\s+)?timer\s+(?:for\s+)?(\d{1,3})\s*(minutes?|mins?|seconds?|secs?|hours?)", s)
    if m:
        return f"{m.group(1)}{'분' if m.group(2).startswith('m') else '초' if m.group(2).startswith('s') else '시간'} 타이머"
    if re.fullmatch(r"(?:what's\s+the\s+|how's\s+the\s+|what\s+is\s+the\s+)?weather(?:\s+today)?(?:\s+like)?", s):
        return "오늘 날씨"
    if re.fullmatch(r"(?:what's\s+the\s+|how's\s+the\s+|what\s+is\s+the\s+)?weather\s+(?:for\s+)?tomorrow(?:\s+like)?", s):
        return "내일 날씨"
    simple = {"volume up": "볼륨 키워줘", "turn up the volume": "볼륨 키워줘", "louder": "볼륨 키워줘",
              "volume down": "볼륨 줄여줘", "turn down the volume": "볼륨 줄여줘", "quieter": "볼륨 줄여줘",
              "mute": "음소거해줘", "unmute": "음소거 풀어줘", "screenshot": "캡처해줘", "take a screenshot": "캡처해줘",
              "lock the screen": "화면 잠가줘", "lock screen": "화면 잠가줘", "lock my pc": "화면 잠가줘", "lock the pc": "화면 잠가줘",
              "shutdown": "컴퓨터 꺼줘", "shut down": "컴퓨터 꺼줘", "shut down the pc": "컴퓨터 꺼줘", "shut down my pc": "컴퓨터 꺼줘",
              "restart": "컴퓨터 재시작해줘", "restart the pc": "컴퓨터 재시작해줘", "reboot": "컴퓨터 재시작해줘",
              "start stream": "방송 켜줘", "start the stream": "방송 켜줘", "go live": "방송 켜줘", "stop stream": "방송 꺼줘", "stop the stream": "방송 꺼줘",
              "end stream": "방송 꺼줘", "end the stream": "방송 꺼줘", "start recording": "녹화 시작해줘", "stop recording": "녹화 멈춰줘",
              "light off": "불 꺼줘", "lights off": "불 꺼줘", "light on": "불 켜줘", "lights on": "불 켜줘",
              "next song": "다음 곡", "next track": "다음 곡", "pause": "일시정지", "play": "재생"}   # 방송 켜고 끄기는 한국어로 말했을 때처럼 먼저 물음
    if s in simple:   # 'shutdown' 같은 것도 그대로 먼저 물음 (한국어로 말했을 때와 같음)
        return simple[s]
    return t


_STREAM_SUBJ = r"(방송|녹화|스트림|스트리밍|송출|뱅온|라이브)"


def stream_when(t: str) -> bool:
    """'방송 끝나면 …', '방송 종료 5분 전에 …', '방송 끝나고 10분 뒤에 …': 방송이 언제 끝날지 몰라 그때 할 일은 못 함 (방송을 켜거나 끄지 않음)."""
    if re.search(r"\d{1,2}\s*시(?!간)|\d{1,2}:\d{2}", t):
        return False
    return bool(re.search(_STREAM_SUBJ + r"\s*(을|를|이|가)?\s*(종료|끝|끄|꺼지|켜|켜지|시작|마치|마무리)\S*?\s*(\d+\s*(분|시간)\s*)?(전에?|직전|후에?|뒤에?|면|때)(?=\s|$)", t)
                or re.search(_STREAM_SUBJ + r"\s*(이|가)?\s*(끝나|종료되|꺼지|켜지|시작되|마치)고\s", t))


_LEAVE = r"(?:나\s*)?(?:이제\s*)?(?:잘게요?|잘래|잔다|자러\s*갈게요?|나갈게요?|나간다|나갈래|출근할게요?|외출할게요?|씻을게요?)\s*[.!~]*\s*$"


def drop_leave(t: str) -> str:
    """'불 끄고 잘게' -> '불 꺼', '불 꺼 나 잘게' -> '불 꺼' (자러·나가는 말은 할 일이 아님. 전에는 '불 끄고 잘게'라는 기기를 찾았음)."""
    if re.search(r"(메모(?!장)|기억|적어|써\s*줘|보내|문자|카톡|메일|디스코드|채팅|공지|라고|알려|말해|['\"“”‘’]|\?)", t) \
            or re.search(r"((^|\s)안\s|않|말아|지\s*마|해도\s*(돼|되|된)|어도\s*(돼|되|된)|아도\s*(돼|되|된)|면\s*안)", t):
        return t   # '메모해줘 불 끄고 잘게': 적을 말은 그대로. '안 … 해도 돼' 같은 부정·허락 말도 그대로 (뒤에서 하지 않음)
    t = re.sub(r"^\s*(\S{1,8}(\s\S{1,8})?\s*)?(보면서|하면서|보게|하게|볼\s*거니까|볼\s*거라|할\s*거니까|할\s*거라|자게|잘\s*거니까|잘\s*거라|(?:하는\s*)?중이니까|(?:하는\s*)?중이라서|(?:하는\s*)?중이라)\s+(?=\S.*(꺼|켜|닫아|열어|잠가|줄여|낮춰|올려|맞춰|어둡게|밝게))", "", t)   # '영화 보게 불 꺼줘' -> '불 꺼줘'
    t = re.sub(r"(꺼|켜|닫아|열어|잠가|줄여|낮춰|올려|키워|맞춰|틀어|멈춰|해\s*줘|줘|타이머|알람|알려\s*줘)(요)?(\s+(제발|빨리|지금|얼른|자비스|좀|당장|바로|ㅋ+|ㅎ+|ㅠ+|ㅜ+|부탁해(요)?|고마워(요)?))*\s*[.!~]*$", r"\1", t)   # '불 꺼 제발', '에어컨 켜 빨리': 뒤에 붙은 말은 뺌 (전에는 '불 꺼 제발'이라는 기기를 찾았음)
    t = re.sub(r"^\s*([^\s,]{1,10}\s){0,2}?[^\s,]{0,8}?(으니까|니까|라서|이라서|(피곤|심심|답답|우울|불안|깜깜|캄캄|해야\s?)해서|(늦|많|밝|길)어서|(많|좋|싫|작|낮|높)아서|워서|파서|졸려서|져서)\s*,?\s+(?=\S.*(꺼|켜|닫아|열어|잠가|줄여|낮춰|올려|키워|맞춰|틀어|멈춰|해\s*줘|해줘|줘|타이머|알람|해)\S*\s*[.!~]*$)", "", t)   # '더우니까 에어컨 켜', '잘 거니까 불 꺼': 앞의 이유는 뺌 (전에는 '더우니까 에어컨'이라는 기기를 찾았음)
    t = re.sub(r"(끄|켜|잠그|닫|열)고\s*,?\s*" + _LEAVE, lambda m: {"끄": "꺼", "켜": "켜", "잠그": "잠가", "닫": "닫아", "열": "열어"}[m.group(1)], t)
    return re.sub(r"(꺼|켜|잠가|닫아|열어)(\s*줘)?\s*,?\s+" + _LEAVE, r"\1\2", t)


def _casual(t: str) -> str:
    """줄임말·말끝 바꾸기 ('크롬 꺼주셈', '오늘 머해', '볼륨업'). 따옴표나 쓰기 말이 있으면 손대지 않음 (쓸 글이 바뀌지 않게)."""
    t = _english(t)
    t = re.sub(r"\s*[!~.]*[?？][!?？~.]*\s*$", "?", t)   # '불 꺼야 하나?!!' 는 묻는 말 (전에는 끝이 '!!'라 묻는 말로 못 보고 불을 껐음)
    if re.fullmatch(r"\s*(라면|컵라면|짜파게티|계란|달걀|파스타|스파게티|국수|면|빨래|찜|고구마|감자|만두)\s*(삶기|끓이기|익히기|데우기)?\s*\d{1,3}\s*분\s*(만\s*)?(재\s*줘|재줘|맞춰\s*줘|맞춰줘|맞춰)?\s*[.!]?\s*", t):
        t = re.sub(r"\s*(만\s*)?(재\s*줘|재줘|맞춰\s*줘|맞춰줘|맞춰)?\s*[.!]?\s*$", "", t) + " 타이머"   # '컵라면 3분': 3분 타이머 (전에는 그냥 대화)
    for _ in range(2):   # '좀 자비스 캡처해줘'처럼 겹쳐도
        t = re.sub(r"^\s*(헤이|hey|Hey|오케이|ok|OK)\s*,?\s*(?=(자비스|jarvis|Jarvis|JARVIS))", "", t)   # '헤이 자비스 불 꺼'
        t = re.sub(r"^\s*(야|저기요?|음+|아+|어+|있잖아요?|근데|그런데|그럼|그러면|그리고|아\s*맞다|맞다|혹시)\s*[,.~!…]*\s+(?=\S)", "", t)   # '야 불 꺼', '저기 에어컨 켜지 마': 부르는 말·군말은 늘 뺌 (전에는 시키는 말 끝일 때만 빼서 '저기 에어컨 켜지 마 제발'이 에어컨을 켰음)
        t = re.sub(r"^\s*그(?=\s+(거실|안방|침실|부엌|주방|불|조명|전등|에어컨|선풍기|히터|보일러|티비|tv|TV|볼륨|소리|음악|크롬|메모장|지금|날씨|\d+\s*분))\s+", "", t)   # '그 거실 불 켜줘' ('그 약속 30분 앞당겨줘'의 '그'는 그대로)
        t = re.sub(r"^\s*(자비스|jarvis|Jarvis|JARVIS)\s*(야|아)?\s*[,!~]?\s+(?=\S)(?!(꺼|끄|종료|설정|업데이트|버전|재시작|다시\s*시작|재부팅|리셋|껐다|켜|닫|창|로그|기록|목소리|말투|이름|폴더|파일|위치|소리|표시|아이콘|화면(?!에서|에|을|를)|구석|모습|얼굴)\S*)", "", t)
        # '자비스 캡처해줘'에서 부르는 말 '자비스'는 뺌 (전에는 '자비스'가 붙으면 못 알아들음). '자비스 꺼', '자비스 설정 열어'처럼 자비스 자신을 말하면 그대로
        t = re.sub(r"^\s*좀\s+(?!(있다|이따|이따가|있으면)\S*)(?=\S)", "", t)   # '좀 캡처해줘' ('좀 있다가'는 그대로)
    t = re.sub(r"\s+(부탁해요?|부탁할게요?|부탁합니다|부탁드려요|부탁드립니다|plz|please)\s*[.!~]*\s*$", "", t)   # '캡처해줘 부탁해'
    _q = "?" if re.search(r"[?？]\s*$", t) else ""
    _s2 = re.sub(r"(?<=\S)(\s+(제발|빨리|얼른|자비스|당장|바로|진짜|정말|진심|알았지|부탁이야|ㅋ+|ㅎ+|ㅠ+|ㅜ+|부탁해요?|고마워요?))+\s*[.!~?？]*$", "", t)
    if _q and not _s2.rstrip().endswith("?"):
        _s2 = _s2.rstrip() + "?"   # '방송 꺼도 돼 진짜?': 묻는 말은 그대로 묻는 말
    _s2 = re.sub(r"\s*[?？]{2,}\s*$", "?", _s2)
    if not re.search(r"(메모(?!장)|기억|적어|써\s*줘|쓰고|보내|문자|카톡|메일|디스코드|채팅|공지|라고|말해|['\"“”‘’])", t) \
            or re.search(r"(까|까요|나|니|돼|되나|될까|도\s*돼|야\s*하나|어떡해|어떡하지|좋겠\S*|싶\S*|려고\s*했\S*|지\s*마\S*|말자|말까|[?？]"
                         r"|래|라던데|라더라|라는데|자고\s*했\S*|재|놨\S*|뒀\S*|겠지|겠죠|려나|을걸|ㄹ걸|야지|야겠\S*)\s*$", _s2):
        t = _s2   # 적을 말·보낼 말에서는 '제발' 같은 말도 내용이라 그대로 두되, 묻는 말·하지 말라는 말이면 뺌 ('메일 보내도 돼 ㅋㅋ'는 묻는 말)   # '불 끄지 마 제발': 뒤 군말은 늘 뺌 (전에는 '끄지 마' 뒤에 '제발'이 붙으면 하지 말라는 말을 못 알아듣고 불을 껐음)
    t = drop_leave(t)
    t = re.sub(r"((?:거실|안방|침실|작은방|큰방|서재|아이방)?\s*(?:커튼|블라인드|셔터|롤\s*스크린))\s*(을|를|좀)?\s*(좀\s*)?(쳐|치|내려|가려)(\s*줘|줘|\s*주세요)?\s*[.!~]*$", r"\1 닫아\5", t)   # '커튼 쳐줘'·'블라인드 내려' = 닫기 (전에는 못 알아들었음)
    t = re.sub(r"((?:거실|안방|침실|작은방|큰방|서재|아이방)?\s*(?:커튼|블라인드|셔터|롤\s*스크린))\s*(을|를|좀)?\s*(좀\s*)?(걷어|젖혀)(\s*줘|줘|\s*주세요)?\s*[.!~]*$", r"\1 열어\5", t)   # '커튼 걷어줘' = 열기
    t = re.sub(r"((?:로봇\s*)?청소기)\s*(를|을|좀)?\s*(좀\s*)?((충전기|충전\s*스테이션|충전대|집|제자리|베이스|도크)\s*(로|으로|에)\s*(돌려\s*)?(보내|돌아가|복귀|가)\S*|(복귀|귀환)\S*)\s*[.!~]*$", r"\1 꺼", t)   # '청소기 충전기로 보내' = 멈추고 충전기로 (홈어시스턴트 vacuum.return_to_base)
    if re.search(r"['\"“”‘’]|(써|적어|입력해|쳐)\s*(줘|주세요)?\s*$", t):
        if not re.search(r"['\"“”‘’]", t):
            t = re.sub(r"(써|적어|입력해|쳐)\s*(주세요|줄래요?|줘요)\s*$", r"\1줘", t)   # '메모장에 장보기 목록 적어 주세요'
        return t
    t = korean_numbers(t)
    t = re.sub(r"^\s*(잠깐만?|잠시만?|일단|우선|빨리|얼른|금방)\s+(?=\S.*(꺼|켜|닫아|열어|틀어|줄여|낮춰|올려|키워|멈춰|잠가)\S*\s*$)(?!.*(후|뒤|있다|이따))", "", t)   # '잠깐 불 꺼줘' -> '불 꺼줘' (전에는 '잠깐 불'이라는 기기를 찾았음)
    t = re.sub(r"(?<=\S)\s+(좀|당장|빨리|얼른|바로|어서)\s+(?=(다\s+)?(꺼|켜|닫아|열어|재부팅|다시\s*시작|껐다\s*켜|잠가|잠금|지워|취소|틀어|멈춰)\S*\s*$)", " ", t)   # '컴퓨터 좀 꺼줘', 'pc 당장 꺼' (전에는 '컴퓨터 좀'이라는 프로그램을 찾았음)
    t = re.sub(r"(현관문|현관\s*문|도어\s*락|도어락|대문)\s*(의)?\s*((좀|당장|빨리|얼른|바로)\s*)?잠금\s*(을|를)?\s*(좀\s*)?(풀어|해제해|해제)", r"\1 열어", t)   # '현관문 잠금 풀어' = 열기 (먼저 물음, 전에는 못 알아들었음)
    t = re.sub(r"(\d+\s*(?:초|분|시간))\s*(?:있다|이따|이따가|좀\s*있다가?)(?=\s)", r"\1 있다가", t)   # '10분 있다 빨래 알려줘', '30분 있다 불 꺼줘' (전에는 '있다'를 못 알아들었음)
    t = re.sub(r"(거실|안방|큰방|작은방|방|부엌|주방|화장실|욕실|현관|침실|서재|베란다|드레스룸|아이방)\s*등(?=\s*(을|를|도|좀)?\s*(켜|꺼|끄|좀|밝|어둡|$))", r"\1 불", t)   # '거실 등 켜줘', '안방등 꺼' -> 불
    t = re.sub(r"(아|어|해|여|워|와|봐|켜|꺼|가|러|려|쳐|내|게|꿔|춰|뤄|겨|줘)\s*(주세요|줄래요?|줄\s*수\s*있(어요|어|나요|니|을까요?)?|주실\s*수\s*있(어요|나요)?|주실래요?|주시겠어요|주시겠습니까|줘요|주라|줘)\s*[?？]?\s*$",
               r"\1줘", t)   # '크롬 열어줄래요?', '찾아 줘' -> '열어줘', '찾아줘'
    t = re.sub(r"(주셈|줘염|주세염|줘용|주라)\s*$", "줘", t)
    t = re.sub(r"(아|어|해|여|워|와|켜|꺼|쳐|꿔|춰|줘)\s*줄\s*(거야|거지|거예요|거죠|거니)\s*[?？]\s*$", r"\1줘", t)   # '불 꺼 줄 거야?': 해 달라는 말 (전에는 '불 꺼 줄 거야'라는 기기 상태를 봤음)
    if not re.search(r"(뭐|무슨|어떤|몇|언제|누구|왜|어때)", t) or re.search(r"(머|뭐)\s*해요\s*[?？]?$", t):
        t = re.sub(r"(?<=[가-힣])해요\s*[.!]?\s*$", "해", t)   # '확대해요', '인쇄해요' -> '확대해' (묻는 말은 그대로)
    t = re.sub(r"(어디서|어디에서)\s*해요\s*[?？]?\s*$", r"\1 해", t)
    t = re.sub(r"(켜|꺼|열어|닫아|틀어|보여|알려|찾아|맞춰)\s*(죠|쥬|조)\s*$", r"\1줘", t)   # '카톡 켜죠'
    t = re.sub(r"(에어켠|에어콘|에어컨디셔너)", "에어컨", t)
    t = re.sub(r"(?<![가-힣])(낼\s*모레|내일\s*모레)", "모레", t)   # '낼모레'는 모레 (전에는 내일로 셌음)
    t = re.sub(r"(유투브|유튭|유트브|유투비)", "유튜브", t)
    t = re.sub(r"(불|조명|전등|스탠드)\s*(좀\s*)?키(워|어|라|자)?\s*(줘|주세요)?\s*$", r"\1 켜줘", t)   # '거실 불 키워': 불 켜기 (볼륨 키워와 다름)
    t = re.sub(r"(불|조명)\s*다\s*(꺼|켜)", r"\1 다 \2", t)   # '불다꺼줘'
    if re.search(r"(불|에어컨|선풍기|조명|플러그)", t) and " " not in t.strip():   # '안방불끄고거실불켜': 띄어쓰기 없는 두 명령
        t = re.sub(r"(끄|켜|꺼)고(?=\S)", r"\1고 ", t)
    t = re.sub(r"블루\s*라이트(\s*차단)?", "야간 모드", t)
    if re.search(r"(불|조명|전등|스탠드|무드등)", t):
        t = re.sub(r"은은하게", "어둡게", t)   # '안방 불 은은하게' (전에는 대화로 갔음)   # 화면 색 (집 '라이트' 조명이 아님)
    t = re.sub(r"^(거기서|여기서|거기에서)\s+(?=\S+\s*(열어|들어가|켜|검색|찾아))", "", t)
    t = re.sub(r"(^|\s)머\s*(해|야|하지|있어|있지|했어|할까)", lambda m: f"{m.group(1)}뭐 {m.group(2)}", t)
    t = re.sub(r"(?<!\d)(\d{1,2})\s*시\s*(\d{1,2})\s*분\s*전(에)?(?=\s*(까지\s*)?(\S*\s*)?(알람|깨워|모닝콜|알려|불러))",
               lambda m: ("오전 " if int(m.group(1)) == 7 and not re.search(r"(오전|오후|아침|저녁|밤|새벽|낮)\s*$", m.string[:m.start()]) else "") + (lambda tot: f"{(tot // 60 - 1) % 12 + 1}시 {tot % 60}분{m.group(3) or ''}" if tot % 60 else f"{(tot // 60 - 1) % 12 + 1}시{m.group(3) or ''}")((int(m.group(1)) % 12 or 12) * 60 - int(m.group(2))) if 0 < int(m.group(2)) < 60 else m.group(0), t)   # '7시 10분 전에 깨워줘' = 6시 50분 (전에는 7시 10분에 맞췄음)
    t = re.sub(r"(에어\s*플레인|에어플레인|airplane)\s*모드", "비행기 모드", t, flags=re.I)
    if re.search(r"(에어컨|에어콘|보일러|난방|히터|냉방)", t):
        t = re.sub(r"(온도)\s*(를|을)?\s*(\d{1,2}(?:\.\d)?)(?![\d.]|\s*(도|%|퍼센트|분|시|초|번))", r"\1 \3도", t)   # '에어컨 온도 24' = 24도 (전에는 그냥 대화)
    t = re.sub(r"^\s*((?:어제|오늘|최근|이번\s*주|그저께|아까)\s*(?:저장한|받은|다운\s*받은|내려\s*받은|찍은|만든)\s*(?:사진|이미지|그림|pdf|PDF|파일|문서|영상|동영상))\s*(?:좀)?\s*[?]?\s*$", r"\1 찾아줘", t)   # '어제 받은 사진' = 찾기 (전에는 그냥 대화)   # '에어플레인 모드 켜' (전에는 '에어플레인'이라는 루틴을 찾았음)
    t = re.sub(r"(?<![가-힣])평일\s*마다", "평일", t)   # '평일마다 7시 알람' (전에는 한 번만 맞췄음)
    if re.search(r"(알람|깨워|알려|모닝콜)", t):
        t = re.sub(r"(?<![가-힣])(주말\s*(빼고|제외하고|말고|은\s*빼고)|월요일\s*(부터|에서)\s*금요일\s*까지|월\s*~\s*금)\s*", "평일 ", t)
        t = re.sub(r"(?<![가-힣])(토요일\s*(이랑|하고|과|,)?\s*일요일|토\s*일)\s*(마다|에만|만)\s*", "주말마다 ", t)
    t = re.sub(r"(볼륨|소리)\s*(업|up)\s*$", r"\1 키워줘", t, flags=re.I)
    t = re.sub(r"(볼륨|소리)\s*(다운|down)\s*$", r"\1 줄여줘", t, flags=re.I)
    t = re.sub(r"(?<=[가-힣])\s+(lights?|light)\s+(?=(켜|꺼|끄))", " 불 ", t, flags=re.I)   # '거실 light 켜줘'
    t = re.sub(r"(?<![\w.])(\d{1,3})\s*(min|mins|minutes?)(?![a-z])", r"\1분", t, flags=re.I)   # '타이머 5min'
    t = re.sub(r"(?<![\w.])(\d{1,3})\s*(sec|secs|seconds?)(?![a-z])", r"\1초", t, flags=re.I)
    t = re.sub(r"(?<![가-힣\d])반\s*시간(?=\s*(뒤|후|있다|지나|동안|만|타이머|알람|알림))", "30분", t)   # '반 시간 뒤에 불 꺼' (전에는 '반 시간 뒤에 불'을 기기 이름으로 봐서 바로 껐을 수 있음)
    m = re.fullmatch(r"메모\s+(.+)", t)
    if m and not re.search(r"(보여|뭐|목록|지워|빼|있어|읽어|찾아|몇|다\s*보|열어|장|앱|^검색|^찾기|^\d+\s*번\s*(을|를)?\s*(좀\s*)?(삭제|없애))", m.group(1)) and not re.match(r"(좀\s*)?(남겨|적어|써|해|추가|넣어)\S*(\s|$)", m.group(1)):
        t = "메모해줘 " + m.group(1)   # '메모 우유'
    return t


def _later_guard(s: str):
    """정한 때에 할 수 없는 일(메일·방송·공지·일정 지우기)에 때를 붙인 말이면 안내 문장, 아니면 None. 따옴표 안의 시각은 내용이라 안 봄."""
    s = re.sub(r"'[^']*'|\"[^\"]*\"|[‘“][^’”]*[’”]", " 내용 ", s)
    if re.search(r"[가-힣](하라고|으라고|라고)\s*$", s):
        return None   # '10분 뒤에 메일 보내라고': 그때 알려 달라는 말 (알림으로)
    if not re.search(r"(알려|알림|깨워|기억|메모|할\s*일|일정\s*(추가|잡|넣|만들)|잡아|예약\s*(해|걸))", s):
        _later_act = re.search(r"(메일|답장|문자|방송|녹화|스트림|송출|공지)", s) if re.search(r"(보내|답장|켜|꺼|끄|시작|종료|끝내|멈춰|올려|써)\S*$",
                                                                                                  re.sub(r"\s+((오늘|내일|낼|모레|밤|새벽|아침|저녁|오후|오전|낮)\s+)*(\S*\d\S*\s*)+(뒤에|후에|뒤|후|있다가|시에|시\s*반에)$|\s+(자정|정오)에$", "", s)) else None
        _when = _DELAY.search(s) or (re.search(r"\d\s*시", s) and _AT.search(s)) or re.search(r"(자정|정오)에", s)
        _am = re.search(r"(메일|이메일|답장)\s*(을|를|좀)?\s*(좀\s*)?(보내|써)\S*\s+\S", s)
        if not _later_act and _am and _when and _when.start() < _am.start():
            _later_act = _am   # '10분 뒤에 김팀장한테 메일 보내 회의 3시': 때가 앞에 있으면 보내 뒤에 내용이 와도 정한 때에 보내기
        if _when and _later_act and _when.start() < _later_act.start() and re.search(
                r"(자고|라고|다고|냐고|하고|까지|부터|대해|관련|회의|일정|약속|만나|보자|오라)", s[_when.end():_later_act.start()]):
            _when = None   # '김팀장한테 내일 3시에 회의하자고 메일 보내': 시각은 메일 내용이라 보내는 때가 아님
        if _when and _later_act and _when.start() > _later_act.start() and re.search(r"(라고|이라고|다고|자고|냐고)\s*(\S+\s*)?$", s[_when.end():]):
            _when = None   # '김팀장한테 메일로 회의 3시로 바꿔요 라고 보내': '라고' 앞은 메일 내용 (전에는 정한 때에 보내기로 봤음)
        if _later_act and _when:
            return ("정한 때에 메일·방송·공지를 하는 건 아직 못 해요. 지금 하지는 않았어요. 그때 알려 드릴 수는 있어요. 예: '" + (_DELAY.search(s).group(0).strip() if _DELAY.search(s) else "밤 11시에") + " 메일 보내라고 알려줘'"
            )  # 전에는 '10분 뒤에 메일 보내', '10분 뒤에 방송 꺼'가 시간을 버리고 바로 하려 했음
        if re.search(r"(일정|회의|약속)\S*\s*(을|를|좀)?\s*(취소|지워|삭제|빼)", s) and _DELAY.search(s):
            return ("정한 때에 일정을 지우는 건 아직 못 해요. 지금 지우지는 않았어요. 바로 지우려면 '팀 회의 취소해'라고 말씀해 주세요."
            )
    return None


_SEARCH_TAIL = r"\s*(을|를)?\s*(좀\s*)?(검색|찾아|쳐|찾기)\s*(좀\s*)?(해|해줘|해\s*줘|해\s*봐|해\s*줄래|봐|줘|줄래|주세요|해\s*주세요)?\s*[.!]?$"
_NOT_WEB = r"(메일|메모|파일|폴더|사진|일정|대화|기억|할\s*일|문서|채팅|카톡|디스코드|다운로드|노래\s*틀|드라이브)"


def web_search_args(t: str) -> dict | None:
    """웹 검색 말에서 검색어와 사이트만 깨끗하게 ('검색 좀 해줘'·'인터넷에서'·'네이버에' 같은 말은 검색어에서 뺌)."""
    s = t.strip()
    mq = re.fullmatch(r"(.{1,30}?)\s*(시간표|가는\s*길|가는\s*법|길\s*(좀\s*)?(알려|찾아)\S*|당첨\s*번호|운행\s*시간|영업\s*시간|경기\s*결과|경기\s*일정|순위|신작|개봉\s*영화|박스\s*오피스|상영\s*시간)\s*(좀\s*)?(알려\s*줘|알려줘|뭐야|어떻게\s*돼|찾아\s*줘|찾아줘|보여\s*줘)?\s*\??", s) \
        or re.fullmatch(r"(근처|주변|가까운|이\s*근처)\s*(.{1,15}?)\s*(어디\S*|찾아\s*줘|찾아줘|알려\s*줘|알려줘|있어)?\s*\??", s) \
        or re.fullmatch(r"(택배|송장)\s*(조회|추적|어디)\S*\s*(\d{8,15})?\s*(좀\s*)?(해\s*줘|해줘)?\s*\??", s)
    if mq and not re.search(r"(일정|알람|타이머|메일|파일|폴더|방송|회의|켜|꺼|끄|열어|닫아|틀어|보내|지워|있는\s*거)", s):   # 'KTX 시간표', '서울역 가는 길', '근처 약국': 검색 결과 페이지만 엶 (언어 모델 없이)
        q = re.sub(r"\s*(좀\s*)?(알려\s*줘|알려줘|뭐야|어떻게\s*돼|찾아\s*줘|찾아줘|보여\s*줘|어디\S*|있어|해\s*줘|해줘)\s*\??$", "", s).strip(" ?")
        return {"query": q, "site": "네이버"}
    m = re.match(r"^(네이버|구글|유튜브|다음|빙)\s*(에서|에|으로|로|에다)\s*(.+?)" + _SEARCH_TAIL, s)
    if m:
        return {"query": m.group(3).strip(" ,"), "site": m.group(1)}
    m = re.match(r"^(.+?)\s*(을|를)?\s*(네이버|구글|다음|빙)\s*(에서|에|으로|로)\s*(좀\s*)?(검색|찾아|쳐)\S*(\s*(줘|봐|줄래|주세요))?\s*$", s)
    if m and not re.search(_NOT_WEB, m.group(1)):
        return {"query": m.group(1).strip(" ,"), "site": m.group(3)}
    m = re.match(r"^(인터넷|웹)\s*(에서|에|으로|로)?\s*(.+?)" + _SEARCH_TAIL, s) \
        or re.match(r"^(.+?)\s*(을|를)?\s*(인터넷|웹)\s*(에서|에|으로|로)\s*(좀\s*)?(검색|찾아)\S*(\s*(줘|봐|줄래|주세요))?\s*$", s)
    if m:
        q = m.group(3) if m.group(1) in ("인터넷", "웹") else m.group(1)
        if not re.search(_NOT_WEB, q):
            return {"query": q.strip(" ,")}
    m = re.match(r"^(.+?)\s*(을|를)?\s*(좀\s*)?검색\s*(좀\s*)?(해|해줘|해\s*줘|해\s*봐|해\s*줄래|해\s*주세요)?\s*[.!]?$", s)
    if m and not re.search(_NOT_WEB, m.group(1)) and not re.search(r"(에서|에)\s*$", m.group(1)):
        q = re.sub(r"\s*좀$", "", m.group(1).strip(" ,"))
        if q:
            return {"query": q}
    return None


def rule_understand(text: str, _inner: bool = False) -> dict:
    t = _casual(text.strip())
    mneg = re.match(r"^(.+?)지\s*말고\s+(.+)$", t)
    if mneg and not re.search(r"(잊|까먹)", mneg.group(1)):   # '에어컨 켜지 말고 선풍기 켜' -> '선풍기 켜' (하지 말라는 쪽은 버림)
        t = mneg.group(2).strip()
    mneg = re.match(r"^(.{1,20}?)\s*(은|는)?\s*(?<!지\s)(?<!지)말고\s+(.+)$", t)
    if mneg and re.search(r"(켜|꺼|끄|열어|닫아|틀어|보여|알려|맞춰|취소|지워|삭제|옮겨|미뤄|보내)", mneg.group(3)):   # '에어컨 말고 선풍기 켜' -> '선풍기 켜' (전에는 에어컨을 켰음)
        t = mneg.group(3).strip()
    t = re.sub(r"(알림|알람|타이머)\s*(을|를)?\s*끄기\s*$", r"\1 꺼", t)
    fm_ = re.fullmatch(r"\s*(내일|낼|모레)\s*(새벽|아침|오전|점심|낮|오후|저녁|밤)\s*(에)?\s*((?:메일|이메일|뉴스)\s*(?:좀\s*)?(?:확인|읽어|보여|알려|정리)\S*)\s*", t)
    if fm_ and not _inner:   # '내일 아침 메일 확인해줘': 지금 하지 않고 그때(아침 8시) 한 번 (전에는 지금 메일을 읽었음)
        hh = {"새벽": 6, "아침": 8, "오전": 9, "점심": 12, "낮": 13, "오후": 15, "저녁": 18, "밤": 21}[fm_.group(2)]
        t = f"{fm_.group(1)} {fm_.group(2)} {hh if hh <= 12 else hh - 12}시에 {fm_.group(4)}"   # '스트레칭 알림 끄기' = '스트레칭 알림 꺼' (전에는 대화)
    _cv = r"(켜|꺼|끄|열어|닫아|틀어|맞춰|잠가|잠그|올려|내려|줄여|키워)"
    av = re.fullmatch(r"\s*(크롬|엣지|디코|디스코드|카톡|카카오톡|스팀|게임|롤|배그|스포티파이|멜론|브라우저)\s*(의\s*)?(소리|볼륨|음량)\s*(을|를|좀)?\s*(꺼|끄|줄여|키워|올려|내려|낮춰|높여|작게|크게|음소거)?\S*\s*", t)
    if av and av.group(1) != "게임":   # '크롬 소리 꺼', '디코 소리 줄여': 프로그램별 소리는 볼륨 믹서 (전에는 컴퓨터 전체를 음소거하거나 디스코드 메시지를 읽었음)
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"op": "settings_page", "page": "apps-volume", "said": "볼륨 믹서"}}
    if re.fullmatch(r"\s*(스피커|헤드셋|헤드폰|이어폰|모니터\s*스피커)\s*(으로|로)\s*(소리\s*)?(바꿔|돌려|전환|나오게)\S*\s*|\s*(소리|오디오)\s*(출력|나오는\s*곳|장치)\s*(을|를)?\s*(바꿔|전환|변경)\S*\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0,   # '헤드셋으로 바꿔': 소리 설정 화면 (출력 장치를 직접 바꾸지는 못함, 전에는 대화)
                "args": {"op": "settings_page", "page": "sound", "said": "소리"}}
    pr = re.fullmatch(r"(.+?(켜|꺼|열어|닫아|틀어|맞춰|잠가|올려|내려|줄여|키워))\s*(줘|주)?\s*(주면|주시면|주실래요)\s*(안\s*(돼|될까|되나|되니|돼요|될까요|되겠니)|고맙겠(어|어요|다|는데)|좋겠(어|어요|다|는데)|감사하겠(어|어요|습니다))\s*[?？.!~]*", t)
    if pr and not re.search(r"지\s*(마|말)", pr.group(1)):   # '불 꺼주면 안 돼?', '불 꺼주면 고맙겠어': 부탁하는 말 (전에는 '하지 않을게요'라고 했음)
        t = pr.group(1) + "줘"
    cq = re.fullmatch(r"(.{1,20}?)\s*(을|를)?\s*(끌|켤|열|닫을|틀|잠글)\s*수\s*(있어|있니|있나|있어요|있나요|있을까)\s*[?？]*|(.{1,20}?)\s*(을|를)?\s*(끄는|켜는|여는|닫는|트는|잠그는)\s*(거|것)\s*(가능해|가능해요|돼|되니|돼요|할\s*수\s*있어)\s*[?？]*", t)
    if cq and home_args((cq.group(1) or cq.group(5)).strip() + " 켜줘") is not None:   # '불 끌 수 있어?': 할 수 있는지 묻는 말 (전에는 '불 끌 수 있어'라는 기기를 찾았음)
        dv = (cq.group(1) or cq.group(5)).strip()
        verb = {"끌": "꺼", "끄는": "꺼", "켤": "켜", "켜는": "켜", "열": "열어", "여는": "열어", "닫을": "닫아", "닫는": "닫아", "틀": "틀어", "트는": "틀어", "잠글": "잠가", "잠그는": "잠가"}[cq.group(3) or cq.group(7)]
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"say": f"'{dv} {verb}줘'라고 말씀하시면 해요 (집 기기가 연결돼 있을 때). 아직 하지 않았어요."}}
    _feel = r"(아\s*)?(너무\s*|진짜\s*|좀\s*)?(고마워|고마워요|땡큐|더워|더워요|덥다|추워|추워요|춥다|어두워|어둡다|졸려|졸리다|피곤해|피곤하다|눈부셔|눈부시다|시끄러워|시끄럽다|답답해|습해|건조해)[.!~,]*"
    fm = re.fullmatch(_feel + r"\s+(.+)", t) or re.fullmatch(r"(.+?)[,.]?\s+" + _feel, t)
    if fm:   # '더워 에어컨 켜', '불 꺼 졸려': 느낌 말은 빼고 시킨 말만 (전에는 '더워 에어컨'을 기기 이름으로 봤음)
        rest = (fm.group(4) if fm.re.pattern.startswith(_feel) else fm.group(1)).strip(" ,.")
        if re.search(_cv + r"|낮춰|높여|(켤|끌|틀|잠글|열|닫을)까", rest):   # 묻는 말·하지 말라는 말은 뒤의 지킴이 그대로 막음
            t = rest
    mk = re.fullmatch(r"(.+?\S)\s*[,.]?\s+((?:(?!(?:켜|꺼|끄|열어|닫아|틀어|맞춰|잠가)(?:\s|$|줘))\S){1,12}(?:\s+(?:(?!(?:켜|꺼|끄|열어|닫아|틀어|맞춰|잠가)(?:\s|$|줘))\S){1,12}){0,2})\s*(은|는|도)?\s*(그대로|가만히|그냥)?\s*(둬|놔둬|놔\s*둬|냅둬|내버려\s*둬|건드리지\s*마)\S*\s*", t)
    if mk and re.search(_cv, mk.group(1)) and not re.search(r"지\s*(마|말)", mk.group(1)):   # '에어컨만 꺼 거실 불은 그대로 둬' -> '에어컨만 꺼' (전에는 문장 전체를 기기 이름으로 봐서 거실 불을 껐음)
        t = mk.group(1).strip(" ,.")
    mk = re.fullmatch(r"(.{1,20}?)\s*(은|는|도)?\s*(그대로|가만히|그냥)?\s*(두고|놔두고|냅두고)\s*[,]?\s+(.+)", t)
    if mk and re.search(_cv, mk.group(5)):   # '거실 불은 그대로 두고 에어컨 꺼' -> '에어컨 꺼'
        t = mk.group(5).strip()
    mk = re.fullmatch(r"(.{1,20}?)\s*(은|는|도)?\s*(절대\s*)?(\S+)지\s*(마|마라|말아\s*줘|말아)\s*[,.!]?\s+(.+)", t)
    if mk and re.search(_cv, mk.group(6)) and not re.search(r"지\s*(마|말)", mk.group(6)) and not re.search(r"(싶|데|면|서|니까|지만|라고|다고|했지|했어|래|재)(\s|$)", mk.group(1)) and not re.fullmatch(r"\s*(제발|진짜|정말|절대|꼭|알았지|부탁(이야|해)?|응|ㅋ+|!+)\s*", mk.group(6)):
        t = mk.group(6).strip()   # '안방 불은 끄지 마 거실 불만 꺼' -> '거실 불만 꺼' (전에는 아무것도 안 했음)
    mk = re.fullmatch(r"(.+?)(\s*그리고|고|,|\.)\s+(.{1,20}?)\s*(은|는|도)?\s*(절대\s*)?(\S+)지\s*(마|마라|말아\s*줘|말아)\s*(제발|진짜|정말|절대|꼭|알았지)?\s*[.!~]*\s*", t)
    if mk and re.search(_cv + r"|(끄|켜|열|닫|잠그|맞추|틀|올리|내리|줄이|키우)$", mk.group(1).strip()) and not re.search(r"지\s*(마|말)", mk.group(1)) \
            and not re.search(r"(싶|려|면|으면|다고|라고|자고)$", mk.group(1).strip()) \
            and not re.search(r"(싶|데|면|서|니까|지만|라고|다고|라며|했지|했어|했잖아|했는데|래|재)(\s|$)", mk.group(3)) \
            and mk.group(6) not in ("하", "그러") and not re.search(r"(아니|아냐|아\s|그거|그건|그냥|잠깐|역시|됐|취소|[.…])", mk.group(3)):   # '불 꺼줘... 아니 하지 마'는 고쳐 말한 것 (전체를 안 함)   # '거실 불 끄고 에어컨은 켜지 마 제발' -> '거실 불 꺼줘'
        from jarvis.mind.plan import _finish

        t = _finish(mk.group(1)) if mk.group(2) == "고" else mk.group(1).strip(" ,.")
    mk = re.fullmatch(r"(.+?)(\s*그리고|고|,|\.)\s+((?:(?!(?:켜|꺼|끄|열어|닫아)(?:\s|$|줘))\S){1,12}(?:\s+\S{1,12}){0,3}?)\s*(래|재|래요|랬어|랬잖아|라는데|라던데|자는데|자던데|하래|하재)\s*[.!~]*\s*", t)
    if mk and re.search(_cv + r"|(끄|켜|열|닫|잠그|맞추|틀|올리|내리|줄이|키우)$", mk.group(1).strip()) and not re.search(r"지\s*(마|말)|(래|재|라고|다고)$", mk.group(1).strip()):
        from jarvis.mind.plan import _finish   # '거실 불 끄고 엄마가 에어컨 켜래' -> '거실 불 꺼줘' (남의 말 쪽은 하지 않음)

        t = _finish(mk.group(1)) if mk.group(2) == "고" else mk.group(1).strip(" ,.")
    mv = re.fullmatch(r"(켜|꺼|켜\s*줘|꺼\s*줘|켜\s*주세요|꺼\s*주세요)\s*[,.!]?\s+((?:(?!(?:켜|꺼|끄)(?:\s|$|줘))\S){1,12}(?:\s+(?:(?!(?:켜|꺼|끄)(?:\s|$|줘))\S){1,12}){0,2})\s*[.!~]*", t)
    if mv:   # '켜줘 거실 불' -> '거실 불 켜줘' (시키는 말이 앞에 온 말, 전에는 '켜줘 거실 불'을 기기 이름으로 봤음)
        t = f"{mv.group(2)} {mv.group(1)}"
    t = re.sub(r"(?<=[가-힣])(?<!반)(?<!절반)(?<!\d시간)(?<!\d\s시간)(?<!\d분)(?<!\d\s분)만\s+(?=(켜|꺼|끄|열어|닫아)\S*$)", " ", t)   # '선풍기 1시간만 켜'의 '만'은 남김 (그 시간 동안만)   # '선풍기만 켜' ('반만 켜'는 밝기 반)
    _dv = r"(.{0,12}?(?:선풍기|에어컨|불|조명|전등|히터|난로|전기\s*장판|장판|플러그|티비|tv|TV|가습기|제습기|공기\s*청정기|보일러))\s*(?:을|를|은|는|이|가)?\s*"
    _kw = r"(?:예약\s*(꺼짐|끄기|켜짐|켜기)|(꺼짐|끄기|켜짐|켜기)\s*예약|예약|타이머)"
    t = re.sub(r"^\s*(\S{0,4}청소기)\s*(을|를|좀)?\s*(충전\s*(하러|시키러)\s*(보내|돌려\s*보내)\S*|충전\s*(해\s*줘|해줘|해|시켜\S*)|충전기\s*(으로|로|에)\s*\S+|(집|기지|도크|충전대|충전\s*스테이션)\s*(으로|로)\s*(보내|돌려\s*보내|돌아가게\s*해|돌려)\S*|복귀\s*(시켜\S*|해\s*줘|해줘|해))\s*$", r"\1 꺼줘", t)   # '청소기 충전하러 보내': 충전대로 돌려보내기 (홈어시스턴트 vacuum.return_to_base, 전에는 대화)
    t = re.sub(r"(?<![가-힣])(데스크|데스크\s*탑|데스크\s*톱|데탑|PC|pc)\s*(오디오|사운드)", "데스크톱 오디오", t)   # '데스크 오디오 꺼' (전에는 '데스크 오디오' 앱을 닫으려 했음)
    sw_ = re.fullmatch(r"\s*(?:방송|obs|OBS)\s*(?:화면|장면|씬)\s*(?:을|를)?\s*(.{1,12}?)\s*(?:으로|로)\s*(?:좀\s*)?(?:바꿔|전환|넘겨|돌려|해)?\S*\s*", t)
    if sw_ and not re.search(r"(꺼|켜|크게|작게|밝게|어둡게|전체|오른쪽|왼쪽|반)", sw_.group(1)):
        t = f"obs 장면 {sw_.group(1).strip()}으로"   # '방송 화면 대기로 바꿔' (전에는 화면 읽기)
    t = re.sub(r"^\s*(카운트\s*다운|카운트)\s+((?:\d{1,3}\s*(?:시간|분|초)\s*){1,3})(시작|해\s*줘|해줘|해)?\s*$", r"\2 타이머", t)   # '카운트다운 10초' = '10초 타이머' (전에는 대화)
    if re.fullmatch(r"\s*(타이머|알람)\s*(이름|제목)\s*(을|를)?\s*\S{1,10}\s*(으로|로)?\s*(바꿔|해|붙여)?\S*\s*", t) and not _inner:
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"say": "맞춘 타이머 이름 바꾸기는 아직 못 해요. 처음부터 '라면 타이머 3분'처럼 이름을 붙여 맞춰 주세요. 아무것도 바꾸지 않았어요."}}   # '타이머 이름 라면' (전에는 '이름 라면' 알람을 맞추려 했음)
    if re.match(r"^\s*(주말|토\s*일)\s*(에|에는|엔)?\s*(오전|오후|아침|저녁|밤|낮|새벽)?\s*\d{1,2}\s*시", t) and re.search(r"(켜|꺼|끄|열어|닫아|잠가|틀어|돌려|올려|내려)\S*\s*$", t) and not _inner:
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"say": "이번 주말 한 번인지, 주말마다인지 말씀해 주세요. 예: '이번 토요일 10시에 에어컨 켜', '주말마다 10시에 에어컨 켜'. 아직 아무것도 맞추지 않았어요."}}   # '주말 10시에 에어컨 켜' (전에는 '주말 에어컨'을 오늘 10시에 켜려 했음)
    if re.fullmatch(r"\s*(내\s*)?메모\s*(가|는|이)?\s*(지금\s*)?(몇\s*개\S*|몇\s*개나\s*\S*|얼마나\s*(있어|돼)\S*)(\s*(있어|있니|있나|있어요|돼|써\s*놨어|적었어)\S*)?\s*[?？]?\s*", t):
        return {"intent": "memo", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "list"}}   # '메모 몇 개야' (전에는 대화)
    tr_ = re.fullmatch(r"\s*(마이크|블루투스|웹캠|카메라|헤드셋|이어폰)\s*(가|이|는|은)?\s*(왜\s*)?(갑자기\s*)?(안\s*돼|안\s*되네|안\s*돼요|안\s*잡혀|안\s*잡히네|인식\s*(이\s*)?안\s*돼|연결\s*(이\s*)?안\s*돼|안\s*나와|안\s*켜져)\S*\s*[?？]?\s*", t)
    if tr_:   # '마이크 안 돼': 고칠 수 있는 설정 화면만 엶 (열기 전에 물어봄, 전에는 대화)
        w = tr_.group(1)
        page, said = (("bluetooth", "블루투스") if w == "블루투스" else ("privacy-webcam", "카메라(앱 권한)") if w in ("웹캠", "카메라")
                      else ("sound", "소리(입력·출력 장치)"))
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "settings_page", "page": page, "said": said}}
    sr_ = re.fullmatch(r"\s*(오늘\s*|어제\s*|이번\s*주\s*|지난\s*주\s*)?(축구|야구|농구|배구|롤|LCK|lck|EPL|epl|K리그|k리그|KBO|kbo|NBA|nba|프리미어\s*리그|챔스|챔피언스\s*리그|월드컵|올림픽)\s*(경기\s*)?(결과|점수|스코어|일정|순위|중계|패치\s*노트)\s*(좀\s*)?(알려\S*|보여\S*|어떻게\s*됐어\S*|찾아\S*|뭐야\S*|어때\S*)?\s*[?？]?\s*", t)
    if sr_:   # '축구 결과', '롤 패치 노트': 네이버 검색 결과만 엶 (전에는 대화, 점수를 지어낼 수 있었음)
        q = re.sub(r"\s+", " ", "".join(x for x in (sr_.group(1), sr_.group(2), " ", sr_.group(3), sr_.group(4)) if x)).strip()
        return {"intent": "search_web", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"query": q, "site": "네이버"}}
    if re.fullmatch(r"\s*(윈도우|윈도|컴퓨터|컴|pc|PC|피씨|시스템|바탕\s*화면)\s*(의\s*)?(알림|알람|팝업\s*알림)\s*(을|를|좀)?\s*(다\s*)?(꺼|끄|켜|안\s*뜨게|설정|바꿔|안\s*오게)\S*(\s*(해|해\s*줘|만들어)\S*)?\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0,   # '윈도우 알림 꺼': 알림 설정 화면만 엶 (전에는 '윈도우'라는 타이머를 지우려 했음)
                "args": {"op": "settings_page", "page": "notifications", "said": "윈도우 알림"}}
    if re.fullmatch(r"\s*(제어판|작업\s*관리자)\s*", t):
        return {"intent": "act", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "open_app", "target": re.sub(r"\s+", " ", t.strip())}}   # '제어판' 한 마디 (전에는 대화)
    if re.fullmatch(r"\s*(새해|신정)\s*(까지)?\s*(카운트\s*다운|카운트다운|몇\s*시간\s*남았\S*|얼마나\s*남았\S*|몇\s*분\s*남았\S*)\s*(해\s*줘|해줘|알려\S*)?\s*[?？]?\s*", t):
        return {"intent": "date_calc", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {}}   # '새해 카운트다운' (전에는 대화)
    if re.fullmatch(r"\s*(컴퓨터|컴|pc|PC|피씨|노트북)\s*(를|을)?\s*(오늘\s*)?(몇\s*시에|언제)\s*(켰어|켰지|켰더라|켜졌어|부팅\S*)\s*[?？]?\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "uptime"}}   # '컴퓨터 몇 시에 켰어': 켠 때 (전에는 상태 보기)
    bf_ = re.fullmatch(r"\s*(컴퓨터|컴|pc|PC|피씨|노트북)\s*(를|을)?\s*(끄기|끌|종료하기|종료할|재부팅하기|재부팅할|다시\s*시작하기|다시\s*시작할)\s*(때|거니까|건데)?\s*전에\s*(.+)", t)
    if bf_:   # '컴퓨터 끄기 전에 저장해': 끄지 않음 (전에는 1분 뒤 끄기로 알아들었음)
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"say": f"아무것도 하지 않았어요. 순서대로 말씀해 주세요. 예: '{bf_.group(5).strip()}', 그다음 '컴퓨터 꺼줘' (끄기 전에는 물어봐요)."}}
    if re.fullmatch(r"\s*(치킨|피자|족발|보쌈|짜장면|짜장|짬뽕|탕수육|떡볶이|햄버거|버거|초밥|회|국밥|커피|야식|밥|음식|배달\s*음식|중국집)\s*(좀\s*|하나\s*|한\s*마리\s*|두\s*마리\s*|\d+\s*(개|마리|판|인분)\s*)?(시켜|시켜\s*줘|시켜줘|주문해\S*|주문\s*해\S*|배달\s*시켜\S*|배달해\S*)\s*", t) \
            or re.fullmatch(r"\s*(영화|공연|콘서트|뮤지컬|연극|기차|ktx|KTX|SRT|srt|비행기|항공권|고속\s*버스|버스)\s*(표|티켓)?\s*(좀\s*)?(예매|예약|끊어|사)\s*(해|해\s*줘|해줘|줘|하자)?\S*\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '치킨 시켜' (전에는 '치킨 시'라는 프로그램을 열려 했음), '영화 예매해' (전에는 대화)
                "args": {"say": "주문·결제는 자비스가 하지 않아요. 예매도 마찬가지예요. 앱이나 사이트에서 직접 해 주세요. 찾아보기는 할 수 있어요 (예: '근처 치킨집 찾아줘')."}}
    st_ = re.fullmatch(r"\s*(파파고|유튜브\s*스튜디오|인스타그램|인스타|쿠팡|네이버\s*지도|구글\s*지도)\s*(을|를|좀|에)?\s*(열어|켜|띄워|들어가|접속해)\S*\s*", t)
    if st_:   # '파파고 열어': 누리집 (전에는 '파파고' 프로그램을 찾았음)
        u_ = {"파파고": "https://papago.naver.com", "유튜브스튜디오": "https://studio.youtube.com", "인스타그램": "https://www.instagram.com", "인스타": "https://www.instagram.com",
              "쿠팡": "https://www.coupang.com", "네이버지도": "https://map.naver.com", "구글지도": "https://www.google.com/maps"}[re.sub(r"\s+", "", st_.group(1))]
        return {"intent": "act", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "open_url", "url": u_}}
    if re.fullmatch(r"\s*(내\s*)?(택배|배송|주문한\s*거|시킨\s*거)\s*(는|은|이|가)?\s*(언제\s*(와|오|도착|와요)\S*|어디쯤\S*|어디야\S*|왔어\S*|출발했어\S*)\s*[?？]?\s*", t):
        return {"intent": "mail", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "search", "query": "배송"}}   # '택배 언제 와': '배송' 메일을 찾아봄 (보기만, 전에는 대화)
    if re.fullmatch(r"\s*(어제|그제|그저께|엊그제|지난\s*주|지난주|지난\s*주말|지난달|지난\s*달|작년)\s*(는|은|에|도)?\s*(서울\s*|부산\s*|우리\s*동네\s*)?(날씨|기온|미세\s*먼지)\s*(는|은)?\s*(어땠어|어땠지|어땠나|어때|알려\S*|뭐였어|몇\s*도였어)?\s*[?？]?\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '어제 날씨' (전에는 '어제'라는 곳의 날씨를 찾았음)
                "args": {"say": "지난 날씨는 아직 못 봐요. 오늘부터 7일 동안의 예보만 볼 수 있어요 ('내일 날씨', '이번 주 날씨')."}}
    if re.fullmatch(r"\s*(쿠팡|11번가|지마켓|G마켓|g마켓|옥션|네이버\s*쇼핑|배민|배달의민족|요기요|무신사|알리|알리익스프레스)\s*(주문|배송|택배)\s*(내역)?\s*(조회|확인|어디쯤|보여\S*|알려\S*)?\s*[?？]?\s*", t):
        return {"intent": "mail", "goal": t, "topic": topic_of(t), "feedback": 0,   # '쿠팡 주문 조회': 그곳에서 온 메일 (보기만, 전에는 대화)
                "args": {"op": "from", "name": re.sub(r"\s+", " ", re.match(r"\s*(\S+(?:\s*쇼핑)?)", t).group(1)).strip(), "read": True, "summary": False}}
    hp_ = re.fullmatch(r"\s*(메일|이메일|일정|캘린더|알람|타이머|예약|루틴|기억|디스코드|마크\s*서버|마크|방송|obs|OBS)\s*(으로|로|은|는|에서|관련)?\s*(는)?\s*(뭐|뭘|어떤\s*거)\s*(할\s*수\s*있어|할\s*수\s*있니|돼|되니|돼요|시킬\s*수\s*있어)\S*\s*[?？]?\s*", t)
    if hp_:   # '메일로 뭐 할 수 있어': 그 일에 쓰는 말 (전에는 메일을 읽었음)
        w_ = re.sub(r"\s+", " ", hp_.group(1))
        tp_ = {"이메일": "메일", "캘린더": "일정", "타이머": "알람", "마크": "마크 서버", "obs": "방송", "OBS": "방송"}.get(w_, w_)
        return {"intent": "help", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"topic": tp_}}
    if re.fullmatch(r"\s*(이|그|저|이거|그거)\s*(파일|폴더|사진|문서)\s*(은|는|이|가)?\s*(어디\s*(있어|있지|있더라|에\s*있어|야)\S*|어딨어\S*|찾아\S*)\s*[?？]?\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '이 파일 어디 있어' (전에는 '이'라는 이름을 찾았음)
                "args": {"say": "어떤 파일인지 이름으로 말씀해 주세요. 예: '보고서 파일 찾아줘', '어제 받은 pdf 찾아줘'."}}
    if re.fullmatch(r"\s*(휴지통)\s*(을|를|좀)?\s*(열어|띄워|보여)\S*\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '휴지통 열어' (전에는 '휴지통' 프로그램을 찾다 실패했음)
                "args": {"say": "휴지통 열기는 아직 못 해요. 바탕화면의 휴지통 아이콘을 눌러 주세요. '휴지통 비워'는 할 수 있어요 (먼저 물어봐요)."}}
    if re.fullmatch(r"\s*새\s*폴더\s*(하나\s*)?(만들어|생성해)\S*\s+(\S.{0,20})\s*", t) or (re.fullmatch(r"\s*(\S.{0,20}?)\s*(이라는|라는)\s*(새\s*)?폴더\s*(만들어|생성해)\S*\s*", t) and not re.search(r"(에|에다|안에)\s", t)):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '새 폴더 만들어줘 사진정리': 어디에 만들지 물음 (전에는 대화)
                "args": {"say": "어디에 만들지 말씀해 주세요. 예: '바탕화면에 사진정리라는 폴더 만들어줘', '문서에 새 폴더 만들어줘'."}}
    if re.fullmatch(r"\s*(방금|아까|최근에?|오늘)?\s*(캡처|캡쳐|스크린샷|화면\s*캡처)\s*(한|찍은|해\s*둔)\s*(거|것|사진|화면|파일)\s*(좀\s*)?(보여\S*|찾아\S*|어디\s*있어\S*|어딨어\S*)\s*[?？]?\s*", t):
        return {"intent": "snapshot", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "find", "query": "", "days": 7}}   # '캡처한 거 보여줘' (전에는 대화)
    if re.fullmatch(r"\s*(obs|OBS|오비에스|방송)\s*녹화\s*(파일\s*)?(폴더|저장\s*폴더)\s*(좀\s*)?(열어|보여|띄워|알려)\S*\s*", t):
        return {"intent": "obs", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "record_dir"}}   # 'obs 녹화 폴더 열어': 폴더가 어딘지 알려 줌 (전에는 'obs 녹화 폴더' 프로그램을 찾았음)
    if re.fullmatch(r"\s*(마크|마인크래프트)\s*(서버)?\s*(에)?\s*(아무도|사람)\s*(없어|없나|없니|있어|있나|있니)\S*\s*[?？]?\s*", t):
        return {"intent": "minecraft", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "players"}}   # '마크 서버에 아무도 없어?'
    sn_ = re.fullmatch(r"\s*(지금\s*)?(이\s*)?(화면|창)\s*(을|를|좀)?\s*(왼쪽|오른쪽)\s*(반)?\s*(으로|에)\s*(좀\s*)?(붙여|옮겨|놔|보내|채워)\S*\s*", t)
    if sn_:   # '화면 오른쪽으로 붙여': 지금 창을 오른쪽 반으로 (전에는 화면 읽기)
        return {"intent": "window_snap", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"how": "left" if sn_.group(5) == "왼쪽" else "right", "name": ""}}
    if re.fullmatch(r"\s*(바탕\s*화면|데스크톱)\s*(의\s*)?아이콘\s*(들)?\s*(을|를|좀)?\s*(다\s*)?(숨겨|안\s*보이게|없애|보이게|보여|꺼|켜)\S*(\s*(해|해\s*줘|줘))?\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '바탕화면 아이콘 숨겨' (전에는 화면 읽기)
                "args": {"say": "바탕화면 아이콘 숨기기는 아직 못 해요. 바탕화면 빈 곳을 오른쪽 클릭하고 '보기 > 바탕 화면 아이콘 표시'를 눌러 주세요 (아무것도 바꾸지 않았어요)."}}
    if re.fullmatch(r"\s*(마우스|커서|마우스\s*커서)\s*(를|을|좀)?\s*(화면\s*)?(왼쪽|오른쪽|가운데|중앙|위|아래|왼쪽\s*위|오른쪽\s*위|왼쪽\s*아래|오른쪽\s*아래|구석)\s*(로|으로|에)?\s*(옮겨|움직여|가져가|보내|놔)?\S*\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '마우스 가운데로' (전에는 대화)
                "args": {"say": "마우스만 옮기기는 아직 못 해요. 누를 것이 있으면 '확인 눌러', '여기 클릭'처럼 말씀해 주세요."}}
    rs_ = re.fullmatch(r"\s*(\S{1,8}?)\s*루틴\s*(은|는|이|가|에)?\s*(뭐\s*해\S*|뭐야|뭐였지|뭐였더라|뭐\s*들어\s*있어\S*|뭐\s*하는\s*거야|어떻게\s*돼\S*|내용\S*|순서\S*|단계\S*|보여\S*|뭐\s*있어\S*)\s*[?？]?\s*", t)
    if rs_ and rs_.group(1) not in ("내", "무슨", "어떤", "그", "이", "모든", "전체", "다"):   # '방송 루틴 뭐 해': 단계만 보여 줌 (전에는 루틴을 돌렸음)
        return {"intent": "routine", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "show", "name": rs_.group(1)}}
    if re.fullmatch(r"\s*(내\s*)?루틴\s*(들)?\s*(을|를)?\s*(다|전부|모두)\s*(보여\S*|알려\S*|뭐\s*있어\S*)\s*", t) \
            or re.fullmatch(r"\s*(무슨|어떤|내가\s*만든)\s*루틴\s*(들)?\s*(이|가)?\s*(있어|있지|있나|있니|있더라|만들었어|만들었지|있었지)\S*\s*[?？]?\s*", t):   # '무슨 루틴 있어' (전에는 '무슨' 루틴을 돌리려 했음)
        return {"intent": "routine", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "list"}}
    rc_ = re.fullmatch(r"\s*루틴\s*(하나\s*)?(만들어|추가해|저장해)\S*\s+(\S{1,8})\s*[:：]\s*(.+)", t)
    if rc_:   # '루틴 만들어 방송: obs 켜고 디스코드 켜' (전에는 디스코드 글을 읽었음)
        return {"intent": "routine", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "create", "name": rc_.group(3), "body": rc_.group(4).strip()}}
    if re.fullmatch(r"\s*(어제|그제|그저께)\s*(내가\s*)?(한\s*일|뭐\s*했지|뭐\s*했어|뭐\s*했더라|컴퓨터로\s*뭐\s*했어)\S*\s*[?？]?\s*", t):
        return {"intent": "activity", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"days_ago": 1 if t.strip().startswith("어제") else 2}}   # '어제 한 일' (전에는 대화)
    if re.fullmatch(r"\s*(지금|올해|오늘)?\s*(은|는|이)?\s*(몇\s*년|몇\s*년도|몇\s*년\s*몇\s*월|몇\s*월)\s*(이야|이지|이에요|야|인가|지)?\s*[?？]?\s*", t) and re.search(r"(지금|올해|오늘)", t):
        return {"intent": "clock", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {}}   # '올해 몇 년이야', '지금 몇 년 몇 월' (전에는 대화)
    dm_ = re.fullmatch(r"\s*(디스코드|디코)\s*(에서|의)?\s*(내\s*)?(마이크|소리|스피커|헤드셋)?\s*(를|을)?\s*(음소거|뮤트|꺼|끄기|켜|켜기|풀어|헤드셋\s*음소거)\S*\s*", t)
    if dm_ and (dm_.group(4) or re.match(r"(음소거|뮤트)", dm_.group(6))) and not (dm_.group(4) == "소리" and not re.match(r"(음소거|뮤트)", dm_.group(6))):   # '디스코드 음소거': 디스코드 창에서 누를 키를 알려 줌 (전에는 디스코드 글을 읽었음). 디스코드 도움말: Ctrl+Shift+M 마이크, Ctrl+Shift+D 헤드셋
        deaf = bool(re.search(r"(소리|스피커|헤드셋)", t))
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"say": f"디스코드 {'헤드셋(소리 듣기)' if deaf else '마이크'} 음소거는 아직 제가 못 눌러요 (다른 창에 잘못 누를 수 있어서요). "
                                f"디스코드 창에서 {'Ctrl+Shift+D' if deaf else 'Ctrl+Shift+M'}를 누르면 켜고 꺼져요 (디스코드 기본 단축키)."}}
    if re.fullmatch(r"\s*(디스코드|디코)\s*(에|에서)?\s*(지금\s*)?(누가|누구|몇\s*명)\s*(접속|들어와|온라인|있어)\S*(\s*(있어|있나|해))?\s*[?？]?\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '디스코드 누가 접속해 있어' (전에는 글을 읽었음)
                "args": {"say": "디스코드에 누가 접속해 있는지는 아직 못 봐요. 최근 글은 '디스코드 최근 글 보여줘'로 볼 수 있어요."}}
    if re.fullmatch(r"\s*(시청자\s*|방송\s*|치지직\s*)?채팅\s*(을|를|좀)?\s*(이제\s*)?(읽지\s*마|읽지\s*말아\S*|그만\s*읽어\S*|안\s*읽어도\s*돼\S*)\s*", t):
        return {"intent": "stream_chat", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "read_off", "what": "chat"}}   # '채팅 읽지 마': 읽어 주기를 끔 (전에는 '하지 않을게요'만 하고 계속 읽었음)
    if re.fullmatch(r"\s*(방금|아까)\s*(장면|그\s*장면|거\s*리플레이로)\s*(좀\s*)?(저장|남겨)\S*\s*", t):
        return {"intent": "obs", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "save_replay"}}   # '방금 장면 저장': OBS 리플레이 저장 (전에는 대화)
    wl_ = re.fullmatch(r"\s*(세탁기|건조기|식기\s*세척기|로봇\s*청소기|밥솥|전기\s*밥솥)\s*(은|는|이|가)?\s*(언제\s*(끝나|끝나\S*|다\s*돼\S*|완료\S*)|다\s*됐어\S*|얼마나\s*남았\S*)\s*[?？]?\s*", t)
    if wl_:   # '세탁기 언제 끝나': 맞춘 타이머나 그 기기 상태를 봄 (보기만, 전에는 대화)
        return {"intent": "timer", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "left", "label": re.sub(r"\s+", " ", wl_.group(1))}}
    hw_ = re.fullmatch(r"\s*(가습기|제습기|정수기|커피\s*머신)\s*(에|의)?\s*(물|물통)\s*(이|은|는)?\s*(없어|있어|다\s*찼어|찼어|비었어|부족해|얼마나\s*남았어)\S*\s*[?？]?\s*", t)
    if hw_:   # '가습기 물 없어?': 그 기기 상태만 봄 (전에는 '가습기 물 없어'라는 기기를 찾았음)
        return {"intent": "home", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "state", "device": re.sub(r"\s+", " ", hw_.group(1))}}
    if re.fullmatch(r"\s*(로또|lotto)\s*(번호)?\s*(좀\s*)?(하나\s*|한\s*줄\s*)?(뽑아|골라|찍어|만들어|추천해)\S*\s*", t, re.I):
        return {"intent": "random", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "lotto"}}   # '로또 번호 뽑아줘' (전에는 대화)
    if re.fullmatch(r"\s*(새\s*)?(메일|이메일)\s*(알림|알람)\s*(을|를|좀)?\s*(켜|꺼|끄|켜\s*줘|꺼\s*줘|켜줘|꺼줘|설정\S*|켜져\s*있어\S*|꺼져\s*있어\S*)\s*[?？]?\s*", t):
        return {"intent": "mail", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "notify_state"}}   # '메일 알림 켜': 지금 켜져 있는지와 바꾸는 곳을 알려 줌 (전에는 메일을 읽었음)
    if re.fullmatch(r"\s*(스팸|스팸\s*함|스팸\s*메일|정크\s*메일)\s*(함)?\s*(좀\s*)?(보여\S*|읽어\S*|뭐\s*있어\S*|확인\S*|몇\s*개\S*)?\s*[?？]?\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '스팸 메일' (전에는 '스팸'이 보낸 메일을 찾았음)
                "args": {"say": "스팸함은 아직 못 봐요. 스팸 정리나 지우기는 자비스가 하지 않아요. 메일 앱의 스팸함에서 직접 봐 주세요."}}
    if re.fullmatch(r"\s*다음\s*(회의|미팅|약속|일정)\s*(은|는)?\s*(누구랑|누구와|어디서|어디|몇\s*시|언제)\s*(해|하지|야|이야|였지|있어|하더라)?\S*\s*[?？]?\s*", t):
        return {"intent": "calendar", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "next", "text": t}}   # '다음 회의 누구랑 해' (전에는 대화)
    if re.fullmatch(r"\s*(일정|회의|약속)\s*(알림|알람)\s*(을|를)?\s*(\d{1,3}\s*분|\d{1,2}\s*시간|하루)\s*전\S*(\s*(으로|에)?\s*(맞춰|해|바꿔|설정)\S*)?\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '일정 알림 10분 전에' (전에는 일정 목록을 보여 줬음)
                "args": {"say": "캘린더 일정의 알림 시간은 아직 못 바꿔요. 캘린더 앱에서 바꿔 주세요. 자비스 알림이 필요하면 '3시 회의 10분 전에 알려줘'처럼 말씀해 주세요."}}
    if re.fullmatch(r"\s*(반복|매주|매일)\s*(일정|스케줄)\s*(하나\s*)?(을|를)?\s*(만들어|추가해|넣어|잡아)\S*\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '반복 일정 만들어' (전에는 '반복 일정'이라는 일정을 넣으려 했음)
                "args": {"say": "반복 일정은 자비스가 캘린더에 넣지 못해요. 캘린더 앱에서 반복으로 만들어 주세요. 반복 알림은 '매주 월요일 9시에 회의 알려줘'처럼 맡길 수 있어요."}}
    pk_ = re.fullmatch(r"\s*(오늘\s*)?(아침|점심|저녁|야식|메뉴|저녁\s*메뉴|점심\s*메뉴|게임|영화|노래)?\s*(메뉴)?\s*(하나\s*)?(골라|정해|뽑아)\s*(줘|줄래|봐)?\s*[:：]?\s+(\S+(?:\s*,?\s+\S+){1,9})\s*", t)
    if pk_:   # '저녁 메뉴 골라줘 짜장 짬뽕': 뒤에 온 것들 중 하나 (전에는 대화)
        return {"intent": "random", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "pick", "items": ", ".join(x for x in re.split(r"\s*,\s*|\s+", pk_.group(7)) if x)}}
    if re.fullmatch(r"\s*(오늘|내일)\s*(옷|뭐|뭘)\s*(뭐|뭘)?\s*(입지|입을까|입어|입어야\s*돼|입고\s*나가)\S*\s*[?？]?\s*", t):
        return {"intent": "weather", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"place": "", "day": 1 if t.strip().startswith("내일") else 0}}   # '오늘 뭐 입지': 날씨를 봄 (전에는 대화)
    if re.fullmatch(r"\s*(디스크|하드|ssd|SSD|c\s*드라이브|C\s*드라이브|저장\s*공간|용량)\s*(이|가)?\s*(꽉\s*찼어|다\s*찼어|부족해|모자라|없어|얼마\s*안\s*남았어)\S*\s*[?？]?\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "disk", "drive": "C"}}   # '디스크 꽉 찼어': C 드라이브 남은 공간 (보기만, 전에는 대화)
    if re.fullmatch(r"\s*(메모리|램|ram|RAM)\s*(이|가)?\s*(부족해|모자라|꽉\s*찼어|없어)\S*\s*[?？]?\s*|\s*(컴퓨터|컴|pc|PC)?\s*(팬|쿨러)\s*(소리)?\s*(가|이)?\s*(너무\s*)?(커|시끄러워|세게\s*돌아)\S*\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0,   # '메모리 부족해', '팬 소리 커': 많이 쓰는 프로그램 보기 (전에는 대화)
                "args": {"op": "top", "by": "ram" if re.search(r"(메모리|램|ram)", t, re.I) else "both"}}
    hg_ = re.fullmatch(r"\s*(크롬|엣지|디스코드|카톡|스팀|obs|OBS|메모장|게임|프로그램|창)\s*(이|가)?\s*(멈췄어|먹통이야|먹통|응답\s*없어|응답이\s*없어|안\s*움직여|얼었어|렉\s*걸렸어)\S*\s*", t)
    if hg_:   # '크롬 멈췄어': 닫는 법을 알려 줌 (닫기는 물어보고 함, 전에는 대화)
        w_ = hg_.group(1)
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"say": (f"'{w_} 꺼줘'라고 하시면 닫을지 먼저 물어보고 닫아요 (저장 안 한 건 날아갈 수 있어요). " if w_ not in ("게임", "프로그램", "창") else
                                 "어느 프로그램인지 말씀해 주세요. 예: '크롬 꺼줘' (닫기 전에 물어봐요). ") + "작업 관리자를 열려면 '작업 관리자'라고 해 주세요."}}
    if re.fullmatch(r"\s*(내|우리\s*집|이\s*컴퓨터|컴퓨터)\s*(ip|IP|아이피)\s*(주소)?\s*(뭐야|알려\S*|좀)?\s*[?？]?\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "ip"}}   # '내 ip' (전에는 대화)
    if re.fullmatch(r"\s*(소리|볼륨|음량)\s*(을|를|좀)?\s*(끝까지|최대로|최대한|제일\s*크게)\s*(올려|키워|높여)\S*\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "volume_set", "value": 100}}   # '소리 끝까지 올려' (전에는 10%만 키웠음)
    if re.fullmatch(r"\s*(화면\s*|모니터\s*)?밝기\s*(를|을|좀)?\s*(반|반으로|절반|절반으로|중간|중간으로)\s*(해|해\s*줘|해줘|맞춰\S*|줄여\S*)?\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "brightness", "value": 50}}   # '밝기 반' (전에는 대화)
    if re.fullmatch(r"\s*(모니터|화면)\s*(을|를|좀)?\s*(다시\s*)?(켜|켜\s*줘|켜줘|깨워\S*)\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '모니터 다시 켜' (전에는 '모니터 다시' 프로그램을 열려 했음)
                "args": {"say": "꺼진 모니터는 마우스를 움직이거나 아무 키나 누르면 다시 켜져요."}}
    if re.fullmatch(r"\s*(키보드|마우스|키보드\s*마우스|입력)\s*(를|을|좀)?\s*(잠가|잠궈|잠금|막아|못\s*쓰게)\S*(\s*(해|해\s*줘|줘))?\s*|\s*(잠금|화면\s*잠금)\s*(을|를|좀)?\s*(풀어|해제|열어)\S*\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '키보드 잠가', '잠금 해제' (전에는 대화)
                "args": {"say": "키보드·마우스만 잠그기와 잠금 풀기는 하지 않아요 (잠금 풀기는 정결 님이 직접 하셔야 해요). 화면을 잠그려면 '화면 잠가'라고 해 주세요."}}
    if re.fullmatch(r"\s*(화면\s*보호기)\s*(설정|켜|꺼|바꿔)?\S*\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '화면 보호기' (전에는 화면 읽기)
                "args": {"say": "화면 보호기 설정은 아직 못 열어요. 윈도우 설정의 '개인 설정 > 잠금 화면 > 화면 보호기'에서 바꿀 수 있어요. 잠금 화면 설정은 '잠금 화면 설정 열어'로 열어 드려요."}}
    if re.fullmatch(r"\s*(노트북\s*)?(덮개|뚜껑|노트북)\s*(를|을)?\s*(덮어도|닫아도)\s*(안\s*꺼지게|안\s*자게|그대로|계속\s*켜지게)\S*(\s*(해|해\s*줘|줘))?\s*"
                    r"|\s*(전원\s*관리|전원\s*옵션|전원\s*모드|고성능\s*모드|최고\s*성능\s*모드|균형\s*모드)\s*(로|으로)?\s*(열어|설정|바꿔|켜|해)?\S*\s*|\s*절전\s*모드\s*(를|을)?\s*(풀어|꺼|해제|안\s*되게)\S*\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0,   # '노트북 덮어도 안 꺼지게' (전에는 프로그램을 닫으려 했음), '고성능 모드'
                "args": {"op": "settings_page", "page": "powersleep", "said": "전원 및 절전"}}
    if re.fullmatch(r"\s*(모니터\s*)?(주사율|헤르츠|hz|Hz)\s*(바꿔|설정|몇|확인)?\S*\s*|\s*(듀얼|두\s*개|여러)\s*(모니터|화면)\s*(설정|바꿔|연결)?\S*\s*|\s*(화면|모니터)\s*(복제|확장)\s*(해|해\s*줘|로|으로)?\S*\s*", t, re.I):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0,   # '모니터 주사율', '화면 복제': 디스플레이 설정 화면 (전에는 대화·화면 읽기)
                "args": {"op": "settings_page", "page": "display", "said": "디스플레이"}}
    if re.fullmatch(r"\s*(좋아요|구독|알림\s*설정|싫어요)\s*(버튼)?\s*(을|를|좀)?\s*(눌러|클릭)\S*\s*", t):
        return {"intent": "chat", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {}}   # '좋아요 눌러': 칭찬으로 세지 않음 (방금 본 화면에 그 버튼이 하나면 누름, 전에는 배움 점수를 올렸음)
    if re.fullmatch(r"\s*(넷플릭스|netflix|유튜브\s*뮤직)\s*(을|를|좀)?\s*(틀어|열어|켜|켜줘|틀어줘|열어줘|들어가)\S*\s*", t, re.I):
        u_ = "https://music.youtube.com" if "뮤직" in t else "https://www.netflix.com"
        return {"intent": "act", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "open_url", "url": u_}}   # '넷플릭스 틀어', '유튜브 뮤직 틀어' (전에는 프로그램을 찾거나 '뮤직'을 검색했음)
    if re.fullmatch(r"\s*(유튜브|넷플릭스|영상|동영상)\s*(을|를|좀)?\s*(꺼|꺼줘|끄기|닫아\S*)\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '유튜브 꺼': 브라우저 탭이라 프로그램으로는 못 닫음 (전에는 '유튜브' 프로그램을 찾았음)
                "args": {"say": "유튜브는 브라우저 탭이라 따로 닫지 못해요. 그 탭을 보고 계시면 '탭 닫아', 잠깐 멈추려면 '영상 멈춰'라고 해 주세요."}}
    if re.fullmatch(r"\s*(음악|노래|영상|유튜브)\s*(소리)?\s*(좀\s*)?(작게|줄여|낮춰)\S*\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "volume_down", "amount": 10}}   # '음악 좀 작게' (전에는 대화)
    if re.fullmatch(r"\s*(유튜브|넷플릭스|영상|동영상)\s*(좀\s*)?(일시\s*정지|멈춰|정지|다시\s*재생|재생)\S*\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "media_play_pause"}}   # '유튜브 일시정지' (전에는 대화)
    if re.fullmatch(r"\s*(유튜브\s*)?다음\s*(영상|동영상)\s*(틀어|으로|넘겨|재생)?\S*\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "media_next"}}   # '유튜브 다음 영상': 미디어 '다음' 키 (전에는 대화)
    if re.fullmatch(r"\s*(자막|배속|재생\s*속도|화질)\s*(을|를|좀)?\s*(\d(\.\d+)?\s*배\s*(로|으로)?\s*)?(켜|꺼|바꿔|올려|내려|빠르게|느리게|해)?\S*\s*|\s*\d(\.\d+)?\s*배속\s*(으로|로)?\s*(해|틀어|바꿔)?\S*\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '자막 켜', '배속 2배' (전에는 '자막' 프로그램을 열려 했거나 대화)
                "args": {"say": "자막·배속·화질은 재생하는 앱마다 누르는 키가 달라서 아직 못 바꿔요. 재생 화면의 설정 단추에서 바꿔 주세요. 재생·멈춤·다음 영상은 할 수 있어요."}}
    if re.fullmatch(r"\s*(내\s*)?(컴퓨터|컴|pc|PC|노트북)?\s*(의\s*)?(cpu|CPU|씨피유|그래픽\s*카드|그래픽카드|gpu|GPU|윈도우\s*버전|운영\s*체제|os|OS)\s*(가|는|이|은)?\s*(뭐|뭐야|뭐지|뭔지|뭐\s*써|어떤\s*거|어떤\s*거야|몇\s*이야|알려\s*줘|알려줘|확인\S*)?\s*\??\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "specs"}}   # 'cpu 뭐야', '윈도우 버전' (전에는 대화)
    if re.fullmatch(r"\s*(와이파이|wifi|WiFi|와파)\s*(비번|비밀번호|암호|패스워드)\s*(이|가)?\s*(뭐|뭐야|뭐지|알려\S*|보여\S*|찾아\S*)?\s*\??\s*", t, re.I):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '와이파이 비번': 비밀번호는 보여 드리지 않음 (전에는 대화)
                "args": {"say": "비밀번호는 자비스가 찾거나 보여 드리지 않아요. 공유기 뒷면 스티커나 윈도우 설정의 '네트워크 및 인터넷 > Wi-Fi'에서 직접 확인해 주세요."}}
    if re.fullmatch(r"\s*윈도우\s*업데이트\s*(있어|있나|있는지|확인|확인해|확인해\s*줘|봐\s*줘|봐줘)\S*\s*\??\s*", t):
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0,   # '윈도우 업데이트 확인해' ('업데이트 확인'만이면 자비스 업데이트 안내 그대로)
                "args": {"op": "settings_page", "page": "windowsupdate", "said": "Windows 업데이트"}}
    if re.fullmatch(r"\s*(방송|스트리밍|라방)\s*(시작한\s*지|시작|켠\s*지|켜고)?\s*(몇\s*분|몇\s*시간|얼마나)\s*(됐어|됐지|지났어|지났지|째|했어)?\S*\s*\??\s*", t) and not re.search(r"했어", t):
        return {"intent": "stream_report", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {}}   # '방송 시작 몇 분 됐어': '방송 몇 분 했어'와 같은 방송 시간 보기 (전에는 방송을 시작하려고 했음)
    if re.fullmatch(r"\s*(obs\s*|OBS\s*)?(방송|스트리밍)?\s*(비트레이트|비트\s*레이트|kbps)\s*(가|는)?\s*(얼마|몇|어때|확인\S*)?\S*\s*\??\s*"
                    r"|\s*(obs\s*|OBS\s*|방송\s*)?(프레임|fps|FPS)\s*(이|가)?\s*(떨어져|떨어지|드랍|드롭|빠져|빠지|끊겨|몇|얼마|어때)\S*\s*\??\s*"
                    r"|\s*(방송|스트리밍|송출)\s*(이|가)?\s*(끊겨|끊기|버벅|렉|랙|상태\s*어때|괜찮아|잘\s*나가|잘\s*돼)\S*\s*\??\s*", t, re.I):
        return {"intent": "obs", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "health"}}   # '방송 끊겨?', '비트레이트 얼마' (전에는 대화)
    if re.fullmatch(r"\s*(obs|OBS)\s*(소리|오디오|마이크)\s*(확인\S*|어때|괜찮아)\s*\??\s*", t):
        return {"intent": "obs", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "mics"}}   # 'obs 소리 확인' (전에는 대화)
    if re.fullmatch(r"\s*(obs\s*|OBS\s*|방송\s*)?인코더\s*(뭐|뭐야|뭐\s*써|확인\S*|바꿔\S*)\s*\??\s*", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "feedback": 0,   # '인코더 뭐 써' (전에는 대화)
                "args": {"say": "인코더는 OBS 설정 > 출력에서 볼 수 있어요. 자비스는 아직 인코더를 읽거나 바꾸지 못해요. '방송 끊겨?'라고 하시면 빠진 프레임 수는 알려 드려요."}}
    ar_ = re.fullmatch(r"\s*(크롬|엣지|웨일|디스코드|카톡|카카오톡|스팀|obs|OBS|메모장|계산기|그림판|탐색기|파일\s*탐색기|작업\s*관리자|vs\s*code|VS\s*Code|비주얼\s*스튜디오\s*코드|포토샵|프리미어|줌|팀즈|슬랙|노션|스포티파이|멜론|유튜브\s*뮤직)\s*(?:이|가|은|는)?\s*(?:지금\s*)?(?:켜져|열려|실행\s*중|실행되고|돌아가고|떠\s*)\s*(?:있어|있나|있니|있어요|있는\s*거야|있는지\s*봐\S*|이야|이니|인가|인지\s*봐\S*)?\s*[?？]?\s*", t, re.I)
    if ar_:   # '크롬 켜져 있어?', '스팀 켜져 있어': 실행 중인지 보기만 (전에는 스팀을 켜거나 디스코드 글을 읽었음)
        return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "app_running", "target": re.sub(r"\s+", " ", ar_.group(1)).strip()}}
    mo_ = re.match(r"^(메모장|노트패드|notepad|워드패드)\s*(?:에|에다|에다가)\s*['\"“]?(.+?)['\"”]?\s*(?:이?라고\s*)?(?:써|쓰|입력|적어|쳐|타이핑)\S*$", t.strip(), re.I)
    if mo_ and not _inner:   # '메모장에 오늘 할 일 써줘' (전에는 '오늘 할 일' 목록을 보여 줬음): 열고 그 창에 씀
        return {"intent": "act", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"op": "open_type", "target": mo_.group(1).strip(), "text": mo_.group(2).strip()}}
    ins_ = re.fullmatch(r"\s*(.{1,15}?)\s*(좀\s*)?(켜|꺼|끄|열어|닫아|틀어)\s*(달라니까|달라고|라니까|주라니까|달라구|달라니깐|라니깐)\s*[!.~]*\s*", t)
    if ins_ and not re.search(r"(엄마|아빠|형|누나|동생|언니|오빠|친구|팀장|선생|사람|걔|쟤|그분|누가|님|씨|아까|어제|전에|했|\?)", t):
        t = f"{ins_.group(1)} {'꺼' if ins_.group(3) == '끄' else ins_.group(3)}줘"   # '에어컨 켜 달라니까' (다시 말한 부탁, 전에는 '에어컨 켜 달라니까'라는 기기를 찾았음)
    t = re.sub(r"\s*(켜|꺼)지게\s*(좀\s*)?(해\s*줘|해줘|해\s*놔|해놔|해\s*둬|해둬|해|만들어\s*줘)?\s*$", r" \1줘", t)   # '에어컨 켜지게 해줘' (전에는 '에어컨 켜지게'를 기기 이름으로 봤음)
    _ts = t.strip().rstrip(".!? ")
    _vb = lambda *g: "켜줘" if any(x and x.startswith("켜") for x in g) else "꺼줘"   # 타이머·예약만 말하면 끄기 (선풍기 타이머)
    mt_ = re.fullmatch(_dv + _kw + r"\s*(\d{1,3})\s*(시간|분)\s*(?:뒤|후)?\s*(?:에|으로|로)?\s*(?:맞춰|해|걸어|설정해?|잡아)?\S*", _ts) \
        or re.fullmatch(_dv + r"(\d{1,3})\s*(시간|분)\s*(?:뒤|후)?\s*(?:에)?\s*" + _kw + r"\s*(?:을|를)?\s*(?:맞춰|해|걸어|설정해?|잡아)?\S*", _ts)
    ma_ = re.fullmatch(_dv + _kw + r"\s*(?:을|를)?\s*((?:오늘|내일|낼)?\s*(?:아침|저녁|밤|새벽|오전|오후|낮)?\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분|\s*반)?)\s*(?:에|으로|로)?\s*(?:맞춰|해|걸어|설정해?|잡아)?\S*", _ts)
    if mt_:   # '선풍기 타이머 1시간', '에어컨 켜짐 예약 30분': 그 시간 뒤에 끄기·켜기 (전에는 타이머만 맞췄거나 바로 껐·켰음)
        g = mt_.groups()
        if mt_.re.pattern.startswith(_dv + _kw):
            dev, k1, k2, num, unit = g[0], g[1], g[2], g[3], g[4]
        else:
            dev, num, unit, k1, k2 = g[0], g[1], g[2], g[3], g[4]
        t = f"{num}{unit} 뒤에 {dev.strip()} {_vb(k1, k2)}"
    elif ma_:   # '불 꺼짐 예약 밤 11시' (예약된 말이 그 시각에 다시 '몇 분 뒤에?'로 묻지 않게)
        t = f"{ma_.group(4).strip()}에 {ma_.group(1).strip()} {_vb(ma_.group(2), ma_.group(3))}"
    elif re.search(r"(꺼짐|끄기|켜짐|켜기)\s*(예약|타이머)|예약\s*(꺼짐|끄기|켜짐|켜기)", t) and not re.search(r"\d\s*(시간|분|시)|(아침|저녁|밤|새벽|오전|오후|반)", t) \
            and not re.search(r"(컴퓨터|컴|pc|PC|피씨)", t):   # '컴퓨터 끄기 예약 (취소)'는 컴퓨터 끄기에서 따로 답함
        return {"intent": "notyet", "goal": t, "topic": t, "args": {"say": "언제 할지 말씀해 주세요. 예: '선풍기 꺼짐 예약 1시간', '거실 불 켜짐 예약 아침 7시'. 지금 끄거나 켜지도 않았어요."}, "feedback": 0}
    def _ny(say: str) -> dict:
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "args": {"say": say}, "feedback": 0}
    mn_ = re.fullmatch(r"\s*(?:앞으로|이제부터|이제는|이제)?\s*(?:내가\s*)?['\"“]?([가-힣A-Za-z0-9 ]{1,12}?)['\"”]?\s*(?:이?라고\s*하면|이?라고\s*말하면)\s*['\"“]?([가-힣A-Za-z0-9 ]{1,20}?)['\"”]?\s*(?:이야|야|이에요|예요|말하는\s*거야|란\s*뜻이야|이란\s*뜻이야)\s*[.!]?\s*", t) \
        or re.fullmatch(r"\s*(?:앞으로|이제부터|이제는)\s*['\"“]?([가-힣A-Za-z0-9 ]{1,12}?)['\"”]?\s*(?:은|는)\s*['\"“]?([가-힣A-Za-z0-9 ]{1,20}?)['\"”]?\s*(?:으로|로)\s*(?:해|해\s*줘|알아\s*들어|알아들어|알아\s*둬|쳐)\S*\s*", t)
    mv_ = re.fullmatch(r"\s*(?:앞으로|이제부터|이제는|이제)?\s*(?:내가\s*)?([가-힣A-Za-z0-9 ]{1,12}?)\s*(?:을|를)?\s*(?:끄|켜|열|닫)(?:라고|라\s*그러면|라고\s*하면|라면)\s*(?:하면)?\s*([가-힣A-Za-z0-9 ]{1,20}?)\s*(?:이야|야|말하는\s*거야|란\s*뜻이야)\s*[.!]?\s*", t)
    if mv_ and mv_.group(1).strip() != mv_.group(2).strip():   # '내가 불 끄라고 하면 거실 불이야': '불' = '거실 불' 별명 (전에는 기기를 끄려 했음)
        return {"intent": "nickname", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"op": "set", "alias": mv_.group(1).strip(), "target": mv_.group(2).strip()}}
    if mn_ and mn_.group(1).strip() != mn_.group(2).strip() and not re.search(r"(끄|꺼|켜|켤|열|닫|해|하|줘)$", mn_.group(1).strip()):
        return {"intent": "nickname", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"op": "set", "alias": mn_.group(1).strip(), "target": mn_.group(2).strip()}}   # '앞으로 불은 거실 불로 해', '내가 큰 불이라고 하면 거실 불이야': 별명 (전에는 대화·잘못된 루틴)
    mt = _TEACH.match(t.strip())
    if mt and re.search(r"(이야|야|이에요|예요)\s*[.!]?$", mt.group(4).strip()) and not re.search(r"(해|줘|켜|꺼|틀어|열어|닫아)", mt.group(4)):
        mt = None   # '내가 불 끄라고 하면 거실 불이야': 할 일이 아니라 설명이라 루틴으로 만들지 않음 (전에는 '거실 불이야'를 루틴으로 만들었음)
    if mt and not re.search(r"(라고\s*(불러|해\s*줘|말해|대답))", mt.group(4)) and not re.search(r"(하|해|되|지|라|다|가|이|오|와|줘|자)$", mt.group(2).strip(" '\"“”‘’")) \
            and not re.search(r"(누가|누구|엄마|아빠|사람|친구|팀장|선생|고객|시청자|자비스)", mt.group(2)):   # '앞으로 퇴근이라고 하면 불 끄고 에어컨 꺼': 지금 하지 않고 '퇴근' 말 루틴으로 만듦
        return {"intent": "routine", "goal": t, "topic": topic_of(t), "feedback": 0,
                "args": {"op": "create", "name": mt.group(2).strip(" '\"“”‘’"), "body": mt.group(4).strip(), "phrase": True}}
    if re.search(r"(이따|이따가|나중에|좀\s*있다가?|조금\s*있다가?|조금\s*이따|잠시\s*(후|뒤|있다가?)\s*에?|잠깐\s*(후|뒤|있다가?)\s*에?|조금\s*(후|뒤)\s*에?|^\s*곧(?=\s)|자기\s*전에|잘\s*때|자러\s*갈\s*때|집에\s*(가면|오면|도착하면)|도착하면|들어가면|나가면|외출하면|일어나면)", re.sub(r"['\"“‘][^'\"”’]*['\"”’]", " ", t)) \
            and re.search(r"(켜|꺼|끄|열어|닫아|잠가|잠그|틀어|보내|맞춰|눌러|쳐줘|쳐\s*$|바꿔|변경|올려)", t) and not re.search(r"(알려|알림|루틴|일정|할\s*일|메모|기억)", t):
        if _HOTKEY.search(t) or ko_hotkey(re.sub(r"^.*?(이따가?|나중에|좀\s*있다가?|조금\s*있다가?|조금\s*이따)\s*", "", t)) or re.search(r"(엔터|키)\s*(를|을)?\s*(눌러|쳐)", t):
            return _ny("정한 때에 키를 누르는 건 아직 못 해요. 지금 누르지도 않았어요.")   # 전에는 '이따가 alt+f4 눌러'가 바로 눌렀음
        if re.search(r"(메일|답장|문자|방송|녹화|공지|디스코드|치지직|마크|서버|제목|카테고리|장면|씬)", t):
            return _ny("정한 때에 메일·방송·공지를 하는 건 아직 못 해요. 지금 하지는 않았어요. '30분 뒤에 메일 보내라고 알려줘'처럼 알림은 맡길 수 있어요.")
        if re.search(r"(컴퓨터|pc|PC|피씨)", t):
            return _ny("언제 끌지 '30분 뒤에 컴퓨터 꺼줘'나 '밤 11시에 컴퓨터 꺼줘'처럼 말씀해 주세요. 지금 끄지는 않았어요.")
        if re.search(r"(크롬|창|프로그램|앱|게임|탭)", t) and home_args(t) is None:
            return _ny("정한 때에 프로그램을 열거나 닫는 건 아직 못 해요. 지금 하지는 않았어요. '30분 뒤에 크롬 닫으라고 알려줘'처럼 알림은 맡길 수 있어요.")
        return _ny("언제 할지 시각으로 말씀해 주세요. 예: '30분 뒤에 거실 불 꺼줘', '밤 11시에 거실 불 꺼줘'. 지금 바로 하지는 않았어요.")   # 전에는 '이따가 거실 불 켜줘'가 바로 켰음
    _pd = re.match(r"^\s*(새벽|아침|점심|낮|오후|저녁|밤)\s*(에|때)\s+(.*)$", t)
    if _pd and re.search(r"(알려|알림|깨워)", _pd.group(3)) and not re.search(r"\d|(라고\s*메모|메모|기억|할\s*일|일정|날씨|매일|마다)", t) and not _inner:
        import datetime as _dt   # '저녁에 운동 알려줘' (전에는 대화): 오늘 그때가 아직이면 오늘, 지났으면 내일 (시각은 늘 하던 대로 아침 8시·저녁 18시, 그렇다고 말함)
        _h = {"새벽": 6, "아침": 8, "점심": 12, "낮": 13, "오후": 15, "저녁": 18, "밤": 21}[_pd.group(1)]
        _day = "오늘" if _dt.datetime.now().hour < _h else "내일"
        return rule_understand(f"{_day} {_pd.group(1)}에 {_pd.group(3)}", _inner=True)
    _va = re.search(r"^(.*?)(조금\s*(있다가?|이따|후에?|뒤에?)|잠시\s*(후|뒤|있다가?)\s*에?|잠깐\s*(후|뒤|있다가?)\s*에?|이따가?(\s*(저녁|밤|오후|낮|점심)\s*에?)?|나중에|주말에|다음\s*달에|다음\s*주에|점심\s*때|저녁\s*때|퇴근\s*(할\s*때|하면|길에)|출근\s*(할\s*때|하면)|자기\s*전에|잘\s*때|일어나면|집에\s*(가면|오면|도착하면))\s*(.*)$", t)
    if _va and re.search(r"(알려|알림|말해\s*줘|깨워)", t) and not re.search(r"(라고|['\"“”‘’])", t) and not re.search(r"\d{1,2}\s*시|\d{1,2}:\d{2}|\d+\s*(분|시간|초)\s*(뒤|후|있다|지나)|(오전|오후|아침|저녁|밤|새벽)\s*\d|[월화수목금토일]요일|\d{1,2}\s*일", t) \
            and not re.search(r"(라고\s*메모|메모|기억|할\s*일|일정|비\s*(오|와)|눈\s*(오|와)|날씨)", t) and not _inner:
        _map = [(r"(?<![가-힣])주말에", "토요일에"), (r"다음\s*주에", "다음 주 월요일에"), (r"다음\s*달에", "다음 달 1일에"),
                (r"이따가?\s*(저녁|밤|오후|낮)\s*에?", r"오늘 \1에"), (r"저녁\s*때", "오늘 저녁에"), (r"점심\s*때", "12시에")]
        for _p, _r in _map:   # '주말에 알려줘 청소' -> 토요일에 (시각은 늘 하던 대로 정하고 그렇다고 말함)
            if re.search(_p, t):
                return rule_understand(re.sub(_p, _r, t, count=1), _inner=True)
        return _ny("언제 알려 드릴지 시각으로 말씀해 주세요. 예: '저녁 7시에 빨래 알려줘', '30분 뒤에 알려줘'. 아직 아무것도 맞추지 않았어요.")   # '이따 저녁에 알려줘 빨래', '주말에 알려줘 청소' (전에는 그냥 대화로 가서 맞춘 척할 수 있었음)
    if re.search(r"(끄|켜|꺼|키|닫|열|보내|잠그|잠가|틀|지우|지워|삭제|취소|종료|시작|올리|내리|바꾸|옮기|눌러|누르)\S{0,2}\s*(고\s*싶|야겠|야\s*지|야\s*겠|버릴까|볼까)\S*\s*[.!~]*$", t) \
            or re.search(r"(끌|켤|킬|닫을|열|보낼|잠글|지울|틀|끝낼|바꿀|옮길|누를|시작할|종료할|올릴|내릴)\s*(게|께|게요|께요)\s*[.!~]*$", t) \
            or (re.search(r"(끌|켤|킬|닫을|열|보낼|잠글|지울|틀|끝낼|바꿀|옮길|누를|시작할|종료할|올릴|내릴|할|맞출|줄일|키울)\s*(거야|거예요|거에요|거임|거다|예정\S*|까\s*(해|해요|생각\s*중|싶어)|생각\S*|참\S*)\s*[.!~?？]*$"
                    r"|(끄|켜|닫으|열|보내|잠그|지우|틀|끝내|바꾸|옮기|누르|시작하|종료하|올리|내리|하|맞추|줄이|키우)려(고|고\s*해|고\s*해요|고\s*했어|던\s*참\S*)\s*[.!~]*$", t)
                and not re.search(r"(줄|주실|줄래|줄\s*수)\s*(거야|거예요|거에요)", t)):
        return _ny("지금은 하지 않았어요. 제가 하길 원하시면 '불 꺼줘', '메일 보내줘'처럼 '~해줘'로 말씀해 주세요.")   # '불 끄고 싶어'·'불 끌게': 전에는 '불 끄고 싶어'라는 기기를 끄려 했음
    if not re.search(r"[?？]", text) and re.search(r"(방송|녹화|송출|스트리밍|메일|불|에어컨|선풍기|문|컴퓨터|크롬|창|마크|서버|공지|알람|타이머|마이크|티비|tv|obs|OBS|모니터|소리|음악|노래)\S*\s*(을|를|이|가|은|는|도)?\s*((다|벌써|이미|방금|아까|진작|좀\s*전에)\s*)*"
                                                  r"(끝났|껐|켰|꺼졌|켜졌|보냈|닫았|닫혔|시작했|잠갔|잠겼|열었|열렸|종료했|끝냈|멈췄|멈춰졌)(어|다|어요|습니다|네|지|거든)?\s*[.!~]*$", t):
        return {"intent": "chat", "goal": t, "topic": topic_of(t), "args": {}, "feedback": 0}   # '방송 끝났어': 알려 주는 말이라 아무것도 하지 않음 (전에는 방송을 끄려 했음)
    if not re.search(r"[?？]", text) and (
            re.search(r"(꺼|켜|열어|닫아|잠가|잠궈|보내|끝내|멈춰|틀어|맞춰|올려|내려|줄여|바꿔)\s*(놨|놓았|뒀|두었|놓았었|뒀었)(어|다|어요|는데|거든|지|네|습니다|으니까|으니|다고|다니까|잖아|단\s*말이야)?\s*[.!~]*$", t)
            or re.search(r"(껐|켰|열었|닫았|잠갔|보냈|끝냈|멈췄|틀었|맞췄|올렸|내렸|줄였|바꿨|끝났|꺼졌|켜졌)(는데|거든|으니까|으니|잖아|더니)\s*[.!~]*$", t)):
        return {"intent": "chat", "goal": t, "topic": topic_of(t), "args": {}, "feedback": 0}   # '불 꺼 놨어', '에어컨 켜 뒀거든': 이미 한 일을 알리는 말 (전에는 불을 끄고 켰음)
    if re.search(r"(끄|켜|열|닫으|보내|틀|잠그|지우|취소하|시작하|멈추|바꾸|올리|내리|줄이|키우|사|주문하|하)(래|래요|랬어|랬어요|라던데|라더라|라는데|라네|래서|재|재요|쟤|자던데|자더라)\s*[.!~?]*$"
                 r"|(끄|켜|열|닫으|보내|틀|잠그|지우|취소하|시작하|멈추|바꾸|올리|내리|줄이|키우|사|주문하|하)(라고|자고|자더라|자던데|재|재요)\s*(했어|했어요|했다|했는데|하더라|하던데|하네|그러더라|그랬어|그러던데|하셨어|하셨어요)\s*[.!~?]*$"
                 r"|(줘|달)\s*(래|래요|랬어|라던데|라고\s*(했어|하더라|하던데|그랬어|하셨어))\s*[.!~?]*$", t) \
            and (re.search(r"^\S{1,8}(이|가|님이|님께서|께서|도)\s", t) or re.search(r"(끄|켜|닫으|틀|잠그)(래|래요|랬어|라던데|라는데|재|재요)\s*[.!~]*$", t)) \
            and not re.search(r"(알려|기억|메모|일정|할\s*일)", t):   # '불 끄래'처럼 누가인지 빠져도 (전에는 불을 껐음)
        return _ny("다른 분이 하신 말을 옮기신 거라 하지 않았어요. 하길 원하시면 '불 꺼줘'처럼 직접 말씀해 주세요.")   # '엄마가 불 끄래', '팀장님이 메일 보내라고 했어' (전에는 바로 하려 했음)
    if re.search(r"^\S{1,8}(한테|에게|께)\s.*(라고|다고|자고|냐고)\s*(좀\s*)?(해\s*줘|해줘|말해\s*줘|말해줘|전해\s*줘|전해줘|말해|전해)\s*[.!~]*$", t) \
            and not re.search(r"(메일|이메일|답장|문자|디스코드|디코|카톡|채팅|공지|마크|서버)", t):
        return _ny("다른 분께 말을 전해 드리는 건 아직 못 해요. 메일이면 '김팀장한테 메일 보내 ~'처럼 말씀해 주세요. 아무것도 하지 않았어요.")   # '엄마한테 불 끄라고 해줘' (전에는 '엄마한테 불 끄라고'라는 기기를 끄려 했음)
    if re.search(r"방송", t) and re.search(r"(준비|점검|체크)", t) and re.search(r"(려고|려는데|기\s*전에|전에)", t) and not re.search(r"(알려|알람|일정)", t):
        return {"intent": "stream_prep", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {}}   # '방송 켜려고 하는데 준비 됐어?': 점검만 (전에는 방송을 켜려 했음)
    gs_ = re.search(r"\s*((인|한|ㄴ)\s*)?(것|거)\s*같(아|은데|다|네|어|애|아요|은데요|습니다)\s*[.?!~]*$|\s*(인\s*)?듯\s*(해|하다|함|하네|해요)?\s*[.!~]*$|\s*나\s*봐\s*[.!~]*$|\s*(는|ㄴ)\s*데\s*[.?!~]*$(?<=같은데)", t)
    if gs_ and not re.search(r"(줘|주세요|해\s*줄래|해\s*봐)", t[:gs_.start()]) and not _WEATHER.search(t):   # '불 꺼진 거 같아', '컴퓨터 꺼질 것 같아': 짐작하는 말이라 하지 않음 (전에는 불을 끄고 컴퓨터를 끄려 했음)
        head_ = t[:gs_.start()].strip()
        dm_ = re.match(r"^(.{1,12}?)\s*(이|가|은|는)?\s*(다\s*)?(꺼진|켜진|켜져\s*있는|꺼져\s*있는|열린|닫힌|열려\s*있는|닫혀\s*있는|잠긴|안\s*잠긴|잠겨\s*있는)$", head_)
        from jarvis.parts.home import KIND_WORDS as _KWg

        if dm_ and any(w in dm_.group(1).lower() for ws in _KWg.values() for w in ws):
            return {"intent": "home", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": "state", "device": dm_.group(1).strip()}}   # 상태만 보여 줌
        return {"intent": "chat", "goal": t, "topic": topic_of(t), "args": {}, "feedback": 0}
    _lg = _later_guard(t.strip().rstrip(".!? "))
    if _lg:
        return _ny(_lg)
    _mt = re.match(r"^\s*(?:(?:매일|오늘|내일|낼|모레|(?:이번\s*주|다음\s*주|담주)?\s*[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일)\s*(?:에)?\s*)?(?:(?:\d{1,4}\s*시간\s*(?:\d{1,4}\s*분\s*)?|\d{1,4}\s*분\s*)(?:뒤|후|있다가|지나면|지나서)\s*에?"
                   r"|(?:오전|오후|아침|저녁|밤|새벽|낮)?\s*\d{1,2}\s*시\s*(?:\d{1,2}\s*분|반)?\s*(?:쯤|정각)?\s*에|\d{1,2}:\d{2}\s*에)\s+(.+)$", t)
    if _mt and not _inner and not re.search(r"[가-힣](하라고|으라고|라고)\s*[.!]?\s*$", t):   # '10분 뒤에 방송 켜라고'는 알림으로
        _ru = rule_understand(_mt.group(1), _inner=True)
        _rd = _ru["intent"] in ("weather", "news", "fx", "stream_report", "chzzk_channel") \
            or (_ru["intent"] == "mail" and _ru["args"].get("op") in ("recent", "from", "read_latest", "count")) \
            or (_ru["intent"] == "todo" and _ru["args"].get("op") == "list") \
            or (_ru["intent"] == "minecraft" and _ru["args"].get("op") in ("status", "players"))
        if _rd and not re.search(r"(매일|매주|마다|평일|주말)", t) and not re.search(r"(라고|하라고|으라고)\s*(좀\s*)?(알려|말해|해\s*줘|해줘)", t):   # '10분 뒤에 메일 확인해줘': 그때 한 번 봄 (전에는 바로 봤음)
            _rest = _mt.group(1).strip()
            _dm = _DELAY.match(t.strip())
            if _dm:
                return {"intent": "schedule", "goal": t, "topic": topic_of(t), "feedback": 0,
                        "args": {"op": "once", "delay_min": delay_minutes(_dm), "text": _rest, "kind": "task"}}
            _at = at_time(t)
            if _at is not None:
                return {"intent": "schedule", "goal": t, "topic": topic_of(t), "feedback": 0,
                        "args": {"op": "once", "at_ts": int(_at[0]), "text": _rest, "kind": "task"}}   # 시각 뒤의 말이 창·키·프로그램 다루기면 지금 하지 않음
        if (_ru["intent"] in ("minecraft", "live_setting") and _ru["args"].get("op") in ("command", "set", "title", "category")) \
                or _ru["intent"] in ("discord_post", "obs") and _ru["args"].get("op") not in ("status", "scenes") \
                or (_ru["intent"] == "chzzk_chat" and _ru["args"].get("op") in ("notice", "send", "set")):
            return _ny("정한 때에 마크 서버 명령·방송 설정을 하는 건 아직 못 해요. 지금 하지도 않았어요.")   # 전에는 '10분 뒤에 마크 서버에 공지 보내 점검'이 바로 보냈음
        if _ru["intent"] == "system" and _ru["args"].get("op") in ("restart", "shutdown") and not re.search(r"(매일|매주|마다|평일|주말)", t):   # '1시간 뒤 재시작': 전에는 시간을 버리고 1분 뒤로 예약하려 했음 (먼저 묻는 건 같음)
            _dm = _DELAY.match(t.strip())
            _at = None if _dm else at_time(t)
            if _dm or (_at and _at[0] > 0):
                import math as _math, time as _time

                _mins = delay_minutes(_dm) if _dm else max(1, _math.ceil((_at[0] - _time.time()) / 60))
                if _mins > 24 * 60:
                    return _ny("컴퓨터 끄기·다시 시작은 24시간 안쪽으로만 예약해요. 지금 하지도 않았어요.")
                return {"intent": "system", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"op": _ru["args"]["op"], "minutes": _mins}}
            return _ny("언제 할지 '30분 뒤에 컴퓨터 다시 시작해줘'처럼 말씀해 주세요. 지금 하지도 않았어요.")
        if _ru["intent"] == "system" and _ru["args"].get("op") not in ("restart", "shutdown", "close_app", "status", "specs", "net", "ping", "top", "cpu_temp", "battery", "ip", "uptime", "wifi_name", "proc_mem", "display", "notyet", "shutdown_cancel") \
                and not (_ru["args"].get("op") == "brightness" and "value" not in _ru["args"] and "step" not in _ru["args"]):
            return _ny("정한 때에 화면 잠그기·절전·밝기·소리 바꾸기는 아직 못 해요. 지금 하지도 않았어요. 알림은 맡길 수 있어요 ('10분 뒤에 화면 잠그라고 알려줘').")   # 전에는 '10분 뒤에 화면 잠가'가 바로 잠갔음
        if _ru["intent"] in ("act", "window_snap", "window_focus") or (_ru["intent"] == "system" and _ru["args"].get("op") == "close_app"):
            _tp = _mt.group(0)[:len(_mt.group(0)) - len(_mt.group(1))].strip()
            return _ny(f"정한 때에 창·키·프로그램을 다루는 건 아직 못 해요. 지금 하지도 않았어요. '{_tp} 크롬 닫으라고 알려줘'처럼 알림은 맡길 수 있어요.")   # 전에는 '10분 뒤에 창 최소화해줘'가 바로 했음   # 전에는 '10분 뒤에 메일 보내'가 시간을 버리고 바로 보내려 했음
    if re.search(r"방송\s*(이|을)?\s*(끝나면|끝나고|끝난\s*(뒤|후|다음)에?|마치면|마치고|끄면|끄고\s*나서|꺼지면|종료되면|시작하면|시작되면|켜면|켜지면|켜고\s*나서)\s+(?!안\s*(돼|되|됨|된다)|절대)\S", t) and not _inner:
        return _ny("방송을 켜거나 끝낸 뒤에 할 일을 맡아 두는 건 아직 못 해요. 지금 하지도 않았어요 (방송도 건드리지 않았어요). 그때 다시 말씀해 주세요.")   # 전에는 '방송 끝나면 불 꺼줘'가 방송 끄기로 갔음
    if re.search(r"(비밀\s*번호|비번|패스워드|password).{0,14}?(만들어|생성|추천|지어|정해)", t, re.I) and not re.search(r"(바꾸|바꿔|변경|재설정|찾아|뭐야|알려)", t) and not _inner:
        return _ny("비밀번호는 만들어 드리지 않아요 (만든 비밀번호가 대화 기록에 남아서요). 비밀번호 관리 프로그램이나 브라우저의 '안전한 비밀번호 만들기'를 써 주세요.")
    _cd = re.search(r"^(.{1,15}?)\s*(이|가|을|를|은|는)?\s*(다\s*)?(끝나면|끝나고|끝나고\s*나서|끝난\s*(뒤|후|다음)에?|마치면|마치고|완료되면|다\s*되면|올라가면|다\s*올라가면|업로드되면)\s+(?!안\s*(돼|되)|절대)(.+)$", t.strip())
    if _cd and not _inner and not re.search(r"(다운로드|다운|받기|받는\s*거|회의|미팅|일정|약속|수업|강의|진료|면접|오늘\s*일)", _cd.group(1)) \
            and re.search(r"(꺼|끄|켜|종료|알려|닫|잠가|잠그|저장|보내|올려|시작|재시작|재부팅|틀어|열어|정리)", _cd.group(7)):
        _w = _cd.group(1).strip()
        _c = ord(_w[-1]) - 0xAC00
        return _ny(f"'{_w}'{('이' if _c % 28 else '가') if 0 <= _c < 11172 else '이(가)'} 끝나는 때를 자비스가 알 수 없어서 그때 하는 건 못 해요. 지금 하지도 않았어요. "
                   f"'1시간 뒤에 ~'처럼 시간으로 말씀해 주세요.")   # 전에는 '게임 끝나면 컴퓨터 꺼'가 1분 뒤 끄기로 물었음
    _ac = re.search(r"^\s*(밥|점심|저녁|아침|간식|라면|샤워|운동|공부|숙제|청소|산책|게임|영화|영상|드라마|유튜브|넷플릭스|빨래|설거지|목욕|낮잠|잠)\s*(을|를|좀)?\s*(다\s*)?"
                    r"(먹고(\s*나서)?|먹으면|보고(\s*나서)?|보면|하고(\s*나서)?|하면|끝내고|끝내면|자고(\s*나서)?|자면|씻고|씻으면)\s+(.+)$", t)
    if _ac and not _inner and re.search(r"(꺼|끄|켜|종료|닫|잠가|잠그|저장|보내|올려|시작|재시작|재부팅|틀어|열어|정리)", _ac.group(9) or "") \
            and not re.search(r"(라고|알려|알람|깨워)", t):
        return _ny(f"'{t[_ac.start(1):_ac.end(4)].strip()}' 다음이 언제인지 자비스가 알 수 없어서 그때 하는 건 못 해요. 지금 하지도 않았어요. "
                   "'30분 뒤에 ~'처럼 시간으로 말씀해 주시거나, 그때 다시 말씀해 주세요.")   # 전에는 '밥 먹고 컴퓨터 꺼줘'가 바로 끄기로 물었음
    if re.search(r"(배터리|충전)\s*(이|가)?\s*\d{1,3}\s*(%|퍼센트|프로)\s*(되면|이하면|밑이면|아래면|남으면|넘으면)", t) and not _inner:
        return _ny("배터리가 몇 %가 되는 때를 지켜보는 건 아직 못 해요. '배터리 몇 퍼야'로 지금 남은 양은 볼 수 있어요.")
    if re.fullmatch(r"(방송\s*(중에|중엔|중에는|할\s*때|할\s*땐|할\s*때는|하는\s*동안)\s*(는)?\s*)(조용히\s*(해|있어|해\s*줘)|말\s*(걸지\s*마|하지\s*마))\S*", t.strip().rstrip(".!? ")):
        return _ny("방송하는 동안만 조용히 있기는 아직 못 해요. '2시간 동안 말 걸지 마'처럼 시간을 말씀해 주시면 그동안 조용히 있을게요.")
    _md = None if (_mt or _inner) else _DELAY.search(t)
    if _md and _md.start() > 0 and not re.search(r"(라고|알려|알람|타이머|깨워|예약|일정|메일|보내)", t):   # '크롬 10분 뒤에 꺼': 시간을 앞으로 옮겨서 같은 규칙으로 봄 (전에는 '크롬 10분 뒤에'라는 프로그램을 찾았음)
        _rest = (t[:_md.start()] + " " + t[_md.end():]).strip()
        _ru2 = rule_understand(_rest, _inner=True)
        if _ru2["intent"] in ("act", "window_snap", "window_focus", "obs", "discord_post", "live_setting", "minecraft", "chzzk_chat") \
                or (_ru2["intent"] == "system" and _ru2["args"].get("op") not in ("shutdown", "restart")):
            return rule_understand(_md.group(0).strip() + " " + _rest)
    if re.search(r"(빼고|제외하고|말고는)\s*(다|전부|모두|나머지)", t) and re.search(r"(켜|꺼|끄|닫|열|지워|보내|잠가|잠그)", t):
        return _ny("'~ 빼고 다'는 아직 못 해요 (잘못하면 반대로 할 수 있어서요). 켜거나 끌 것을 하나씩 말해 주세요.")   # 전에는 '거실 불만 빼고 다 꺼'가 거실 불을 껐음
    t = re.sub(r"^(\s*\d{1,3}\s*(?:분|시간))\s*(?:이\s*)?되면\s+", r"\1 뒤에 ", t)   # '30분 되면 꺼' = '30분 뒤에 꺼' (전에는 '30분 되면'이라는 앱을 닫으려 했음)
    cw_ = re.search(r"(?:\d+\s*(?:도|%|퍼센트)|(?:밝기|온도|습도|볼륨|소리)\s*\d+)\s*(?:가|이|로|으로)?\s*(?:넘으면|넘어가면|이상이면|이하면|밑이면|아래면|되면|떨어지면|올라가면|내려가면)(?:\s|$)", t)
    if cw_ and re.search(r"(켜|꺼|끄|닫|열|틀어|맞춰|잠가|잠그|올려|내려)", t[cw_.end():]) and not re.search(r"(배터리|충전|환율|달러|주가|시세)", t):
        return _ny("온도·날씨를 보고 알아서 켜고 끄는 건 아직 못 해요 (지금 바로 켜지도 않았어요). 지금 하려면 '에어컨 켜줘'처럼 말씀해 주세요.")   # '에어컨 26도 되면 꺼' (전에는 에어컨 온도를 26도로 맞추려 했음)
    if cw_ and not re.search(r"(배터리|충전|환율|달러|주가|시세)", t):
        return _ny("온도·습도·밝기 같은 값을 지켜보다가 그때 알려 드리거나 하는 건 아직 못 해요. 아무것도 맞추지 않았어요."
                   + (" 지금 온도는 '집 온도'라고 물어보세요." if re.search(r"(온도|도\s|습도)", t) else ""))   # '방 온도 28도 넘으면 알려줘' (전에는 '방 넘으면 알려줘' 기기 온도를 28도로 맞추려 했음)
    if re.search(r"(더우면|추우면|더워지면|추워지면|어두우면|어두워지면|밝으면|습하면|건조하면|비\s*오면|눈\s*오면|\d+\s*도\s*(넘으면|이상이면|이하면|밑이면|아래면))", t) \
            and re.search(r"(켜|꺼|끄|닫|열|틀어|맞춰|잠가|잠그)", t):
        return _ny("온도·날씨를 보고 알아서 켜고 끄는 건 아직 못 해요 (지금 바로 켜지도 않았어요). 지금 하려면 '에어컨 켜줘'처럼 말씀해 주세요.")   # 전에는 '더우면 에어컨 켜줘'가 바로 켰음
    if re.search(r"(켜는|끄는|여는|닫는|쓰는|바꾸는|맞추는|보내는|지우는|비우는|만드는|보는|설정하는|추가하는|등록하는|취소하는|읽는|하는)\s*(법|방법)|^어떻게\s*(\S+\s*){0,2}(켜|꺼|끄|열|닫|보내|지워)\S*\s*[?？]?$|어떻게\s*(켜|꺼|끄|열|닫|맞춰|맞추|설정해|추가해|등록해|만들어|보내|지워|멈춰|줄여|낮춰|올려|키워|바꿔|비워|잠가|캡처|찍어|저장해|시작해|틀어)|어떻게\s*\S+\s*야\s*(돼|되|해|하)"
                 r"|^(?!(이거|그거|저거|이건|그건|너|넌|니|자비스)\s)\S+(\s\S+){0,4}\s*(을|를)?\s*어떻게\s*(해|해요|하는지|하는\s*거야|하면\s*돼|하면\s*되|하지|하더라|써|쓰는지)\s*[?？]?$|단축키\s*(가|는|이)?\s*(뭐|알려|어떻게|있어)|[가-힣]는\s*단축키\s*[?？]?$", t):
        _ht = re.search(r"(디스코드|마크\s*서버|마인크래프트\s*서버|메일|일정|알람|타이머|알림|예약|루틴|기억|방송)", t)
        if _ht and re.search(r"((는|은)\s*(법|방법)|어떻게)", t):   # '메일 보내는 법': 자비스에게 하는 말을 알려 줌
            return {"intent": "help", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"topic": {"타이머": "알람", "알림": "알람"}.get(_ht.group(1), "마크 서버" if "서버" in _ht.group(1) else _ht.group(1))}}
        if re.match(r"^\s*(이|지금\s*뜬|화면에\s*뜬|방금\s*뜬)\s*(에러|오류|경고|팝업|에러\s*메시지|오류\s*메시지)", t):   # '이 에러 어떻게 해': 화면을 봐야 앎 ('이 에러'를 검색하지 않음)
            return {"intent": "read_screen", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {}}
        if re.search(r"(\S{2,}\s*(을|를)?\s*\S*(는|은)\s*(법|방법)|어떻게\s*(해|해요|하는지|하는\s*거야|하면|하지|하더라|써|쓰는지)|단축키)", t) and not re.search(r"(불|조명|전등|에어컨|선풍기|보일러|히터|난로|플러그|현관|도어락|문|티비|tv|TV|가습기|제습기|커튼|청정기|장판|기기)", t):
            return {"intent": "search_web", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {"query": re.sub(r"\s*(좀\s*)?(알려\s*줘|알려줘|가르쳐\s*줘|뭐야|\?)\s*$", "", t.strip()), "site": "네이버"}}   # '엑셀 vlookup 쓰는 법': 검색 결과를 엶 (전에는 집 기기 안내를 했음)
        return _ny("자비스한테 그냥 '에어컨 켜줘', '거실 불 꺼줘'처럼 말씀하시면 해요. 기기 이름은 '집 기기 목록 보여줘'로 볼 수 있어요.")   # 전에는 '에어컨 켜는 법'이 에어컨을 켰음
    if re.search(r"(제목|타이틀|이름|메뉴|공지|문구|멘트)\S*\s*(을|를)?\s*(뭐로|뭘로|무엇으로|뭐라고|어떻게)\s*(할까|하지|정할까|지을까|쓸까)\S*\s*[?？]?\s*$", t):
        return {"intent": "chat", "goal": t, "topic": topic_of(t), "feedback": 0, "args": {}}   # '방송 제목 뭐로 할까': 같이 생각하기 (아무것도 하지 않음)
    mq = re.match(r"^(.+?)\s*(켜야|꺼야|켜도|꺼도|켤까|끌까|잠가야|잠가도|잠글까|열어야|열어도|열까|닫아야|닫아도|닫을까)\s*(하나|해|돼|될까|할까|되나|되니|하나요|돼요)?\s*[?？]?$", t)
    if mq and not re.search(r"(알려|알림|알람|타이머)", t) and home_args(mq.group(1).strip() + " 켜줘") is not None:
        _dev = (home_args(mq.group(1).strip() + " 켜줘") or {}).get("device") or mq.group(1).strip()
        t = f"{_dev} 켜져 있어?"   # 기기 이름만 ('거실 불 켜져 있으면 꺼도 돼?' 가 전에는 켰음)   # '에어컨 켜야 하나': 묻는 말이라 켜지 않고 지금 상태만 (전에는 켰음)
    elif (re.search(r"(아|어|여|해|워|와|켜|꺼|내|봐|줘|겨|춰|뤄|꿔|려|쳐|져|가|와|러|라)\s*(야|도)\s*(하나|될까|할까|되나|되니|하나요|할까요|될까요|괜찮을까)\s*[?？]?$", t)
          or re.search(r"(아|어|여|해|워|와|켜|꺼|내|봐|줘|겨|춰|뤄|꿔|려|쳐|져|가|와|러|라)\s*(야|도)\s*(해|돼|돼요|괜찮아)\s*[?？]$", t)
          or re.search(r"(옮길까|미룰까|당길까|바꿀까|늦출까|지울까|보낼까|취소할까|끝낼까|할까|해\s*줄까|해\s*볼까|올릴까|켤까|끌까|닫을까|열까|맞출까|틀까|잠글까|줄일까|내릴까|돌릴까|넣을까)\s*(요)?\s*(말까|하는데|해|싶은데|싶어|생각\s*중)?\s*[?？]?$", t)) \
            and re.search(r"(꺼|끄|끌|켤|맞출|틀|잠글|켜|보내|보낼|닫|열어|지워|지울|삭제|취소|답장|주문|결제|송금|저장|종료|시작|재시작|재부팅|리부팅|옮겨|옮길|바꿔|바꿀|넣어|미뤄|미룰|당겨|당길|늦춰|늦출|끝낼|"
                          r"번역|표시|쳐|눌러|누를|확대|축소|크게|작게|추가|실행|돌려|틀어|재생|정리|복사|붙여|설치|업데이트|로그인|로그아웃|잠가|잠글|올려|내려|맞춰|설정|녹화|방송|공지|읽음|확인|송출|스트리밍|"
                          r"킥|밴|추방|강퇴|차단|오피|화이트\s*리스트|맑게|흐리게|낮으로|밤으로|봐|볼|읽어|읽을)", t):
        return _ny("물어보신 거라서 하지 않았어요. 하려면 '~해줘'처럼 말씀해 주세요.")   # '메일 보내야 하나', '알람 꺼도 될까': 전에는 그 일을 하려 했음
    if (re.search(r"(는|ㄴ|은)\s*(게|것이|편이|거)\s*(나을까|낫나|낫겠지|나을지|좋을까|좋나|좋겠지|맞나|맞을까)\s*(요)?\s*[?？]?$", t)
            or re.search(r"(고|하고)\s*(잘까|갈까|나갈까|쉴까)\s*(요)?\s*[?？]?$", t)
            or re.search(r"(켜|꺼|틀어|열어|잠가|닫아)\s*(놨|놓았|둔|뒀|두었)(었)?(나|지|니|던가)\s*[?？]?$|(껐|켰|틀었|보냈|잠갔|닫았|열었)(었)?(나|던가|던가요)\s*[?？]?$", t)) \
            and re.search(r"(켜|켤|끄|꺼|끌|껐|켰|틀|보내|보냈|잠그|잠가|잠갔|열|닫|방송|녹화|시작|종료)", t) \
            and (home_args(t) or {}).get("op") not in ("state", "list"):
        return _ny("물어보신 거라서 하지 않았어요. 하려면 '~해줘'처럼 말씀해 주세요.")   # '방송 켜는 게 나을까', '컴퓨터 끄고 잘까': 망설이는 말 (전에는 방송을 켜려 했음)
    if re.search(r"(켜|꺼|끄|열|닫|잠가|잠그|보내|지워|삭제|취소|주문|결제|맞추|틀|줄이|올리|내리|바꾸|옮기|시작하|종료하)\S{0,2}\s*면\s*(안\s*(돼|된다|되는데|돼요)|어떡해|어떡하지|큰일)\S*\s*[.!?]?$|"
                 r"안\s*\S{1,6}(아|어|여|해)?도\s*(돼|된다|괜찮아|돼요)\S*\s*[.!]?$|^\s*안\s+.{1,20}?\S(아|어|여|해|워|꺼|켜|봐)도\s*(돼|된다|괜찮아|돼요)\S*\s*[.!]?$", t) and not re.search(r"(알려|알림|기억|말\s*걸)", t):   # '안 예약 다 지워도 돼' (전에는 대화로 가서 물어봤음)
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "args": {"say": "알겠어요, 하지 않을게요."}, "feedback": 0}   # '에어컨 켜면 안 돼', '현관문 안 열어도 돼'
    if re.search(r"(보내|전송|켜|끄|꺼|열|닫|삭제|지우|주문|결제|송금|답장|취소|넣|추가|바꾸|옮기|끝내|종료|멈추|미루|당기|사|팔|잠그|잠가)\s*(하)?\s*지\s*(마|말아|말고)\S*\s*[.!]?$|(취소|삭제|주문|결제|구매|추가|변경|이동|종료)\s*하지\s*(마|말아)\S*\s*[.!]?$|(안\s*보내도|안\s*켜도|안\s*꺼도|안\s*해도)\s*(돼|된다|괜찮아)\S*$", t) \
            and not re.search(r"(알려|알림|기억|말\s*걸|존댓말|반말|부르)", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "args": {"say": "알겠어요, 하지 않을게요."}, "feedback": 0}   # '메일 보내지 마': 전에는 '마'라는 메일을 보내려 했음
    if (re.search(r"[가-힣]\s*지\s*(마|말아|말아\s*줘|마세요|마요|말아요|말라고)\s*[.!]?$", t)
            or re.search(r"^안\s+.+?(아|어|여|해|워|와|켜|꺼|내|봐|줘|겨|춰|뤄|꿔|려|쳐|져|가)\s*도\s*(돼|된다|괜찮아|돼요)\S*\s*[.!]?$", t)) \
            and not re.search(r"(알려|알림|말\s*걸|존댓말|반말|부르|잊|까먹|걱정|무리|신경|기억\s*하지|기억\s*안|울지|아프지|늦지|다치지|굶지|"
                              r"루틴|대답|말로|소리\s*내|먼저\s*말|목소리|읽어|켜지면|꺼지면|자동|예약|방해)", t):   # 설정을 바꾸는 '~하지 마'는 원래 길로
        if re.search(r"(다음부터|다음에는|다음엔|앞으로|이제부터|이제는|절대)", t) and re.search(r"(그렇게|그거|그런\s*거|그건|이렇게)", t):
            return {"intent": "notyet", "goal": t, "topic": topic_of(t), "args": {"say": "지금은 아무것도 하지 않았어요. 다만 앞으로 무엇을 막을지 정해 두는 건 아직 못 해요. 방금 대답이 틀렸으면 '방금 그거 틀렸어'라고 알려 주세요 (기록해 둬요)."}, "feedback": 0}   # '다음부터 그렇게 하지 마': 전에는 지키지 못할 약속을 했음
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "args": {"say": "알겠어요, 하지 않을게요."}, "feedback": 0}   # 모든 '~지 마'·'안 ~도 돼' (전에는 '화면 확대하지 마'가 확대하고 '에어컨 1도 올리지 마'가 1도로 맞췄음)
    if re.search(r"(줘|줄래|해|꺼|켜|닫아|열어|틀어|보내|맞춰|올려|내려|줄여|멈춰|있어|있니|있나)\S*\s*[,.?!~]*\s*((아\s*|어\s*|음\s*)?(아니다|아니야|아냐|아니|잠깐만?|됐어|됐다|취소|하지\s*마|말고|그만|안\s*해도\s*돼)\S*\s*[,.~]*\s*)+[.!~?]*$", t) \
            and not re.search(r"^\s*(타이머|알람|알림|예약|일정|방송|녹화)?\s*(다\s*)?(취소|그만)", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "args": {"say": "알겠어요, 하지 않을게요."}, "feedback": 0}   # '불 꺼줘 아 아니다', '방송 꺼줘 아니 잠깐': 말하다 그만둔 말 (전에는 그대로 했음)
    if re.search(r"(수\s*있(나|을지|는지|을까)|(는|을|ㄹ|은)지|나|까)\s*(잘\s*)?모르겠\S*\s*[.!~?]*$|궁금하(네|다|어)\s*[.!~?]*$", t) \
            and re.search(r"(꺼|끄|끌|켜|켤|열|닫|보내|보낼|지워|지울|삭제|취소|주문|결제|틀어|맞춰|잠가|잠글|올려|내려|줄여|바꿔|옮겨|시작|종료|재부팅)", t):
        return _ny("물어보신 거라서 하지 않았어요. 하려면 '~해줘'처럼 말씀해 주세요.")   # '불 꺼줄 수 있나 모르겠네' (전에는 불을 껐음)
    if re.search(r"(겠지|겠죠|겠지요|려나|으려나|을걸|ㄹ걸|야지|야겠다|야겠어|야겠네|야겠군)\s*[?？]?\s*$", t) \
            and re.search(r"(꺼|끄|끌|켜|켤|열|닫|보내|보낼|지우|삭제|취소|주문|결제|틀|맞추|잠그|올리|내리|줄이|바꾸|옮기|시작|종료|재부팅)", t):
        return _ny("지금은 하지 않았어요. 제가 하길 원하시면 '불 꺼줘', '메일 보내줘'처럼 '~해줘'로 말씀해 주세요.")   # '불 끄려나', '메일 보내겠지?', '메일 보내야지' (전에는 불을 끄고 메일을 보내려 했음)
    if re.search(r"((면|으면|었으면|았으면|졌으면|였으면)\s*(좋겠|좋을\s*텐데|좋을\s*것\s*같)\S*|(려고|려구)\s*(했|했었|하긴\s*했)(는데|어|다|지만|거든|어요|는데요)|고\s*싶(어|은데|다|네|어요|은데요|었는데))"
                 r"(\s+(ㅋ+|ㅎ+|ㅠ+|ㅜ+|진짜|정말|제발))*\s*[.!~]*$", t) and not re.search(r"[\"“”‘’']", t):
        return _ny("지금은 하지 않았어요. 제가 하길 원하시면 '불 꺼줘', '메일 보내줘'처럼 '~해줘'로 말씀해 주세요.")   # '불 끄면 좋겠다', '에어컨 켜려고 했는데' (전에는 불을 끄고 에어컨을 켰음)
    if re.search(r"[가-힣]\s*(지|진|지는|지도|지를)\s*(마|말아|말자|말까|말랬|말라|말라니까|마세요|마요|말아요|말아\s*줘|말아줘)(?![가-힣])|[가-힣]\s*(지|진|지는|지도)\s*(말아요|마세요|말라고|말랬지|말랬잖아|말자고)", t) \
            and not re.search(r"(알려|알림|말\s*걸|존댓말|반말|부르|잊|까먹|걱정|무리|신경|기억\s*하지|기억\s*안|울지|아프지|늦지|다치지|굶지|"
                              r"루틴|대답|말로|소리\s*내|먼저\s*말|목소리|읽어|켜지면|꺼지면|자동|예약|방해|말고)", t):
        return {"intent": "notyet", "goal": t, "topic": topic_of(t), "args": {"say": "알겠어요, 하지 않을게요."}, "feedback": 0}   # '불 끄지 마 진짜', '절대 에어컨 켜지 마', '메일 보내진 마' (전에는 말 끝이 '마'가 아니면 반대로 불을 끄고 메일을 보내려 했음)
    m = re.fullmatch(r"(\d{1,2})\s*번\s*(거|것|할\s*일)?\s*(은|는|도)?\s*(다\s*)?(했어|끝냈어|끝났어|완료|완료했어|마쳤어)", ordinals(t).rstrip(".!? "))
    if m:   # '첫 번째 거 했어' (ordinals 뒤 '1번 거 했어'): 할 일 번호
        return {"intent": "todo", "goal": t, "topic": "할 일", "args": {"op": "done", "number": int(m.group(1))}, "feedback": 0}
    sa = _shop_args(t)
    if sa is not None:   # '장보기 목록에 계란 추가'
        return {"intent": "todo", "goal": t, "topic": "장보기", "args": sa, "feedback": 0}
    if re.search(r"(첫|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*(번째|번\s*째)", t):
        t = ordinals(t)   # '첫 번째 메일 읽어줘' -> '1번 메일 읽어줘'
    out = {"intent": "chat", "goal": t, "topic": topic_of(t), "args": {}, "feedback": 0}
    if re.match(r"^(\d{1,2}\s*번\s*(메일\s*)?(에\s*)?)?(답장|회신)", t):   # '답장해줘 고맙습니다'가 고맙다는 말로 가지 않게
        out.update(intent="mail", args=mail_args(t))
        return out
    if re.fullmatch(r"뭐라고\s*(요|했어|했지|그랬어)?\s*\??", t):
        out.update(intent="repeat", args={})
        return out

    m = _CODE.search(t)
    if m:
        out.update(intent="run_code", args={"code": m.group(1)})
        return out
    m = re.fullmatch(r"\s*(?:파이썬|python|py|코드)\s*(?:으로|로)?\s*(?:실행|돌려|실행해\s*줘|돌려\s*줘)\S*\s*[:：]?\s*(.+)", t, re.I | re.S)
    if m and re.search(r"(print\(|=|import\s|def\s|\)\s*$|for\s+\w+\s+in\s)", m.group(1)):   # '파이썬 실행해 print(1)': 격리 폴더에서 실행 (전에는 대화)
        out.update(intent="run_code", args={"code": m.group(1).strip()})
        return out
    if re.fullmatch(r"\s*(gradle|그래들|그레이들)\s*(로)?\s*(빌드|build)\s*(해|해\s*줘|해줘|돌려\S*)?\s*", t, re.I):
        out.update(intent="plugin", args={"op": "build", "folder": ""})   # 'gradle 빌드': 플러그인 빌드와 같음 (전에는 대화)
        return out
    if re.fullmatch(r"\s*(깃|git)\s*(상태|status|풀|pull|푸시|push|커밋|commit|머지|merge|리셋|reset)\S*\s*(해|해\s*줘|해줘|좀|보여\S*)?\s*", t, re.I) \
            or re.fullmatch(r"\s*(커밋|푸시)\s*(해|해\s*줘|해줘|하자)\s*", t):
        out.update(intent="notyet", args={"say": "git 명령은 아직 자비스가 하지 않아요 (올리기·되돌리기는 되돌리기 어려워서요). 터미널이나 GitHub Desktop 에서 직접 해 주세요. 아무것도 하지 않았어요."})
        return out
    na = named_act_args(t) or number_act_args(t)
    if na is not None:   # '3번 두 번 눌러줘', '3번 칸에 안녕 써줘', '화면에서 2번 눌러줘': 보여 준 번호로 바로
        out.update(intent="act", args=na)
        return out
    m = re.search(r"(이|그|방금|아까)\s*(메일|이메일)\s*(을|를)?\s*(내용\s*)?(으로\s*)?(일정|캘린더|달력|할\s*일)\s*(에|로|으로)?\s*(넣|추가|등록|잡아|만들)", t)
    if m:   # '이 메일 할 일로 넣어줘': 방금 읽은 메일 (전에는 '이 메일'이라는 할 일을 만들었음)
        out.update(intent="mail", args={"op": "to_todo" if "할" in m.group(6) else "to_calendar", "number": 0})
        return out
    if re.fullmatch(r"(나\s*)?(지금|현재)\s*(회의|일정|약속|미팅)\s*(중|중이야|중인가|중이지|있어|있나|있는\s*시간이야)\S*", t.strip().rstrip("? ")):
        out.update(intent="free_time", args={})   # '지금 회의 중이야?': 지금부터 한 시간 (아래에서 '지금 시간 돼?'로 봄)
        out["goal"] = t
        return out
    m = re.fullmatch(r"((?:오늘|내일|낼|모레|글피|어제|그저께|이번\s*주|다음\s*주|담주|지난\s*주|저번\s*주|이번\s*주말|지난\s*주말|저번\s*주말|다음\s*달|이번\s*달|[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}\s*일)(?:\s*(?:오전|오후|저녁|아침))?)\s*(에|엔|에는)?\s*(뭐|무슨\s*(일|일정|약속))\s*(있어|있지|있나|있더라|있었어|있었지|있었나|있었더라)\S*", t.strip().rstrip("? "))
    if m:   # '다음 주에 뭐 있어', '31일에 뭐 있어': 그때 일정
        out.update(intent="calendar", args={"op": "list", "text": m.group(1) + " 일정"})
        return out
    if re.search(r"매년|해마다", t) and re.search(r"(알려|알림|깨워|해\s*줘)", t):
        out.update(intent="notyet", args={"say": "매년 반복하는 알림은 아직 못 해요. 캘린더 앱에서 '매년 반복' 일정으로 넣어 주세요. "
                                                   "한 번만이면 '3월 5일에 생일 알려줘'처럼 말씀해 주세요."})
        return out
    if re.search(r"(일정|회의|약속|미팅|스케줄)\S*\s*(겹치는|겹쳐|겹친|충돌)", t) and not re.search(r"(넣어|추가|잡아)", t):
        out.update(intent="calendar", args={"op": "conflicts", "text": t})   # '회의 겹치는 거 있어?'
        return out
    if re.search(r"(스팸|광고\s*메일|광고성\s*메일)\S*\s*(좀\s*)?(지워|삭제|정리|없애|비워)", t):
        out.update(intent="mail", args={"op": "delete_refuse"})
        return out
    m = _ADDR.search(t)
    if m and re.search(r"(보내|전송)\S*\s*$", t) and not _MAIL.search(t) and not re.search(r"(디스코드|카톡|문자|채팅)", t):
        out.update(intent="mail", args={"op": "send", "to": m.group(0), "text": t})   # 'kim@x.com 으로 회의록 보내줘'
        return out
    m = re.search(r"(\d+)\s*번\s*(메일|이메일)", t)
    if m and re.search(r"(일정|캘린더|달력)", t) and re.search(r"(넣|추가|등록|잡아|만들)", t):
        out.update(intent="mail", args={"op": "to_calendar", "number": int(m.group(1))})
        return out
    if m and re.search(r"할\s*일", t) and re.search(r"(넣|추가|등록|만들|로)", t):
        out.update(intent="mail", args={"op": "to_todo", "number": int(m.group(1))})
        return out
    if re.search(r"첨부\s*(파일)?", t) and re.search(r"(저장|받아|내려\s*받|다운)", t) and not re.search(r"(채팅|디스코드|카톡|텔레그램)", t):
        out.update(intent="mail", args=mail_args(t))
        return out
    if re.search(r"(그\s*(얘기|이야기|말|대답)|방금\s*(대답|말|한\s*말|얘기)|아까\s*(그\s*)?(대답|얘기|이야기|말)|그거|뭐라고\s*했)\S*\s*(다시|한\s*번\s*더)\s*(말해|얘기해|해\s*줘|해줘|보여|알려)", t) \
            or re.fullmatch(r"(다시|한\s*번\s*더)\s*(말해|얘기해)\s*(줘|줄래|주세요)?[.?!]?", t):
        out.update(intent="repeat", args={})
        return out
    if re.fullmatch(r"(그게\s*|그건\s*|방금\s*거\s*)?(무슨\s*(말|뜻|소리)(이야|이에요|예요|야)?|뭔\s*말이야|못\s*알아\s*들었어|이해가\s*안\s*(돼|가)|쉽게\s*(다시\s*)?(말해|설명해)\s*(줘|줄래)?)\s*\??", t.strip()):
        out.update(intent="repeat", args={"plain": True})   # 앞 대답을 다시 (쉽게 풀기는 언어 부품이 있어야)
        return out
    m = re.search(r"(내가|나|제가|저|정결이?)\s*(는|가)?\s*(뭐|뭘|무엇을?|어떤\s*(거|것)을?)\s*(좋아|싫어|못\s*먹|잘\s*먹)", t) \
        or re.search(r"(내가|제가)\s*(좋아|싫어)하는\s*(거|것|게)\s*(뭐|뭘|뭔지|알아)", t)
    if m:
        word = "싫어" if "싫어" in t else ("못 먹" if "못" in t else ("잘 먹" if "잘" in t else "좋아"))
        out.update(intent="memory_view", args={"query": word, "fixed": False})
        return out
    m = re.search(r"(알림|알람|그거|방금\s*거|아까\s*거)\S*\s*((\d{1,3})\s*(분|시간)\s*(뒤에|후에|뒤로|후로|뒤|후)?\s*)?(다시\s*)?(미뤄|미루|연기|다시\s*알려|다시\s*말해|다시\s*울려)", t) \
        or re.fullmatch(r"(\d{1,3})\s*(분|시간)\s*(뒤에|후에|뒤|후|있다가?|이따가?|지나서|지나면)\s*(다시|또|한\s*번\s*더)\s*(알려|말해|울려)\s*(줘|줄래|주세요)?[.!]?", t.strip()) \
        or re.fullmatch(r"(스누즈|(\d{1,3})\s*분\s*만\s*더\s*(잘게|잘래|자자)|알람\s*끄고\s*(\d{1,3})\s*분\s*(뒤에|후에)\s*다시\S*)", t.strip())
    if m:   # '방금 알림 10분 뒤에 다시 알려줘', '알림 미뤄줘'
        n = re.search(r"(\d{1,3})\s*(분|시간)", t)
        mins = (int(n.group(1)) * (60 if n.group(2) == "시간" else 1)) if n else 10
        out.update(intent="snooze", args={"minutes": mins})
        return out
    if re.search(r"(알림|알람|예약|리마인더|타이머)\S*\s*(뭐\s*있|목록|리스트|보여|몇\s*개|있어\?|있나|남았)", t) \
            and not re.search(r"(미뤄|미루|꺼|끄|그만|취소|지워|추가|맞춰|설정)", t) \
            and not re.search(r"(메일|자빅스|마크|서버|방송|채팅|디스코드|일정|팔로워|구독)", t):
        out.update(intent="timer", args={"op": "list"})
        return out
    if re.fullmatch(r"(도움말|도와줘\?|사용법|명령어\s*(목록|뭐\s*있어)?|(뭐|뭘)\s*(할\s*줄\s*알아|할\s*수\s*있어))[.?!]?", t.strip()) \
            or re.search(r"(너|넌|자비스)\S*\s*(뭐|뭘|무엇을?|어떤\s*(거|것|걸))\s*(할\s*수\s*있|할\s*줄\s*알|해\s*줄\s*수\s*있)", t) \
            or re.search(r"(할\s*수\s*있는|할\s*줄\s*아는)\s*(거|것|게|일|기능)\S*\s*(뭐|알려|보여|목록)", t):
        out.update(intent="help", args={})
        return out
    if re.search(r"(앞에\s*있는|맨\s*앞|지금|현재|이)\s*창\s*(이|은|는)?\s*(이름\s*)?(이\s*)?(뭐|무슨|뭔지|어떤|알려|이름)", t) \
            and not re.search(r"(닫|꺼|최대|최소|옮|반으로|크게|작게)", t):
        out.update(intent="window_list", args={"front": True})
        return out
    if re.search(r"((열린|열려\s*있는|떠\s*있는|켜져\s*있는|켜진|띄워\s*놓은)\s*창|무슨\s*창|창\s*(목록|리스트))\S*\s*(이|은|는)?\s*(뭐|뭐뭐|다|목록|알려|보여|있|떠)", t) \
            and not re.search(r"(닫|꺼|최대|최소|옮|반으로)", t):
        out.update(intent="window_list", args={"front": False})
        return out
    if re.fullmatch(r"(다른\s*)?창\s*(전환|바꿔|넘겨|바꾸기)\S*|(이전|전)\s*창\s*(으로)?\s*(가|돌아가|바꿔)\S*", t.strip()):
        out.update(intent="act", args={"op": "shortcut", "key": "alt+tab", "label": "창 전환", "app": ""})
        return out
    if re.fullmatch(r"바탕\s*화면\s*(좀\s*)?(보여|띄워|가|나와)\S*|창\s*(다|전부|모두)\s*(내려|숨겨)\S*", t.strip()):
        out.update(intent="act", args={"op": "shortcut", "key": "win+d", "label": "바탕 화면 보기", "app": ""})
        return out
    ka = key_args(t)
    if ka is not None:
        out.update(intent="act", args=ka)
        return out
    mp_ = re.fullmatch(r"(\S{1,12}?)\s*(?:창)?\s*(?:이랑|하고|랑|와|과|,)\s*(\S{1,12}?)\s*(?:창)?\s*(?:을|를)?\s*(?:좀\s*)?(?:반반|나란히|양쪽\s*(?:으로)?|좌우로)\s*(?:으로|로)?\s*(?:띄워|놔|놓아|나눠|배치|해|놓)?\S*", t.strip().rstrip(".!? "))
    if mp_ and "창" not in t:
        from jarvis.parts.control import APP_ALIASES

        if not all(x in APP_ALIASES or x.lower() in APP_ALIASES for x in (mp_.group(1), mp_.group(2))):
            mp_ = None   # '엄마랑 아빠 반반'은 창 말이 아님
    if not mp_:   # '크롬 왼쪽 디코 오른쪽', '크롬은 왼쪽에 메모장은 오른쪽에' (아는 프로그램 이름일 때만)
        lr_ = re.fullmatch(r"(\S{1,12}?)\s*(?:창)?\s*(?:은|는|을|를)?\s*(왼쪽|오른쪽)\s*(?:으로|에|에다)?\s*(?:,|그리고|하고)?\s*(\S{1,12}?)\s*(?:창)?\s*(?:은|는|을|를)?\s*(왼쪽|오른쪽)\s*(?:으로|에|에다)?\s*(?:좀\s*)?(?:놔|놓아|띄워|붙여|옮겨|해|배치)?\S*", t.strip().rstrip(".!? "))
        if lr_ and lr_.group(2) != lr_.group(4):
            from jarvis.parts.control import APP_ALIASES

            if all(x in APP_ALIASES or x.lower() in APP_ALIASES for x in (lr_.group(1), lr_.group(3))):
                left, right = (lr_.group(1), lr_.group(3)) if lr_.group(2) == "왼쪽" else (lr_.group(3), lr_.group(1))
                out.update(intent="window_snap", args={"how": "left", "name": left, "pair": right})
                return out
        one_ = re.fullmatch(r"(\S{1,12}?)\s*(?:을|를|은|는)?\s*(?:좀\s*)?(왼쪽|오른쪽)\s*(?:반)?\s*(?:으로|에)\s*(?:좀\s*)?(?:놔|놓아|붙여|옮겨|보내|해)?\S*", t.strip().rstrip(".!? "))
        if one_:
            from jarvis.parts.control import APP_ALIASES

            if one_.group(1) in APP_ALIASES or one_.group(1).lower() in APP_ALIASES:
                out.update(intent="window_snap", args={"how": "left" if one_.group(2) == "왼쪽" else "right", "name": one_.group(1)})
                return out   # '크롬 왼쪽으로' (창이라는 말 없이, 전에는 그냥 대화)
    if mp_:   # '크롬이랑 메모장 반반': 앞은 왼쪽, 뒤는 오른쪽 (창을 닫지 않음)
        out.update(intent="window_snap", args={"how": "left", "name": mp_.group(1), "pair": mp_.group(2)})
        return out
    if re.fullmatch(r"(화면|창)\s*(을|를)?\s*(반반|반으로|두\s*개로|둘로)\s*(나눠|쪼개|분할)\S*", t.strip().rstrip(".!? ")):
        out.update(intent="notyet", args={"say": "어느 두 창을 나란히 놓을지 말씀해 주세요. 예: '크롬이랑 메모장 반반' (지금은 아무 창도 옮기지 않았어요)."})
        return out
    sa = snap_args(t)
    if sa is not None:
        out.update(intent="window_snap", args=sa)
        return out
    if re.search(r"((뭐|뭘|무엇을?|무슨\s*걸?)\s*(새로\s*|요즘\s*|좀\s*)?배웠|배운\s*(거|것|게)\s*(뭐|있|알려|보여|좀)|(내가|제가)\s*고쳐\s*(준|줬던|준\s*거|줬)\S*\s*(거|것|게)?\s*(뭐|있|알려|보여)?)", t) \
            and not re.search(r"(학교|수업|강의|학원|책|오늘\s*나|내가\s*뭐\s*배웠)", t):
        out.update(intent="learned", args={})
        return out
    if re.search(r"((방금|아까|마지막으로|조금\s*전에|최근에)\s*(내가|제가)?\s*(뭐|뭘|무슨\s*(말|일|거))\s*(시켰|시킨|부탁|말했|했)|(내가|제가)\s*(마지막|방금|아까)\S*\s*(시킨|부탁한|말한)\s*(거|것|게|말)\S*\s*(뭐|뭐야|뭐였|알려))", t):
        out.update(intent="last_commands", args={"n": 3})
        return out
    if re.fullmatch(r"(내가\s*|나\s*)?(오늘|하루\s*동안|오늘\s*하루)\s*(내가\s*|나\s*)?(뭐|뭘|몇\s*번|얼마나)\s*(많이\s*)?(시켰|불렀|말했|부탁했|썼)\S*", t.strip().rstrip("? ")):
        out.update(intent="usage_stats", args={"days": 1})   # '내가 오늘 뭐 시켰어', '오늘 몇 번 불렀어' (전에는 대화): 종류와 횟수만
        return out
    if re.search(r"(자주|많이|주로|제일\s*많이|가장\s*많이)\s*(시키|시킨|시켰|부탁|쓰는|쓴|썼|하는\s*부탁|찾는)", t) \
            and re.search(r"(뭐|뭘|무슨|어떤|알려|보여)", t) and re.search(r"(나|내가|제가|저)", t) \
            and not re.search(r"(음식|노래|영화|게임|사람|단어|말)", t):
        out.update(intent="usage_stats", args={"days": 30 if re.search(r"(한\s*달|이번\s*달|30일)", t) else 7})
        return out
    from jarvis.mind.nicknames import parse as nick_parse

    nk = nick_parse(t)
    if nk:
        out.update(intent="nickname", args=nk)
        return out
    from jarvis.mind.style import parse as style_parse

    st = style_parse(t)
    if st:
        out.update(intent="style", args=st)
        return out
    if re.search(r"(멈춘|멈췄던|그만한|그만했던|하다\s*만|하다가\s*만|중단한|끊긴)\s*(거|것|일|화면\s*조작)\S*\s*(이어서|계속|마저|다시)", t) \
            or re.search(r"(화면\s*조작|누르던|하던\s*화면)\S*\s*(이어서|계속|마저)", t):
        out.update(intent="agent_resume", args={})
        return out
    if re.search(r"(아까|방금|지난번|전에|저번에)\s*(한|했던|해\s*준|해준)\s*(거|것|일|화면\s*조작)\S*\s*(다시|한\s*번\s*더|또)", t):
        out.update(intent="agent_redo", args={})
        return out
    m = re.search(r"(\d+)\s*번\s*(기억)?\s*(을|를|은|는)?\s*(다시\s*)?(살려|되살려|복구|돌려\s*놔|되돌려)", t)
    if m and (m.group(2) or re.search(r"살려", m.group(5))):
        out.update(intent="memory_restore", args={"number": int(m.group(1))})
        return out
    if re.search(r"(잊은|잊었던|숨긴)\s*기억", t):
        out.update(intent="memory_view", args={"query": "", "fixed": False, "hidden": True})
        return out
    m = re.search(r"(\d+)\s*번\s*기억\s*(을|를|은|는)?\s*[\"'“‘]?(.+?)[\"'”’]?\s*(으로|로|라고)\s*(고쳐|바꿔|수정)", t)
    if m:
        out.update(intent="memory_fix", args={"number": int(m.group(1)), "text": m.group(3).strip()})
        return out
    m = re.search(r"^(.+?)\s*(에\s*대한\s*|관련\s*)?기억\s*(을|를|은|는)?\s*[\"'“‘]?(.+?)[\"'”’]?\s*(으로|로|라고)\s*(고쳐|바꿔|수정)", t)
    if m and not re.search(r"(메일|일정|파일)", m.group(1)):
        out.update(intent="memory_fix", args={"query": m.group(1).strip(" ,."), "text": m.group(4).strip()})
        return out
    mq_ = re.fullmatch(r"\s*(?:기억\s*(?:에서\s*)?(?:검색|찾아\S*)\s+(.{1,15})|(.{1,15}?)\s*(?:관련|에\s*대한)\s*기억\S*|기억(?:한\s*거|한\s*것|이)?\s*(몇\s*개\S*|얼마나\s*있\S*))\s*", t.strip().rstrip("? "))
    if mq_ and not re.search(r"^(나|저|정결)", (mq_.group(1) or mq_.group(2) or "").strip()):   # '기억 검색 생일', '엄마 관련 기억', '기억 몇 개야' (전에는 대화)
        out.update(intent="memory_view", args={"query": (mq_.group(1) or mq_.group(2) or "").strip(), "fixed": False})
        return out
    if re.search(r"((나|저|정결)\S*\s*(에\s*대해서?|에\s*관해서?|관련)\s*(뭐|뭘|무엇|어떤\s*걸|어떤\s*거|얼마나)?\s*(기억|알고|아는)"
                 r"|기억(하는|한|하고\s*있는)\s*(거|것|게)\s*(보여|알려|뭐|다)|기억\s*(목록|리스트)|고친\s*기억|(관련|에\s*대한)\s*기억\s*(보여|알려|있어|뭐))", t):
        m = re.search(r"^(.+?)\s*(에\s*대한|관련)\s*기억", t)
        q = m.group(1).strip() if m and not re.search(r"^(나|저|정결)", m.group(1).strip()) else ""
        out.update(intent="memory_view", args={"query": q, "fixed": bool(re.search(r"고친", t))})
        return out
    if re.search(r"(뭐라고\s*(했|하더|말했)|무슨\s*(말|얘기|이야기)\s*(했|나눴|하더)|(얘기|이야기|말)\s*(했던|한)\s*(거|것|내용)|나눈\s*(대화|얘기)|대화\s*(기록|내용)\s*(찾|보여|알려))", t) \
            and re.search(r"(\?|찾아|보여|알려|뭐였|더라|했지|했었지|했나|했어\?|했어$|했었어$|나눴어$|나눴지$)", t) \
            and not re.search(r"(메일|채팅|디스코드|카톡|문자|검색)", t):
        out.update(intent="recall", args={"text": t})
        return out
    m = re.search(r"^(.+?)\s*(창|윈도우)\s*(을|를)?\s*(맨\s*앞(으로|에)?|앞으로|위로)\s*(가져|띄|올려|보여)", t) \
        or re.search(r"^(.+?)\s*창\s*(으로|로)\s*(전환|넘어가|바꿔)", t) \
        or re.search(r"^(.+?)\s*(으로|로)\s*(창\s*)?(전환|넘어가)\s*(해|하자|줘)", t) \
        or re.search(r"^(\S{1,12}?)\s*(으로|로)\s*(창\s*)?(전환|넘어가)\S*\s*$", t) \
        or re.search(r"^(\S{1,12})\s*창\s*(으로|로)?\s*(가|가줘|가\s*줘|띄워|띄워줘|보여\s*줘|열어\s*줘)\s*$", t) \
        or re.search(r"^(\S{1,12}?)\s*(창\s*)?(을|를)?\s*(맨\s*)?앞으로\s*(가져와|가져와\s*줘|띄워|띄워\s*줘|꺼내\S*)\s*$", t)
    if not m:   # '크롬 창으로', '크롬 창 앞으로', '크롬으로 가' (전에는 대화로 갔음)
        fm = re.fullmatch(r"(?P<n>\S{1,12}?)\s*창\s*(으로|로)\s*(가|가줘|가\s*줘)?\s*|(?P<n2>\S{1,12}?)\s*창\s*(맨\s*)?앞으로\s*|(?P<n3>\S{1,12}?)\s*(으로|로)\s*(가|가줘|가\s*줘)\s*", t.strip())
        nm = fm and (fm.group("n") or fm.group("n2") or fm.group("n3"))
        if nm and fm.group("n3"):   # '창' 없이 '~로 가'는 아는 프로그램 이름일 때만 ('회사로 가'는 아님)
            from jarvis.parts.control import APP_ALIASES
            if nm not in APP_ALIASES and nm.lower() not in {k.lower() for k in APP_ALIASES} | {"chrome", "edge", "discord", "notepad", "excel", "word"}:
                nm = None
        if nm and not re.fullmatch(r"(다음|처음|뒤|앞|위|아래|밖|안|집|홈|메인|이전|원래|거기|여기|저기|새|이|그|저|이쪽|저쪽|왼쪽|오른쪽|화면|바탕\S*|\d+\S*|"
                                   r"주소|검색|입력|채팅|대화|팝업|알림|명령|옆|다른|맨\S*|큰|작은|전체|모든)", nm):   # '주소창으로'는 주소창 단축키
            m = re.match(r"(.*)", nm)
    if m and not re.search(r"(배치|모드|화면\s*보호기|언어|한영|키보드)", t):
        out.update(intent="window_focus", args={"name": m.group(1).strip(" ,.")})
        return out
    mm = re.fullmatch(r"(\S{1,8})\s*모드\s*(로|으로)?\s*(좀\s*)?(켜|실행|시작|해|돌려|전환|바꿔)\S*", t.strip().rstrip(".! "))
    if mm and not re.fullmatch(r"(절전|슬립|다크|라이트|어두운|밝은|야간|냉방|난방|제습|송풍|자동|전체|비행기|방해금지|게임|집중|안전|개발자|태블릿|고대비|읽기|시크릿|저전력|절약)", mm.group(1)):
        out.update(intent="routine", args={"op": "run", "name": mm.group(1)})   # '출근 모드 켜줘': '출근' 루틴 (전에는 '출근 모드'라는 프로그램을 열려 했음)
        return out
    sc = shortcut_args(t)
    if sc:
        out.update(intent="act", args=sc)
        return out
    if "루틴" in t and not re.search(r"(매일|매주|평일|주말|마다)", t):   # '매일 7시에 퇴근 루틴 실행해줘'는 예약으로
        r = routine_args(t)
        if r:
            out.update(intent="routine", args=r)
            return out
    if not re.search(r"(타이머|알람|알려|뒤에|후에|깨워|예약|일정|메일|보내|답장|늦는|약속|회의)", t):
        from jarvis.mind.calc import calculate, convert, money

        if money(t):
            out.update(intent="calc", args={"op": "money"})   # '팁 15% 계산 5만원', '부가세 포함 11만원이면 공급가는'
            return out
        if calculate(t) is not None:
            out.update(intent="calc", args={"op": "calc"})
            return out
        if (re.search(r"(몇|얼마|변환|바꿔|환산|으로|로\s*(바꾸|하면|치면)|로\s*$|이면|은\s|는\s)", t)
                or re.fullmatch(r"\s*(시속|초속)\s*\d+(\.\d+)?\s*\S{0,6}\s+(초속|시속)\s*[?？]?\s*", t)) and convert(t):   # '시속 100km 초속' (전에는 대화)
            out.update(intent="calc", args={"op": "unit"})
            return out
    if re.fullmatch(r"(오늘|지금)\s*(부터|에서)\s*\d{1,5}\s*일\s*(뒤|후|째)\s*(는|은)?\s*(며칠|언제|무슨\s*요일)?\S*", t.strip().rstrip("? ")):
        t = t.rstrip("? ") + ("" if re.search(r"(며칠|언제|요일)", t) else " 며칠이야")   # '오늘부터 100일 뒤'
    if re.search(r"(며칠|몇\s*일|언제|무슨\s*요일|디데이|d-?day|[dD]\s*-\s*\d|(분|시간|반)\s*(뒤|후|전)\S*\s*몇\s*시|\d{2}\s*년\s*(\d{1,2}\s*월\s*\d{1,2}\s*일)?\s*(생|에\s*태어|출생)?\S*\s*(만\s*)?(몇\s*살|나이)|(만\s*)?나이\s*(계산|알려)\S*\s*\d{2}|마지막\s*날)", t, re.I) and \
            not re.search(r"(알려|알람|타이머|깨워|예약|일정|약속|빈\s*시간|방송)", t):
        from jarvis.mind.datecalc import answer as date_answer

        if date_answer(t):
            out.update(intent="date_calc", args={})
            return out
    if _PWATCH.search(t) and _URL.search(t):   # 'N시간마다 바뀌면 알려줘' 는 반복 알림이 아님
        hours = re.search(r"(\d+)\s*시간\s*마다", t)
        out.update(intent="pagewatch", args={"op": "add", "url": _URL.search(t).group(0),
                                               "hours": int(hours.group(1)) if hours else 3})
        return out
    from jarvis.mind.fx import parse as parse_fx

    if re.fullmatch(r"(오늘|지금)?\s*환율\s*(이|은)?\s*(좀|알려\S*|어때|얼마\S*)?\s*\??", t.strip()):
        t = "달러 환율"   # '오늘 환율': 달러 기준
    if parse_fx(t) is not None and not re.search(r"(타이머|알람|후원|도네|슈퍼챗)", t) \
            and not (re.search(r"알려", t) and re.search(r"(\d+\s*(분|시간|시)|매일|마다|뒤|후|되면|넘으면|떨어지면|오르면)", t)):   # '유로 환율 알려줘'는 지금 환율 ('매일 9시에 환율 알려줘'는 예약)
        out.update(intent="fx", args={"text": t})
        return out
    from jarvis.mind.schedule import parse as parse_schedule

    sch = parse_schedule(t)
    if sch and sch.get("kind") in ("remind", "task") and re.search(r"(잡아|넣어|추가해|추가\s*해|등록해|등록\s*해|만들어)\S*\s*[.!]?\s*$", t) \
            and not re.search(r"(알려|알림|깨워|말해|불러|백업|할\s*일|메모|타이머|알람|장보기|목록|폴더|파일)", t) \
            and (re.search(r"(일정|약속|회의|미팅|모임|면접|수업|스케줄|레슨|진료|예약)", t) or re.search(r"(잡아|넣어)\S*\s*[.!]?\s*$", t)):
        what = re.sub(r"\s*(일정\s*)?(을|를)?\s*(좀\s*)?(잡아|넣어|추가해|추가\s*해|등록해|등록\s*해|만들어)\S*\s*[.!]?\s*$", "", sch["text"]).strip() or "일정"
        out.update(intent="notyet", args={"say": f"반복 일정은 자비스가 캘린더에 넣지 못해요. 캘린더 앱에서 반복으로 만들어 주세요. 대신 '{(t[:t.find(sch['text'])] if t.find(sch['text']) > 0 else '').strip()} {what} 알려줘'라고 하시면 그때마다 알려 드려요. 아무것도 넣지 않았어요."})
        return out   # '매주 월요일 9시 회의 잡아' (전에는 '회의 잡아'라는 말을 알림으로 맞췄음)
    if sch:
        if sch.get("kind") == "remind" and (_CAL.search(t) or _MAIL.search(t)) and re.search(r"알려\s*(줘|주세요|줄래)?\s*$", t) \
                and re.match(r"^\s*(오늘|내일|그날|새|안\s*읽은)?\s*(일정|스케줄|메일|이메일)", sch["text"]):
            # '매일 아침 9시에 일정 알려줘' 는 그 시각에 실제로 일정을 보고 알려 주는 일
            sch["kind"], sch["text"] = "task", ("오늘 일정 알려줘" if _CAL.search(t) else "새 메일 확인해줘")
        elif sch.get("kind") == "remind" and re.fullmatch(r"\s*(오늘\s*)?(날씨|뉴스|오늘\s*뉴스|환율|달러\s*환율|미세먼지)\s*(좀)?\s*", sch["text"]) and re.search(r"알려\s*(줘|주세요|줄래)?\s*$", t):
            sch["kind"], sch["text"] = "task", f"오늘 {sch['text'].replace('오늘', '').strip()} 알려줘"   # '매일 아침 7시에 날씨 알려줘': 그때 날씨를 보고 알려 줌 (전에는 '날씨'라는 말만 알렸음)
        out.update(intent="schedule", args=sch)
        return out
    m = re.search(r"^(.+?)\s*(?:에\s*대해(?:서)?|을|를|좀)?\s*(?:공부해|배워|학습해|알아봐\s*둬|찾아서 익혀)", t)
    if m:
        if re.fullmatch(r"(이거|그거|저거|이것|그것|이\s*내용|그\s*내용)", m.group(1).strip(" .,")):
            out.update(intent="notyet", args={"say": "무엇을 배울지 말씀해 주세요. 예: '파이썬 데코레이터 공부해'. 화면에 있는 글이면 복사한 뒤 '복사한 거 요약해'라고 해 주세요."})
            return out   # '이거 배워': 전에는 '이거'를 검색했음
        out.update(intent="learn", args={"topic": m.group(1).strip(" .,")}, topic=m.group(1).strip(" .,"))
        return out
    m = _FOLDER.search(t)
    if m and re.search(r"(고쳐|수정|추가|만들어|바꿔|구현)", t) and not _CONVERT.search(t) and not _THUMB.search(t) \
            and not re.search(r"(라는|이라는|새)\s*폴더\s*(하나\s*)?(를|을|좀)?\s*(만들어|생성)", t):   # 'D:\녹화에 클립이라는 폴더 만들어'는 폴더 만들기
        out.update(intent="code_project", args={"folder": m.group(1).strip().strip('"'), "goal": t})
        return out
    if re.search(r"(브라우저|사이트|웹에서|홈페이지)", t) and re.search(r"(해줘|해 줘|들어가|찾아|눌러|열어)", t) and not web_search_args(t):
        u = _URL.search(t)
        out.update(intent="browse", args={"goal": t, "url": u.group(0) if u else ""})
        return out
    if re.fullmatch(r"(방금|아까)\s*(기억한|저장한|기억해\s*둔)\s*(거|것|말)?\s*(은|는|을|를)?\s*(취소|취소해\S*|잊어\S*|지워\S*|빼\S*)|(그거|그건|그\s*말|방금\s*거)\s*(은|는)?\s*(기억|저장)\s*(하지\s*마|안\s*해도\s*돼|하지\s*말아\S*|하지\s*말고)", t.strip().rstrip(".! ")):
        out.update(intent="forget", args={"what": ""})   # 방금 기억한 것 (잊기 전에 물음)
        return out
    if re.fullmatch(r"(너|자비스)\s*(나|날|저)\s*(알아|기억해|누군지\s*알아)\s*[?？]?", t.strip()):
        out.update(intent="memory_view", args={"query": "", "fixed": False})   # '너 나 알아?': 기억하는 것 보기 (전에는 대화). '나 누구야'는 전처럼 이름
        return out
    if any(w in t for w in ("잊어", "지워줘 기억", "기억 지워")):
        what = re.sub(r"(잊어\S*|기억 지워\S*)", "", t).strip()
        what = re.sub(r"\s*(한다는|하다는|라는|다는|이라는|란)\s*(거|것|말|얘기)?\s*(은|는|을|를)?$", "", what).strip()   # '커피 좋아한다는 거 잊어' -> '커피 좋아'
        what = re.sub(r"\s*(거|것|얘기|말)\s*(은|는|을|를)?$", "", what).strip()
        out.update(intent="forget", args={"what": "" if re.fullmatch(r"(그거|그것|방금\s*거|방금\s*그거|그|이거|방금|아까\s*거|(방금|아까|내가)\s*(한|말한|기억한|기억하라고\s*한))?", what) else what})   # '방금 한 말 잊어': 방금 기억한 것
        return out
    m = re.fullmatch(r"(.{1,10}?)\s*(의\s*)?(메일|이메일)?\s*주소\s*(가|는|좀)?\s*(뭐야|뭐지|뭐였지|알려\s*줘|알려줘|뭐더라)", t.strip().rstrip("? "))
    if m and not re.search(r"(아이피|ip|내\s*컴|웹|사이트)", t, re.I):   # '김팀장 메일 주소 뭐야': 정결 님이 알려 준 기억에서만
        who = re.sub(r"\s*(가|는|좀|의)$", "", m.group(1).strip())
        out.update(intent="memory_view", args={"query": re.sub(r"\s+", " ", f"{who} {m.group(3) or ''} 주소").strip(), "fixed": False, "require": who})
        return out
    if _WINLAYOUT.search(t):
        m = re.search(r"(\S+?)\s*(?:용|으로|로)?\s*창\s*(?:배치|위치|자리|정렬)", t)
        nm = m.group(1) if m and not re.search(r"^(지금|이|현재|내|저|그)$", m.group(1)) else "기본"
        nm = re.sub(r"(용|으로|로)$", "", nm.strip("'\"“”‘’")) or "기본"
        if re.search(r"(목록|뭐\s*(있|저장))", t):
            op = "list"
        elif re.search(r"(저장\s*해|기억\s*해|남겨)", t):
            op = "save"
        elif re.search(r"(돌려|되돌|불러|복원|맞춰|적용|해\s*줘|로\s*바꿔)", t):
            op = "restore"
        else:
            op = ""
        if op:
            out.update(intent="window_layout", args={"op": op, "name": nm})
            return out
    if re.fullmatch(r"\s*(내가\s*기억\s*(하라고|해\s*달라고)\s*한\s*(거|것|것들|거\s*다)|나에\s*대해\s*(뭐|뭘|무엇을)?|내\s*정보\s*(뭐|뭘)?)\s*(다|전부)?\s*(뭐|뭘)?\s*(알고\s*있어|알아|보여\s*줘|보여줘|뭐야|있어)\S*\s*\??\s*", t):
        out.update(intent="memory_view", args={"query": "", "fixed": False})   # '나에 대해 뭐 알아', '내가 기억하라고 한 거 다 보여줘' (전에는 그냥 대화)
        return out
    if re.fullmatch(r"(내|네|너의|니)?\s*기억\s*(들)?\s*(을|를)?\s*(다|전부|모두)?\s*(좀\s*)?(보여\s*줘|보여줘|알려\s*줘|알려줘|보여|목록)\s*\??", t.strip()):
        out.update(intent="memory_view", args={"query": "", "fixed": False})   # '내 기억 다 보여줘' (전에는 그냥 대화)
        return out
    if re.fullmatch(r"(너\s*)?(지금\s*)?(나\s*에\s*대해서?\s*|나에\s*대해서?\s*)?(뭐|뭘|무엇|어떤\s*거|어떤\s*걸|뭐뭐)\s*(을|를)?\s*(좀\s*)?기억\s*(하고\s*있어|하고\s*있니|하고\s*있는데|해|하니|하나|하는데|하고\s*있어요)\s*\??", t.strip()) \
            or re.fullmatch(r"(너\s*)?(나|저|정결)\s*(에\s*대해서?|에\s*관해서?)\s*(뭐|뭘|무엇|얼마나)\s*(알아|아니|알고\s*있어|아는데)\s*\??", t.strip()):
        out.update(intent="memory_view", args={"query": "", "fixed": False})   # '뭐 기억하고 있어' (전에는 언어 모델이 없으면 답을 못 했음)
        return out
    if re.search(r"기억\s*(해|하니|하나|하고\s*있어|나|났어|나니|하지)\s*\?|기억\s*(하니|하나|나니|나\??)$", t.strip()) \
            or (re.search(r"기억해", t) and re.search(r"(뭐|뭘|언제|어디|무슨|누구|어떤|했는지|인지)", t) and t.strip().endswith("?")):
        # '오늘 뭐 했는지 기억해?' 는 물음 → 저장하지 않고 찾아서 답함
        if re.search(r"(오늘|어제)\S*\s*(내가\s*)?(뭐|뭘|무슨\s*일)\s*(했|했는지)", t):
            out.update(intent="activity", args={})
        elif (mm := re.match(r"^(내가|제가|내|나의|제|저의|우리)?\s*(.{1,20}?)\s*(은|는|이|가|을|를)?\s*기억\s*(해|하니|하나|하고\s*있어|하지)\s*\??$", t.strip())) \
                and not re.search(r"(뭐|뭘|언제|어디|무슨|누구|어떤|했|한|얘기|말)", mm.group(2)):
            out.update(intent="memory_view", args={"query": mm.group(2), "fixed": False})   # '내 생일 기억해?'
        else:
            out.update(intent="recall", args={"text": t})
        return out
    if re.search(r"기억해야\s*(할|될|하는)|기억할\s*(거|것|게|일)\s*(뭐|있어|알려)", t):
        out.update(intent="briefing", args={})   # '오늘 기억해야 할 거': 저장이 아니라 오늘 할 일·일정 (전에는 '오늘 할 거'를 기억으로 저장했음)
        return out
    if re.search(r"(내가|제가)?\s*(뭐|뭘|무엇)\s*(을|를)?\s*(좀\s*)?기억\s*(하라고|해\s*달라고|해\s*두라고|해\s*놓으라고)\s*(했|했었)", t):
        out.update(intent="memory_view", args={"query": "", "fixed": False})   # '내가 뭐 기억하라고 했지'
        return out
    if "기억해" in t:
        fact = re.sub(r"\s+", " ", re.sub(r"(이거\s*)?기억해\S*", "", t)).strip(" .,:")
        fact = re.sub(r"^(줘|줄래|주세요|둬|놔|봐|두고|놓고)\s+", "", fact)   # '기억해 줘 우리 집 ...' (전에는 '줘 우리 집 ...'으로 남김)
        fact = re.sub(r"\s+(줘|둬|놔|둬요|놔요|줘요|두고|놓고|줄래|주세요|둬줘|놔줘|놓아\s*줘|두어\s*줘)$", "", fact)
        if re.fullmatch(r"(줘|둬|놔|줘요|둬요|줄래|주세요|좀|꼭|잘)*", fact.replace(" ", "")):
            fact = ""   # '기억해 줘'만 말하면 기억할 게 없음 (전에는 '기억해줘'를 기억했음)   # '... 기억해 둬' (전에는 '... 둬'까지 기억했음)
        fact = re.sub(r"^(내|제)\s*이름\s+(\S+?)(이야|야|예요|에요|입니다)$", r"\1 이름은 \2", fact)
        fact = re.sub(r"(?<=[가-힣A-Za-z0-9])(이라고|라고)$", "", fact)   # '주차 3층 B구역이라고 기억해' -> '주차 3층 B구역' (전에는 '이라고'까지 남겼음)
        fact = re.sub(r"(?<=[가-힣])(다)고$", r"\1", fact)   # '열쇠 서랍에 뒀다고' -> '열쇠 서랍에 뒀다'
        out.update(intent="remember", args={"fact": fact})
        return out
    if _STEAM.search(t) and re.search(r"(켜|실행|틀어|시작|하자|돌려|목록|뭐|무슨|어떤|깔려|설치)", t):
        if re.search(r"(목록|뭐|무슨|어떤|깔려|설치된|있어)", t) and not re.search(r"(켜|실행|틀어|하자)", t):
            out.update(intent="steam", args={"op": "list"})
            return out
        name = ""
        for pat in (r"(?:스팀|steam)\s*(?:에서|으로|로)?\s*(.+?)\s*(?:게임)?\s*(?:좀\s*)?(?:켜|실행|틀어|시작|하자|돌려)",
                    r"^(.+?)\s*(?:게임)?\s*(?:을|를)?\s*(?:스팀|steam)\s*(?:에서|으로|로)"):
            m = re.search(pat, t, re.I)
            if m and m.group(1).strip():
                name = re.sub(r"\s*(을|를)$", "", m.group(1).strip())
                break
        if not name and re.fullmatch(r"(스팀|steam)\s*(앱|프로그램)?\s*(좀\s*)?(켜|열어|실행해|실행|띄워)\S*", t.strip(), re.I):
            out.update(intent="act", args={"op": "open_app", "target": "스팀"})   # '스팀 켜줘': 스팀 프로그램 (전에는 어떤 게임인지 물었음)
            return out
        out.update(intent="steam", args={"op": "run", "name": name})
        return out
    if re.search(r"다운(로드)?\S*\s*(알림)?\s*(그만|꺼|취소|안\s*알려)", t) and "정리" not in t:
        out.update(intent="downloads", args={"op": "stop"})
        return out
    if _DLWATCH.search(t):
        rest = t[_DLWATCH.search(t).end():]
        then = bool(re.search(r"(꺼|끄|종료|재시작|재부팅|잠가|잠그|절전|열어|실행|정리|옮겨)", rest))
        out.update(intent="downloads", args={"op": "start", **({"then": rest.strip()} if then else {})})   # '다운로드 끝나면 컴퓨터 꺼줘': 알리기만 (끄지 않음)
        return out
    if _CLIPHIST.search(t) or re.search(r"복사\s*기록\S*\s*(켜|꺼|지워|비워)", t):
        if re.search(r"(켜)", t):
            op = "on"
        elif re.search(r"(꺼|그만)", t):
            op = "off"
        elif re.search(r"(지워|비워)", t):
            op = "clear"
        else:
            m = re.search(r"(\d+)\s*번\S*\s*(다시\s*)?(복사|붙여|가져)", t)
            op, n = ("copy", int(m.group(1))) if m else ("show", 0)
            out.update(intent="cliphist", args={"op": op, "n": n})
            return out
        out.update(intent="cliphist", args={"op": op, "n": 0})
        return out
    m = _SNIP_SAVE.search(text.strip()) or re.search(r"(상용구|자주\s*쓰는\s*(문구|말))\s*(저장|등록|추가)\S*\s+()(\S{1,15})\s+(.+)$", text.strip(), re.S)
    if m and m.re is not _SNIP_SAVE:   # '자주 쓰는 문구 저장 인사말 안녕하세요': 이름과 내용을 띄어 쓴 것 (전에는 대화)
        out.update(intent="snippet", args={"op": "save", "name": m.group(5).strip(" '\""), "body": m.group(6).strip()})
        return out
    if m:
        out.update(intent="snippet", args={"op": "save", "name": m.group(4).strip(" '\""), "body": m.group(5).strip()})
        return out
    if re.search(r"(상용구|자주\s*쓰는\s*문구)\S*\s*(목록|뭐|보여|뭐\s*있)", t):
        out.update(intent="snippet", args={"op": "list"})
        return out
    m = re.search(r"^(.+?)\s*(문구|상용구)\s*(좀\s*)?(지워|빼|삭제)", t)
    if m:
        out.update(intent="snippet", args={"op": "remove", "name": m.group(1).strip(" '\"")})
        return out
    if re.search(r"(복사한|복사해\s*둔|클립보드)\s*(거|것|글)?\s*(는|은)?\s*몇\s*(글자|자)", t):
        out.update(intent="charcount", args={"clipboard": True, "text": ""})   # '방금 복사한 거 몇 글자' (전에는 언어 부품으로 갔음)
        return out
    if _CHARCOUNT.search(t):
        out.update(intent="charcount", args={"clipboard": bool(re.search(r"(복사|클립보드)", t)),
                                              "text": (re.search(r"[\"'“‘](.+?)[\"'”’]", t) or [None, ""])[1]})
        return out
    if _WORLDTIME.search(t) or re.fullmatch(r"\s*\S{1,10}\s*(은|는|에선|에서는)?\s*(지금\s*)?몇\s*시\s*\??\s*", t):   # '도쿄 몇 시' ('야' 없이, 전에는 대화)
        from jarvis.mind.worldtime import MULTI, places

        if any(k != "한국" and k != "서울" for _, k in places(t)) or any(k in t for k in MULTI):
            out.update(intent="worldtime", args={"text": t})
            return out
        if re.search(r"(서울|한국)\S*\s*(은|는)?\s*(지금\s*)?몇\s*시", t):
            out.update(intent="clock", args={})
            return out
    if re.search(r"채팅\S*\s*(\d+\s*번\S*\s*)?(좀\s*)?(가려|블라인드|숨겨)", t):
        m = re.search(r"(\d+)\s*번", t)
        nk = re.search(r"^(.+?)\s*(?:님)?\s*(?:의|이|가)?\s*(?:마지막\s*)?채팅", t)
        nick = nk.group(1).strip() if nk and not m and not re.search(r"(방금|아까|그|저|이|치지직|방송)$", nk.group(1).strip()) else ""
        out.update(intent="chzzk_chat", args={"op": "blind", "n": int(m.group(1)) if m else 0, "nick": nick})
        return out
    if re.search(r"(자체\s*(언어\s*)?모델|selflm)", t, re.I) and not re.search(r"(만들어|코드|짜\s*줘)", t) \
            or re.search(r"(너|자비스)\S*\s*(얼마나|많이|어디까지)\s*(컸|자랐|배웠|성장|똑똑해)", t):
        out.update(intent="selflm_status", args={})
        return out
    if re.fullmatch(r"\s*(우리\s*|회사\s*)?서버\s*(들)?\s*(상태|괜찮아|괜찮니|문제\s*(있어|없어)|다운\s*(됐어|된\s*거\s*있어)|죽었어|살아\s*있어|어때)\s*\??\s*", t):
        out.update(intent="zabbix", args={"op": "show", "min": 0})   # '서버 상태' (마크 서버가 아니면): 자빅스 문제 목록, 보기만 (전에는 대화)
        return out
    if re.fullmatch(r"\s*(우리\s*|회사\s*)?서버\s*(를|을|좀)?\s*(꺼|끄|꺼줘|종료해?|내려|재시작해?|재부팅해?|다시\s*켜)\S*\s*", t):
        out.update(intent="notyet", args={"say": "서버를 끄거나 다시 켜는 일은 자비스가 하지 않아요 (쓰는 사람이 튕기거나 서비스가 멈춰요). 서버에서 직접 해 주세요. 아무것도 하지 않았어요."})
        return out   # '서버 꺼' (전에는 '서버'라는 프로그램을 닫으려 했음)
    if re.fullmatch(r"\s*(내\s*)?(컴퓨터|컴|pc|PC|피씨)\s*(사양|스펙)\s*\??\s*", t):
        out.update(intent="system", args={"op": "specs"})   # '컴퓨터 사양' (전에는 대화)
        return out
    if re.search(r"(자빅스|zabbix)", t, re.I):
        if re.search(r"(알림|알려)", t) and re.search(r"(그만|끄|꺼|말아|하지\s*마|안\s*해도)", t):
            out.update(intent="zabbix", args={"op": "watch_off"})
        elif re.search(r"(생기면|뜨면|나면|올라오면)", t) and re.search(r"(알려|알림)", t) or re.search(r"알림\s*(켜|시작)", t):
            out.update(intent="zabbix", args={"op": "watch_on"})
        else:
            sev = {"재해": 5, "disaster": 5, "심각": 4, "높음": 4, "high": 4, "보통": 3, "average": 3, "경고": 2, "warning": 2}
            m = next((v for k, v in sev.items() if k in t.lower()), 0)
            out.update(intent="zabbix", args={"op": "show", "min": m})
        return out
    if re.search(r"(유튜브|유튭|youtube)", t, re.I) and re.search(r"(구독자|조회\s*수|조회수|영상\s*(통계|반응)|채널\s*(통계|정보|숫자))", t) \
            and not re.search(r"(채팅|슈퍼챗|썸네일|라이브\s*채팅)", t):
        out.update(intent="youtube_stats", args={"op": "videos" if re.search(r"(조회|영상)", t) else "subs"})
        return out
    if re.search(r"(최근|지난|새)\s*영상\S*\s*(조회\s*수|조회수|반응|좋아요)", t):
        out.update(intent="youtube_stats", args={"op": "videos"})
        return out
    if re.search(r"(팔로워|팔로우|구독자)", t) and re.search(r"(몇\s*명|수|누구|최근|새로|늘었|얼마|알려|보여)", t) and not re.search(r"(만\s*채팅|전용|모드)", t):
        op = "subscribers" if "구독자" in t else ("followers" if re.search(r"(누구|최근|새로\s*팔로)", t) else "count")
        out.update(intent="chzzk_channel", args={"op": op})
        return out
    if re.search(r"(트위터|트윗|엑스|(?<![A-Za-z])[xX](?![A-Za-z])|인스타\S*|스레드|쓰레드|페이스북|페북|틱톡|블로그|카페|커뮤니티|팬카페)\s*(에|에다|으로|로)?\s*(글\s*)?(좀\s*)?(올려|게시|포스팅|공유|보내|트윗)", t) \
            and not re.search(r"(디스코드|디코)", t):
        out.update(intent="notyet", args={"say": "그 SNS에 글 올리기는 아직 못 해요 (연결해 둔 곳이 없어요). 글은 디스코드('디스코드에 \"오늘 8시 방송\" 올려줘')에만 올릴 수 있어요. 아무것도 올리지 않았어요."})
        return out   # '트위터에 올려 방송 시작': 전에는 방송을 켜려 했음
    m = re.fullmatch(r"\s*(?:디스코드|디코)\S*\s*(?:에|에다)?\s*(?:좀\s*)?(?:보내|올려|써)\S*\s*[:：]?\s+(.{2,200}?)\s*", t)
    if m and not re.search(r"(읽어|보여|확인|뭐|\?)", m.group(1)):   # '디스코드에 올려 오늘 방송 8시': 그 글을 올림 (올리기 전에 물음, 전에는 최근 메시지를 읽었음)
        out.update(intent="discord_post", args={"op": "say", "message": m.group(1).strip(" '\"“”")})
        return out
    if re.fullmatch(r"\s*(디스코드|디코)\s*(창)?\s*(을|를|좀)?\s*(맨\s*)?(앞으로|위로)\s*(가져와|띄워|꺼내|보여)?\S*\s*", t):
        out.update(intent="window_focus", args={"name": "디스코드"})   # '디코 앞으로': 창 앞으로 (전에는 최근 메시지를 읽었음)
        return out
    if re.search(r"(디스코드|디코)\s*(알림|소리)\s*(좀\s*)?(꺼|끄|켜|줄여|없애)", t):
        out.update(intent="notyet", args={"say": "디스코드 알림은 디스코드 앱의 사용자 설정 > 알림에서 바꿔 주세요. 아무것도 바꾸지 않았어요."})   # 전에는 최근 메시지를 읽었음
        return out
    if re.search(r"(디스코드|디코)\S*\s*(에|에서)?\s*(누구|몇\s*명)\s*(접속|들어와|온라인|있)", t):
        out.update(intent="notyet", args={"say": "디스코드에 누가 접속해 있는지는 아직 못 봐요. 최근 메시지는 '디코 메시지 읽어'로 볼 수 있어요."})   # 전에는 최근 메시지를 읽었음
        return out
    if re.search(r"(디스코드|디코)", t) and re.search(r"(보내|올려|알려|공지해|써)\s*줘?", t) and not re.search(r"(읽어|보여|확인|새\s*메시지|뭐\s*왔)", t):
        if re.search(r"방송\s*(시작|켰|켠)\S*\s*(알림|공지)|방송\s*(시작|켰|켠)\S*\s*(좀\s*)?(알려|공지해)", t):
            out.update(intent="discord_post", args={"op": "announce"})
            return out
        q = re.search(r"[\"'“‘](.+?)[\"'”’]", text)
        m = q or re.search(r"(?:디스코드|디코)\S*\s*(?:공지\S*\s*)?(?:채널\S*\s*)?(?:에|에다|으로|로)\s*(.+?)\s*(?:이?라고\s*)?(?:좀\s*)?(?:보내|올려|써)", t)
        if not q and re.search(r"(스샷|스크린\s*샷|캡처|캡쳐|사진|이미지|그림|파일|영상|클립|움짤)\S*\s*(좀\s*)?(보내|올려)", t):
            out.update(intent="notyet", args={"say": "디스코드에 사진·파일 올리기는 아직 못 해요. 글은 '디스코드에 \"오늘 8시 방송\" 올려줘'처럼 말씀하시면 올려요 (아무것도 올리지 않았어요)."})
            return out   # 전에는 '스샷'이라는 글자를 올리려 했음
        if not q and not (m and m.group(1).strip()) and re.search(r"(?:디스코드|디코)\S*\s*(?:에|에다|으로|로)?\s*(?:좀\s*)?(?:보내|올려|써)\S*\s*$", t):
            out.update(intent="notyet", args={"say": "디스코드에 무엇을 올릴지 말씀해 주세요. 글은 '디스코드에 \"오늘 8시 방송\" 올려줘'처럼 말하면 올려요. 사진·파일 올리기는 아직 못 해요 (아무것도 올리지 않았어요)."})
            return out   # '디스코드에 올려줘'만: 전에는 최근 메시지를 읽었음
        if m and m.group(1).strip():
            msg = m.group(1).strip()
            if not q:   # '방송 시작했다고 올려줘' -> '방송 시작했다' (전하는 말끝 '고'만 뺌, 따옴표로 준 말은 그대로)
                msg = re.sub(r"(?<=[가-힣])(다|라|자|냐)고$", r"\1", msg)
            if not q and re.fullmatch(r"(방송|휴방|일정)?\s*(공지|알림|안내)\s*(글)?", msg):   # '디스코드에 방송 공지 올려줘': '방송 공지'라는 글을 올리지 않고 초안부터
                out.update(intent="notice", args={"detail": t})
                return out
            out.update(intent="discord_post", args={"op": "say", "message": msg})
            return out
    m = re.fullmatch(r"\s*(디스코드|디코)\s*(에|에다)?\s*공지\s*[:：]?\s*(.{2,200}?)\s*", t)
    if m and not re.search(r"(뭐|확인|보여|읽어|있어|왔어|봐|어때|\?)", m.group(3)):   # '디코 공지: 오늘 쉽니다' (전에는 최근 메시지를 읽었음): 올리기 전에 물음
        out.update(intent="discord_post", args={"op": "say", "message": m.group(3).strip(" '\"“”")})
        return out
    m = _CHAT_NOTICE.search(t)
    if m:
        out.update(intent="chzzk_chat", args={"op": "notice", "message": m.group(4).strip(" '\"“”")})
        return out
    if re.search(r"(치지직|방송)?\s*채팅", t):
        m = _CHAT_SEND.search(text.strip())
        if m and m.group(4).strip():
            out.update(intent="chzzk_chat", args={"op": "send", "message": m.group(4).strip()})
            return out
    if _CHAT_SET.search(t) and re.search(r"(채팅|슬로우|저속|팔로워|구독자|매니저|이모)", t):
        a = {"op": "settings"}
        if re.search(r"채팅\s*(창\s*)?(을|좀)?\s*(얼려|얼리|녹여)", t):   # '채팅 얼려': 매니저만 채팅 (바꾸기 전에 물음)
            out.update(intent="chzzk_chat", args={"op": "set", "chatAvailableGroup": "ALL" if re.search(r"(풀|녹|해제|그만)", t) else "MANAGER"})
            return out
        if re.search(r"(켜|걸어|해\s*줘|바꿔|로\s*해|설정해|만\s*하게|만\s*쓰게)", t) and not re.search(r"(보여|뭐|어때|알려)", t):
            off = bool(re.search(r"(꺼|풀어|해제|없애)", t))
            if re.search(r"(슬로우|저속)", t):
                n = re.search(r"(\d+)\s*(초|분)", t)
                sec = 0 if off else ((int(n.group(1)) * (60 if n.group(2) == "분" else 1)) if n else 5)
                a = {"op": "set", "chatSlowModeSec": sec}
            elif re.search(r"이모", t):
                a = {"op": "set", "chatEmojiMode": not off}
            elif re.search(r"본인\s*인증", t):
                a = {"op": "set", "chatAvailableCondition": "NONE" if off else "REAL_NAME"}
            else:
                g = "ALL" if off else ("FOLLOWER" if "팔로워" in t else "SUBSCRIBER" if "구독자" in t else "MANAGER")
                a = {"op": "set", "chatAvailableGroup": g}
        elif re.search(r"(꺼|풀어|해제|없애)", t):
            if re.search(r"(슬로우|저속)", t):
                a = {"op": "set", "chatSlowModeSec": 0}
            elif re.search(r"이모", t):
                a = {"op": "set", "chatEmojiMode": False}
            elif re.search(r"본인\s*인증", t):
                a = {"op": "set", "chatAvailableCondition": "NONE"}
            else:
                a = {"op": "set", "chatAvailableGroup": "ALL"}
        out.update(intent="chzzk_chat", args=a)
        return out
    if re.fullmatch(r"\s*(내가|나)\s*(집에\s*)?(나가면|들어오면|오면|도착하면|외출하면|퇴근하면|자면|일어나면)\s*(알려\s*줘|알려줘|말해\s*줘|불\s*\S+|\S{1,10})?\s*", t):
        out.update(intent="notyet", args={"say": "정결 님이 나가거나 들어오는 것은 제가 알 수 없어서, 그때 맞춰 하는 건 아직 못 해요. '30분 뒤에 알려줘'처럼 시각으로 말씀해 주시면 해요. 아무것도 하지 않았어요."})
        return out   # '내가 나가면 알려줘': 전에는 대화
    if re.search(r"(제목|타이틀|태그)\S*\s*(좀\s*)?(추천|지어|짓|아이디어|뭐가\s*좋|뭐로\s*할|생각해|골라|만들어)", t):
        out.update(intent="chat")   # '오늘 방송 제목 추천': 같이 생각하기 (방송 설정을 보거나 바꾸지 않음, 전에는 지금 설정을 봤음)
        return out
    if _LIVESET.search(t) and not re.search(r"(일정|공지|요약)", t) and (not re.search(r"채팅", t) or re.search(r"카테고리", t)):   # 카테고리 저스트 채팅
        m = re.search(r"(제목|타이틀|카테고리|태그)\S*\s*[\"'“‘]?(.+?)[\"'”’]?\s*(?:으로|로)\s*(?:좀\s*)?(?:(?:바꿔|변경|설정|해\s*줘|정해)|$)", t)   # '방송 카테고리 마인크래프트로'도 바꾸기 (바꾸기 전에 물음)
        what = re.search(r"(제목|타이틀|카테고리|태그)", t).group(1)
        key = {"제목": "title", "타이틀": "title", "카테고리": "category", "태그": "tags"}[what]
        m2 = re.search(r"(제목|타이틀|카테고리|태그)\s*(을|를)?\s*(좀\s*)?(바꿔\s*줘|바꿔줘|바꿔|변경해\s*줘|변경해줘)\s*[:：]?\s*[\"'“‘]?(.+?)[\"'”’]?\s*(으로|로)?$", t)
        if m:
            out.update(intent="live_setting", args={"op": "set", "field": key, "value": m.group(2).strip()})
        elif m2:   # '방송 제목 바꿔줘 오늘은 마크': 바꿀 말이 뒤에 (바꾸기 전에 물음)
            out.update(intent="live_setting", args={"op": "set", "field": key, "value": m2.group(5).strip()})
        else:
            out.update(intent="live_setting", args={"op": "get"})
        return out
    if re.search(r"(원격\s*켜기|원격으로\s*켤)\S*\s*(등록|저장|추가)", t):
        m = re.search(r"[:：]\s*(.+?)\s*[=:：]\s*([0-9A-Fa-f]{2}(?:[:-]?[0-9A-Fa-f]{2}){5})", text)
        out.update(intent="wol", args={"op": "add", "name": m.group(1).strip() if m else "", "mac": m.group(2) if m else ""})
        return out
    if _WOL.search(t) and not re.search(r"(꺼|끄|재시작|절전|상태|마크|마인크래프트)", t):
        m = re.search(r"^(.+?)\s*(?:을|를)?\s*(?:좀\s*)?(?:원격\s*(?:으로)?\s*)?(?:켜|부팅)", t)
        nm = re.sub(r"\s*(을|를)$", "", m.group(1).strip()) if m else ""
        out.update(intent="wol", args={"op": "wake", "name": nm})
        return out
    if _SCHEDIMG.search(t):
        out.update(intent="schedule_image", args={})
        return out
    if _DICE.search(t):
        m = _DICE.search(t)
        out.update(intent="random", args={"op": "dice", "n": int(m.group(1)) if m.group(1) else 1})
        return out
    if _COIN.search(t):
        out.update(intent="random", args={"op": "coin"})
        return out
    mr_ = re.search(r"(\d+)\s*(?:부터|에서|~|-)\s*(\d+)\s*(?:까지)?\s*(?:중|사이)?(?:에서|에)?\s*(?:숫자\s*)?(?:아무거나\s*)?(?:하나|한\s*개)", t)
    if (re.search(r"(랜덤|아무|무작위)", t) or mr_) and re.search(r"(\d+)\s*(?:부터|에서|~|-)\s*(\d+)", t) and not _RANGE_PICK.search(t) \
            and not re.search(r"(시|분|월|일|페이지|번째)\s*(부터|에서|~|-)", t):
        mm_ = re.search(r"(\d+)\s*(?:부터|에서|~|-)\s*(\d+)", t)
        lo_, hi_ = sorted((int(mm_.group(1)), int(mm_.group(2))))
        out.update(intent="random", args={"op": "number", "lo": lo_, "hi": hi_})   # '랜덤 숫자 1부터 6', '1부터 100 중에 하나' (전에는 1~100 이나 대화)
        return out
    if re.search(r"(랜덤|아무)\s*(으로|로)?\s*(숫자|번호)\s*(하나|한\s*개)?", t) and not _RANGE_PICK.search(t):
        out.update(intent="random", args={"op": "number", "lo": 1, "hi": 100})
        return out
    if re.fullmatch(r"가위\s*바위\s*보\S*", t.strip()):
        out.update(intent="random", args={"op": "pick", "items": "가위, 바위, 보"})
        return out
    m = _RANGE_PICK.search(t)
    if m:
        out.update(intent="random", args={"op": "number", "lo": int(m.group(1)), "hi": int(m.group(2))})
        return out
    m = _ROULETTE.search(t)
    if m and m.group(3).strip():
        out.update(intent="random", args={"op": "pick", "items": m.group(3).strip()})
        return out
    m = _LIST_PICK.search(t)
    if m and re.search(r"(,|，|/|랑|하고|또는|아니면)", m.group(1)):
        out.update(intent="random", args={"op": "pick", "items": m.group(1)})
        return out
    sp = (m and m.group(1)) or (re.fullmatch(r"\s*((?:\S{1,8}\s+){1,4}\S{1,8})\s*(?:하나\s*)?(?:좀\s*)?(?:골라|정해)\s*(?:줘|줄래|봐|주라)?\s*", t) or [None, None])[1]
    if sp and re.fullmatch(r"(\S{1,8}\s+){1,4}\S{1,8}", sp.strip()) \
            and not re.search(r"(^|\s)(뭐|뭘|어떤|무슨|어느|이|그|저|이거|그거|이것|파일|메일|노래|음악|영상|사진|하나|좀|아무거나|메뉴|점심|저녁|아침|오늘|내일|옷|이름|색|색깔|게임|영화|책|곡|음식|선물|장소|날짜|시간|대신|나|내)(\s|$)", sp.strip()):
        out.update(intent="random", args={"op": "pick", "items": ", ".join(sp.split())})   # '짜장 짬뽕 골라줘' (전에는 대화)
        return out
    if re.search(r"(화면\s*)?녹화\S*\s*(파일|한\s*거|영상)?\s*(은|는|이|가)?\s*(어디\s*(에\s*)?(있어|저장\S*)|어딨어|어디야|폴더\s*(열어|어디|보여))", t) \
            or re.fullmatch(r"\s*(방금|최근|마지막|아까)\s*(화면\s*)?녹화\S*\s*(한\s*)?(파일|거|영상)?\s*(좀\s*)?(열어|틀어|보여|재생)\S*\s*", t):
        if not re.search(r"(obs|OBS|방송)", t):   # '화면 녹화 어디 저장', '방금 녹화 파일 열어': 화면 녹화 폴더·마지막 파일 (전에는 화면을 읽었거나 그런 이름의 프로그램을 찾았음)
            out.update(intent="screen_record", args={"op": "open_last" if re.search(r"(열어|틀어|보여|재생)", t) and not re.search(r"폴더", t) else "where"})
            return out
    if _SCREC.search(t):
        if re.search(r"녹화\S*\s*(좀\s*)?(그만|멈춰|중지|꺼|끝|종료|정지)", t):
            out.update(intent="screen_record", args={"op": "stop"})
            return out
        if re.search(r"녹화\s*(좀\s*)?(해|시작|떠|부탁|하자|켜)", t) or re.fullmatch(r"\s*(\d+\s*(초|분)\s*(동안\s*)?)?(지금\s*)?화면\s*녹화\s*(\d+\s*(초|분)\s*(동안)?)?\s*", t):   # '화면 녹화' (전에는 화면 읽기로 갔음)
            m = re.search(r"(\d+)\s*(초|분)", t)
            secs = (int(m.group(1)) * (60 if m.group(2) == "분" else 1)) if m else 30
            out.update(intent="screen_record", args={"op": "start", "seconds": secs})
            return out
    if _WEEKLY.search(t) and not re.search(r"(일정|약속|스케줄)", t):
        out.update(intent="weekly", args={})
        return out
    if _UNZIP.search(t) and find_path(t, True):
        out.update(intent="files", args={"op": "unzip", "path": find_path(t, True).group(1)})
        return out
    if _ZIP.search(t) and not re.search(r"(풀|해제)", t) and find_path(t):
        out.update(intent="files", args={"op": "zip", "path": find_path(t).group(1)})
        return out
    if _BIGF.search(t) or _DUPF.search(t):
        m = find_path(t)
        drv = re.search(r"(?<![A-Za-z])([A-Za-z])\s*(드라이브|드)", t)
        path = m.group(1) if m else (drv.group(1).upper() + ":\\" if drv else ("downloads" if "다운로드" in t else ""))
        out.update(intent="files", args={"op": "big" if _BIGF.search(t) else "dupes", "path": path})
        return out
    if re.fullmatch(r"(가로|너비|폭)\s*\d{2,5}\s*(px|픽셀)?\s*(으로|로)\s*(줄여|작게|축소|리사이즈)\S*|\d{1,2}\s*(%|퍼센트|프로)\s*(로)?\s*(줄여|작게|축소)\S*", t.strip()):
        pct = re.search(r"(\d{1,2})\s*(%|퍼센트|프로)", t)
        wd = re.search(r"(?:가로|너비|폭)\s*(\d{2,5})", t)
        out.update(intent="files", args={"op": "resize", "path": "", "percent": int(pct.group(1)) if pct else None,
                                         "width": int(wd.group(1)) if wd else None})   # 파일 이름 없이: 방금 다룬 사진
        return out
    if _RESIZE.search(t) and find_path(t, True) and re.search(r"\.(png|jpe?g|webp|bmp|gif|tiff?)(?=\s|$|[,.])", t, re.I):
        pct = re.search(r"(\d{1,2})\s*(%|퍼센트|프로)", t)
        wd = re.search(r"(?:가로|너비|폭)\s*(\d{2,5})|(\d{3,5})\s*(?:px|픽셀)", t, re.I)
        out.update(intent="files", args={"op": "resize", "path": find_path(t, True).group(1),
                                          "percent": int(pct.group(1)) if pct else None,
                                          "width": int(wd.group(1) or wd.group(2)) if wd else None})
        return out
    if _THUMB.search(t) and find_path(t, True):
        out.update(intent="thumbnail", args={"path": find_path(t, True).group(1),
                                              "shorts": bool(re.search(r"(쇼츠|숏츠|세로)", t))})
        return out
    if _QR.search(t):
        url = _URL.search(t)
        q = re.search(r"[\"'“‘](.+?)[\"'”’]", t)
        out.update(intent="qr", args={"data": url.group(0) if url else (q.group(1) if q else ""),
                                       "clipboard": bool(re.search(r"(클립보드|복사한)", t))})
        return out
    if _SCREEN_COPY.search(t):
        out.update(intent="screen_copy", args={})
        return out
    if _CONVERT.search(t) and find_path(t, True):
        out.update(intent="convert", args={"path": find_path(t, True).group(1),
                                             "fmt": _CONVERT.search(t).group(1).lower()})
        return out
    bare = re.search(r"(?<![\\/:\w])([^\s\\/:'\"]{1,60}\.(?:png|jpe?g|webp|bmp|gif|mp4|mkv|mov|avi|wav|m4a|mp3|flac))(?=\s|$|[,을를은는이가])", t, re.I)
    if bare and _CONVERT.search(t):   # '썸네일.png jpg로 바꿔줘': 이름만 말하면 바탕 화면·다운로드·문서·사진 폴더에서 찾음
        out.update(intent="convert", args={"path": bare.group(1), "fmt": _CONVERT.search(t).group(1).lower(), "find": True})
        return out
    if bare and _RESIZE.search(t) and re.search(r"\.(png|jpe?g|webp|bmp|gif|tiff?)$", bare.group(1), re.I):
        pct = re.search(r"(\d{1,2})\s*(%|퍼센트|프로)", t)
        wd = re.search(r"(?:가로|너비|폭)\s*(\d{2,5})|(\d{3,5})\s*(?:px|픽셀)", t, re.I)
        out.update(intent="files", args={"op": "resize", "path": bare.group(1), "find": True,
                                         "percent": int(pct.group(1)) if pct else None,
                                         "width": int(wd.group(1) or wd.group(2)) if wd else None})
        return out
    if _PWATCH.search(t):
        url = _URL.search(t)
        hours = re.search(r"(\d+)\s*시간\s*마다", t)
        op = "list" if re.search(r"(목록|뭐\s*있|보여)", t) else ("stop" if re.search(r"(그만|멈춰|빼|취소)", t) else "add")
        out.update(intent="pagewatch", args={"op": op, "url": url.group(0) if url else "",
                                               "hours": int(hours.group(1)) if hours else 3})
        return out
    if _FREE.search(t) or (re.search(r"(비어\s*(있어|있나|있니|있는지|있을까|있어요)|비었어|한가해|한가한가|시간\s*괜찮)", t)
                           and re.search(r"(오늘|내일|낼|모레|글피|요일|이번\s*주|다음\s*주|담주|\d{1,2}\s*일|오전|오후|저녁|아침)", t)):
        out.update(intent="free_time", args={})
        return out
    ga = re.fullmatch(r"\s*(오늘|어제|그저께|그제)?\s*(게임|롤|배그|마크|유튜브)\s*(을|를)?\s*(얼마나|몇\s*시간)\s*(했어|했지|봤어|했나)?\s*\??|\s*(오늘|어제)?\s*(게임|유튜브)\s*(한|본)?\s*시간\s*\??", t)
    if ga:   # '오늘 게임 얼마나 했어': 그날 화면 활동으로 프로그램별 시간 (전에는 대화)
        dw = ga.group(1) or ga.group(6) or ""
        out.update(intent="activity", args={"days_ago": 1 if dw == "어제" else (2 if dw in ("그저께", "그제") else 0)})
        return out
    if re.fullmatch(r"\s*(최근|최근에|방금|아까)\s*(시킨|한|내린)\s*(거|것|명령|말)\s*(들|목록)?\s*(보여\s*줘|뭐야|뭐였지)?\s*|\s*최근\s*명령\s*(목록)?\s*(보여\s*줘)?\s*", t):
        out.update(intent="last_commands", args={"n": 5})   # '최근 명령 보여줘' (전에는 대화)
        return out
    if _ACTIVITY.search(t):
        out.update(intent="activity", args={"days_ago": 1 if "어제" in t else (2 if re.search(r"(그저께|그제)", t) else 0)})
        return out
    if re.search(r"(마크|마인크래프트|월드|맵)", t) and re.search(r"백업", t) and re.search(r"(마크|마인크래프트)\s*(서버\s*)?(월드|맵)?\s*백업|월드\s*백업|서버\s*(월드|맵)\s*백업", t):
        listy = re.search(r"(목록|리스트|몇\s*개|있어|보여|언제)", t) and not re.search(r"(해\s*줘|떠\s*줘|만들어|해\s*놔|하자)", t)
        past = re.search(r"(었|았|했|됐)(어|다|네|음)", t)   # '백업 만들었어요' 같은 말은 새로 만들지 않고 목록만
        op = "backup_list" if listy or past else "backup"
        out.update(intent="minecraft", args={"op": op})
        return out
    if _BACKUP.search(t) and not re.search(r"녹화", t):
        m = find_path(t)
        out.update(intent="backup", args={"folder": m.group(1) if m else ""})
        return out
    if _NOTICE.search(t):
        out.update(intent="notice", args={"detail": t})
        return out
    if _VOICE.search(t) and not re.search(r"(녹음|목소리\s*(학습|복제|클론|모델))", t) \
            and not re.fullmatch(r"(목소리|음성)\s*(을|를|은|는|좀)?\s*(꺼|꺼줘|켜|켜줘|하지\s*마|그만|크게|작게|키워|줄여)\S*", t.strip().rstrip(".!? ")):
        out.update(intent="voice", args=voice_args(t))
        return out
    if _RECS.search(t) and not re.search(r"(시작|멈춰|중지|그만|켜|꺼)", t):
        m = find_path(t)
        days = re.search(r"(\d+)\s*(일|주|달)", t)
        older = int(days.group(1)) * {"일": 1, "주": 7, "달": 30}[days.group(2)] if days else 30
        move = bool(re.search(r"(옮겨|정리|치워|백업)", t))
        out.update(intent="recordings", args={"op": "move" if move else "size", "dest": m.group(1) if m else "",
                                               "older_days": older})
        return out
    if _PREP.search(t):
        out.update(intent="stream_prep", args={})
        return out
    if re.search(r"(일정|약속|회의|미팅)\S*\s*(의|에)?\s*메모\s*(를|을|좀)?\s*(추가|넣어|달아|써|적어|남겨)", t):
        out.update(intent="notyet", args={"say": "일정에 메모 달기는 아직 못 해요. 메모장에 남기려면 '메모: 치과 갈 때 보험증'처럼 말씀해 주세요. 아무것도 바꾸지 않았어요."})
        return out   # '치과 일정 메모 추가': 전에는 빈 메모를 만들었음
    mg_ = re.fullmatch(r"\s*(오늘\s*)?게임\s*(시간\s*)?(제한|만)?\s*(\d{1,2})\s*(시간|분)\s*(만|까지만|제한|으로|로)?\s*(맞춰\S*|정해\S*|걸어\S*)?\s*", t)
    if mg_ and (mg_.group(3) or mg_.group(6) or mg_.group(7)):   # '게임 시간 제한 2시간': 그만큼 뒤에 알림 (게임을 끄지는 않음, 전에는 대화)
        n_ = int(mg_.group(4)) * (3600 if mg_.group(5) == "시간" else 60)
        if 0 < n_ <= 12 * 3600:
            out.update(intent="timer", args={"op": "add", "seconds": n_, "label": "게임 시간 끝"})
            return out
    mo_ = re.fullmatch(r"\s*(게임|프로그램|앱)\s*(좀\s*)?(켜|실행|열어|틀어)\S*\s+(\S{1,12})\s*", t)
    if mo_:   # '게임 켜 롤': 그 게임 열기 (전에는 대화)
        out.update(intent="act", args={"op": "open_app", "target": mo_.group(4)})
        return out
    ml_ = re.fullmatch(r"\s*(롤|리그\s*오브\s*레전드|발로란트|발로|배그|오버워치|메이플)\s*(내\s*)?(전적|티어|랭크|승률)\s*(좀\s*)?(검색|찾아|알려|보여)?\S*\s*", t)
    if ml_:   # '롤 전적': 네이버 검색만 (계정 이름을 모르니 지어내지 않음)
        out.update(intent="search_web", args={"query": f"{ml_.group(1)} {ml_.group(3)} 검색", "site": "네이버"})
        return out
    if re.fullmatch(r"\s*(알림|알람|타이머|예약)\s*(들)?\s*(다|전부|모두)\s*(보여\s*줘|보여줘|보여|알려\s*줘|알려줘|뭐야|뭐\s*있어)\s*[?？]?\s*", t):
        out.update(intent="timer", args={"op": "list"})   # '알림 다 보여줘': 타이머·알람·반복 예약 목록 (전에는 대화)
        return out
    mrc_ = re.fullmatch(r"\s*(\d{1,3})\s*번\s*(반복\s*)?(알림|예약)\s*(을|를|좀)?\s*(꺼|끄|취소|그만|없애)\S*\s*", t)
    if mrc_ and mrc_.group(2):   # '2번 반복 알림 꺼': 2번 예약 끄기 (지우지 않음, 전에는 '2번 반복'이라는 타이머를 찾았음)
        out.update(intent="schedule", args={"op": "cancel", "id": int(mrc_.group(1))})
        return out
    ra_ = re.fullmatch(r"\s*(.{1,12}?)\s*(알림|알람)\s*((?:\d{1,3}|한|두|세)\s*(?:시간(?:\s*반)?(?:\s*\d{1,2}\s*분)?|분))\s*(뒤|후)\s*(에)?\s*(맞춰\S*|해\s*줘|해줘|줘)?\s*", t)
    if ra_ and not re.search(r"(매일|매주|마다|반복)", t):   # '회의 알림 2시간 뒤' (전에는 대화)
        return rule_understand(f"{ra_.group(3)} 뒤에 {ra_.group(1).strip()} 알림", _inner)
    mt2_ = re.fullmatch(r"\s*(.{1,12}?)\s*(알림|알람)\s*((?:오전|오후|아침|저녁|밤|새벽)?\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분|\s*반)?)\s*(에|으로|로)?\s*(맞춰\S*|해\s*줘|해줘)?\s*", t) \
        or re.fullmatch(r"\s*((?:오전|오후|아침|저녁|밤|새벽)?\s*\d{1,2}\s*시(?!\s*간)(?:\s*\d{1,2}\s*분|\s*반)?)\s*(에)?\s*(?!\s*간)(.{1,12}?)\s*(알림|알람)\s*(맞춰\S*|해\s*줘|해줘)?\s*", t)
    if mt2_ and not re.search(r"(매일|매주|마다|평일|주말|반복|\d+\s*번|\d\s*시간|뒤|후)", t):   # '취침 알림 11시', '11시 취침 알림': 그 시각에 한 번 (전에는 대화)
        tm_, what_ = (mt2_.group(3), mt2_.group(1)) if mt2_.re.pattern.startswith("\\s*(.{1,12}") else (mt2_.group(1), mt2_.group(3))
        if what_.strip() and not re.search(r"(메일|일정|방송|채팅|디코|디스코드|새\s*글)", what_):
            out.update(intent="remind", args={"at_text": f"{tm_}에 {what_.strip()} 알려줘", "text": what_.strip()})
            return out
    if re.fullmatch(r"\s*(하루에?|매일)\s*(두|세|네|2|3|4)\s*번\s*(.{1,10}?)\s*(알림|알람|알려\s*줘|알려줘)\s*", t):
        out.update(intent="notyet", args={"say": "하루 여러 번 알림은 시각을 하나씩 말씀해 주세요. 예: '매일 9시 약 알림', '매일 오후 1시 약 알림'. 아직 아무것도 맞추지 않았어요."})
        return out   # '하루 세 번 약 알림' (전에는 대화)
    if re.fullmatch(r"\s*(.{1,10}?)\s*(알림|알람)\s*(해\s*줘|해줘|맞춰\S*|켜\S*|만들어\S*)?\s*", t) and not re.search(r"(메일|일정|방송|채팅|디코|디스코드|새\s*글|목록|뭐|보여|꺼|끄|취소|소리|설정|센터|창|\d|오늘|내일|낼|모레|아침|저녁|점심|밤|새벽|오전|오후|요일|주말|평일|모닝)", t):
        what_ = re.sub(r"\s*(알림|알람).*$", "", t).strip()   # f-string 안에 역슬래시를 쓰지 않음 (파이썬 3.11 에서 문법 오류)
        out.update(intent="notyet", args={"say": f"언제 알려 드릴까요? 예: '30분마다 {what_} 알림', '매일 9시 {what_} 알림'. 아직 아무것도 맞추지 않았어요."})
        return out   # '눈 운동 알림': 시각·간격이 없으면 물음 (전에는 대화)
    dy_ = re.fullmatch(r"\s*(?:오늘\s*)?일기\s*(?:에|로)?\s*(?:좀\s*)?(?:써\s*줘|써줘|써|적어\s*줘|적어줘|적어|남겨\s*줘|남겨줘|남겨)?\s*[:：]?\s*(.*?)\s*", t)
    if re.fullmatch(r"\s*(내\s*)?(지난\s*|최근\s*|쓴\s*|썼던\s*)?일기\s*(좀\s*)?(보여\S*|읽어\S*|찾아\S*|목록)\s*", t):
        out.update(intent="memo", args={"op": "find", "query": "일기"})   # '일기 보여줘': '일기:'로 남긴 메모 (전에는 대화)
        return out
    if dy_ and not re.search(r"(보여|읽어|뭐\s*썼|뭐\s*적었|찾아|지워|삭제|\?|야\s*(하나|할까|돼|되나|겠)|할까|쓸까|하나\s*$|싶어|싶다|귀찮|까\s*$)", t):   # '오늘 일기 피곤했다': 메모에 '일기:'로 남김 (전에는 대화)
        body_ = dy_.group(1).strip(" .")
        if len(body_) < 2:
            out.update(intent="notyet", args={"say": "무슨 내용으로 쓸지 같이 말씀해 주세요. 예: '오늘 일기 오랜만에 운동했다'. 아직 아무것도 적지 않았어요."})
        else:
            out.update(intent="memo", args={"op": "add", "text": "일기: " + body_})
        return out
    if _MEMO.search(t):
        m = re.search(r"메모\s*[:：]\s*(.+)$|메모(?:에)?\s*(?:좀\s*)?(?:해|남겨|적어|추가|써|넣어)\S*\s*[:：]?\s*(.+)$|^(.+?)\s*(?:라고\s*)?메모(?:에)?\s*(?:좀\s*)?(?:해|남겨|적어|써|넣어)|^(.+?(?:다|라)고)\s*메모\s*$", t)
        dm = re.search(r"(\d+)\s*번\s*메모", t) or re.search(r"메모\s*(\d+)\s*번", t)   # '메모 3번 지워' (전에는 대화)
        if re.search(r"(지워|삭제|빼|없애)", t):   # 지우지 않고 '뺀 메모'로 표시
            out.update(intent="memo", args={"op": "drop", "number": int(dm.group(1)) if dm else (-1 if re.search(r"(방금|마지막|아까|최근)", t) else 0),
                                             "all": bool(re.search(r"(다|전부|모두)", t))})
        elif re.search(r"(보여|목록|뭐\s*있|뭐였|뭐야|뭐\s*썼|뭐\s*적었|몇\s*개)", t) and not m:
            out.update(intent="memo", args={"op": "list"})  # 방금 메모 뭐였지
        elif re.search(r"(찾아|검색)", t):
            q = re.sub(r"(메모에서|메모\s*(찾아|검색)\S*|찾아\S*|좀)", " ", t).strip()
            out.update(intent="memo", args={"op": "find", "query": re.sub(r"\s+", " ", q)})
        else:
            body = next((g for g in (m.groups() if m else ()) if g), "")
            bm = re.match(r"^(.+?)\s*(?:이라고\s*|라고\s*)?메모(?:에)?\s*(?:좀\s*)?(?:해|남겨|적어|써|넣어)\S*\s+(?:(?:줘|줄래|주세요|둬|놔)\s+)?(.+)$", t.strip())
            if bm and re.search(r"^(좀|그거|이거|다음|이렇게|이것|이\s*내용)$", bm.group(1).strip()):
                body = bm.group(2).strip()   # '이거 메모해 회의는 3시' -> '회의는 3시'
            elif bm:   # '회의 내용 메모해 내일 3시 발표' (전에는 뒤를 버렸음)
                body = f"{bm.group(1).strip()}: {bm.group(2).strip()}"
            body = re.sub(r"^(줘|줄래|주세요|둬|놔)\s+", "", body.strip())   # '메모해 줘 내일 택배 와' (전에는 '줘 내일 택배 와')
            body = re.sub(r"(?<=[가-힣])(다|라)고$", r"\1", body.strip())   # '우유 사야 한다고 메모해줘' -> '우유 사야 한다'
            ml = re.search(r"(?:^|\s)([가-힣]|[가-힣]+하)라고\s*메모", t)
            if ml and body.endswith(ml.group(1)):
                body += "라"   # '우유 사라고 메모해줘' -> '우유 사라' (전에는 '우유 사'), '휴가라고'의 '휴가'는 그대로
            out.update(intent="memo", args={"op": "add", "text": body.strip(" .")})
        return out
    if re.search(r"플러그인", t) and re.search(r"(플러그인\s*(목록|리스트|뭐\s*있|버전)|(설치|깔려|들어)\S*\s*(있는|된)\s*플러그인)", t):
        out.update(intent="plugin", args={"op": "list"})
        return out
    if re.search(r"(plugin\.yml|플러그인\s*(설정|yml))", t, re.I) and re.search(r"(점검|확인|검사|봐|살펴|맞는지|틀린)", t):
        m = find_path(t)
        f = m.group(1) if m else ""
        f = re.split(r"\s+(?:paper-)?plugin\.yml", f, flags=re.I)[0]
        f = re.sub(r"\s+[가-힣].*$", "", f).strip()
        out.update(intent="plugin", args={"op": "check", "folder": f})
        return out
    if _PLUGIN.search(t):
        build = bool(re.search(r"(빌드|컴파일)", t))
        dep = bool(re.search(r"(올려|배포|적용|넣어|설치)", t))
        m = find_path(t)
        out.update(intent="plugin", args={"op": "both" if build and dep else ("deploy" if dep else "build"),
                                           "folder": m.group(1) if m else ""})
        return out
    if re.fullmatch(r"(방금|최근|마지막|아까)?\s*(찍은\s*)?(스크린샷|스샷|캡처|캡쳐|저장한\s*화면)\s*(은|는|이|가)?\s*(어디\s*(에\s*)?(있어|있지|저장(돼|됐어|돼\s*있어|해|했어)?)|어딨어|어디야)\s*[?]?", t.strip()):
        out.update(intent="snapshot", args={"op": "find", "query": "", "days": 7})   # '방금 스샷 어디 있어': 저장한 화면 목록 (파일 자리 함께)
        return out
    if re.fullmatch(r"(이거|이것|이\s*글|이\s*문장)\s*(좀\s*)?(영어로|한국어로|일본어로|한글로)?\s*(번역|해석|요약|정리)?(해|해줘|해\s*줘|해\s*봐|좀)?\s*[?.]?", t.strip()) \
            and re.search(r"(번역|해석|요약|정리|영어로|한국어로|일본어로|한글로)", t):
        out.update(intent="clipboard", args={"task": t.replace("이거", "복사한 글").replace("이것", "복사한 글")})   # '이거 번역해': 복사해 둔 글을 번역 (없으면 복사하라고 말함)
        return out
    if _SCREEN_TR.search(t):
        out.update(intent="screen_translate", args={})
        return out
    if re.fullmatch(r"(최근|방금|마지막)\s*(에\s*)?(다운로드|다운|내려\s*받은)\s*(한\s*)?(파일|거)\s*(좀\s*)?(열어\s*줘|열어줘|열어)", t.strip().rstrip("? ")):
        out.update(intent="files", args={"op": "recent_downloads", "open": True})   # '최근 다운로드 파일 열어줘' (전에는 그런 이름의 프로그램을 찾았음)
        return out
    if re.fullmatch(r"(최근|방금|마지막|오늘)\s*(찍은\s*)?(스크린샷|스샷|캡처|캡쳐)\s*(한\s*거|한\s*것|파일|사진)?\s*(좀\s*)?(보여\s*줘|보여줘|열어\s*줘|열어줘|보여|열어)?", t.strip().rstrip("? ")):
        out.update(intent="snapshot", args={"op": "find", "query": "", "days": 1 if t.strip().startswith("오늘") else 7})   # 저장해 둔 화면 목록 (전에는 그냥 대화)
        return out
    if re.fullmatch(r"(사진|이미지|그림|jpg|jpeg|png|webp|gif|bmp|heic)\s*(을|를|좀|파일을|파일)?\s*(jpg|jpeg|png|webp|gif|bmp)\s*(로|으로)\s*((바꿔|변환)\S*)?\s*", t.strip(), re.I):   # 'png를 jpg로'도 (전에는 그냥 대화)
        out.update(intent="notyet", args={"say": "어느 사진인지 파일 이름을 말씀해 주세요. 예: '썸네일.png jpg로 바꿔줘' (아무것도 바꾸지 않았어요)."})
        return out
    if re.fullmatch(r"(용량|크기)\s*(이|가)?\s*큰\s*(파일|거)\s*(뭐야|뭐\s*있어|좀|보여\s*줘|보여줘)?", t.strip().rstrip("? ")):
        out.update(intent="files", args={"op": "big", "path": ""})
        return out
    m = re.fullmatch(r"(오늘|어제|최근에?|방금)\s*(내가\s*)?(만든|저장한|고친|수정한|작업한|바꾼|받은|다운\s*받은|다운로드한|내려\s*받은)\s*(파일|문서|거)\s*(좀\s*)?(뭐야|뭐\s*있어|보여\s*줘|보여줘|찾아\s*줘|찾아줘|목록|열어\s*줘|열어줘|열어)?", t.strip().rstrip("? "))
    if m and re.search(r"(받은|다운)", m.group(3)) and (m.group(1) not in ("오늘", "어제") or re.search(r"찾아", t)):
        m = None   # '최근에 받은 파일'은 다운로드 폴더, '오늘 다운받은 파일 찾아줘'는 파일 찾기 그대로
    if m:   # '어제 만든 파일': 바탕 화면·문서·다운로드 폴더에서 그날 바뀐 파일 (보기만)
        out.update(intent="files", args={"op": "recent_downloads", "open": False, "folder": "all",
                                         "day": {"오늘": 0, "어제": 1}.get(m.group(1), -1)})
        return out
    if re.fullmatch(r"(최근|요즘|방금|최근에\s*연|마지막에?\s*연|마지막으로\s*연)\s*(파일|문서)\s*(들)?\s*(좀\s*)?(열어|보여|뭐야|목록|띄워)\S*", t.strip().rstrip("? ")):
        out.update(intent="files", args={"op": "recent_downloads", "open": False, "folder": "all", "day": -1})   # '최근 파일 열어줘': 목록만 보이고 번호로 엶 (전에는 '최근 파일' 프로그램을 열려 했음)
        return out
    if re.search(r"(사진|이미지|그림)\s*(들|전부|모두|다)", t) and re.search(r"(png|jpe?g|webp|변환|바꿔)", t, re.I):
        out.update(intent="notyet", args={"say": "여러 사진을 한꺼번에 바꾸기는 아직 못 해요. 한 장씩 '썸네일.png jpg로 바꿔줘'처럼 말씀해 주세요 (아무것도 바꾸지 않았어요)."})
        return out   # 전에는 '바탕화면 사진들 jpg로 변환해줘'가 화면 읽기로 갔음
    if re.search(r"(pdf|PDF|피디에프)\S*\s*(들|파일들|파일)?\s*(을|를)?\s*(하나로\s*)?(합쳐|병합|합치)", t):
        out.update(intent="notyet", args={"say": "PDF 합치기는 아직 못 해요 (아무것도 바꾸지 않았어요)."})
        return out
    if re.search(r"(압축\s*(해|하기|해\s*줘|해줘)|zip\s*(으로|로)\s*(묶어|만들어|압축)|(으로|로)\s*압축)", t, re.I) and not _UNZIP.search(t):
        out.update(intent="notyet", args={"say": "파일 압축하기는 아직 못 해요. 탐색기에서 파일을 오른쪽 클릭하고 '압축(zip) 파일로 보내기'를 눌러 주세요 (아무것도 바꾸지 않았어요)."})
        return out
    if _UNZIP.search(t) and not find_path(t, True):
        out.update(intent="notyet", args={"say": "어느 압축 파일을 풀지 경로로 말씀해 주세요. 예: 'C:\\Users\\나\\Downloads\\자료.zip 압축 풀어줘'"})
        return out
    m = re.fullmatch(r"(바탕\s*화면|데스크톱|문서\s*폴더|내\s*문서)\s*(에|엔|에는)?\s*(뭐|무슨\s*파일)\s*(있|들)\S*", t.strip().rstrip("? "))
    if m:   # '바탕화면에 뭐 있어': 화면이 아니라 바탕 화면 폴더의 파일
        out.update(intent="files", args={"op": "recent_downloads", "open": False, "folder": "documents" if "문서" in m.group(1) else "desktop"})
        return out
    if re.search(r"(다운로드\s*(폴더)?\s*(에|엔)?\s*(뭐|무슨\s*파일)\s*(있|들)|최근에?\s*(받은|내려\s*받은|다운\s*받은)\s*(파일|거)|방금\s*(받은|다운\s*받은)\s*(거|파일))", t) \
            or re.fullmatch(r"최근\s*(다운로드|다운\s*받은\s*거)\s*(목록|보여\s*줘|보여줘|뭐야)?", t.strip().rstrip("? ")):
        out.update(intent="files", args={"op": "recent_downloads", "open": bool(re.search(r"(열어|띄워)", t))})
        return out
    if re.fullmatch(r"(바탕\s*화면|데스크톱)\s*(에\s*있는\s*)?(파일\s*)?(좀\s*)?정리\s*(해\s*줘|해줘|해|하자)?", t.strip()):
        out.update(intent="organize", args={"op": "downloads", "older_days": 0, "folder": "desktop"})   # 전에는 화면 조작으로 갔음
        return out
    if re.fullmatch(r"최근\s*(다운로드|다운\s*받은|받은)\s*(파일|거)\s*(목록|보여\s*줘|보여줘|뭐야)?", t.strip().rstrip("? ")):
        out.update(intent="files", args={"op": "recent_downloads", "open": False})
        return out
    if re.fullmatch(r"(오래된|오래\s*된|안\s*쓰는|묵은)\s*(다운로드\s*)?(파일|거)\s*(들)?\s*(좀\s*)?정리\s*(해\s*줘|해줘|해)?", t.strip()):
        out.update(intent="organize", args={"op": "downloads", "older_days": 30})   # '오래된 파일 정리': 다운로드에서 30일 지난 것만 종류별로 옮김 (옮기기 전에 물음, 지우지 않음. 전에는 대화)
        return out
    if re.fullmatch(r"(파일|다운로드)\s*(폴더\s*)?(좀\s*)?정리\s*(해\s*줘|해줘|해)?", t.strip()):
        out.update(intent="organize", args={"op": "downloads", "older_days": 0})
        return out
    if re.search(r"휴지통\s*(을|좀)?\s*(비워|비우|싹|청소|정리)", t):
        out.update(intent="system", args={"op": "empty_trash"})
        return out
    if _ORGANIZE.search(t):
        days = re.search(r"(\d+)\s*(일|주|달)", t)
        older = int(days.group(1)) * {"일": 1, "주": 7, "달": 30}[days.group(2)] if days else 0
        out.update(intent="organize", args={"op": "undo" if "되돌" in t else "downloads", "older_days": older})
        return out
    if _EVENING.search(t):
        out.update(intent="evening", args={})
        return out
    if re.fullmatch(r"\S{1,6}\s*(하는\s*)?중(이니까|이라서|이라|인데)\s+(알림|소리|자비스)?\s*(좀\s*)?(꺼|꺼\s*줘|꺼줘|끄자|조용히\S*|말\s*(좀\s*)?걸지\s*마\S*)\s*[.!~]*", text.strip()):
        out.update(intent="focus", args={"op": "quiet", "minutes": 60})   # '방송 중이니까 알림 꺼', '회의 중이니까 말 걸지 마': 한 시간 동안 먼저 말 걸지 않음 (전에는 '방송 중이니까' 알람을 끄려 했음)
        return out
    if re.fullmatch(r"(좀\s*|잠깐\s*|제발\s*)?(조용히|조용히\s*(해|해\s*줘|해줘|있어|있어\s*줘|좀)|말\s*(좀\s*)?그만\s*(해|해\s*줘|해줘|하자)?|그만\s*말해\S*|쉿+|닥쳐)\s*[.!~]*", t.strip()):
        out.update(intent="focus", args={"op": "quiet", "minutes": 60})   # '조용히 해': 한 시간 동안 먼저 말 걸지 않음 (전에는 그냥 대화)
        return out
    if _FOCUS.search(t) or re.search(r"(방해\s*금지|잠깐\s*조용히\s*있어|\d+\s*(분|시간)\s*(동안\s*)?(말\s*(좀\s*)?걸지\s*마|조용히))", t):
        out.update(intent="focus", args=focus_args(t))
        return out
    if _SREPORT.search(t):
        out.update(intent="stream_report", args={})
        return out
    s = t.strip().rstrip(".!? ")
    say = None
    if re.fullmatch(r"(오늘\s*)?(컴퓨터|컴|pc|PC|피씨)\s*(를|을)?\s*몇\s*시간\s*(했어|썼어|켜\s*놨어|했지)", s) \
            or re.fullmatch(r"(오늘\s*)?(컴퓨터|컴|pc|PC|피씨)\s*(를|을)?\s*(얼마나\s*(했어|썼어|했지|켜\s*놨어)|사용\s*시간|쓴\s*시간)", s):   # '오늘 컴퓨터 얼마나 했어'도 (전에는 CPU 상태를 보였음)
        out.update(intent="system", args={"op": "uptime"})   # '오늘 컴퓨터 몇 시간 했어': 켜진 지 얼마나 (전에는 상태 보기)
        return out
    if re.fullmatch(r"(지금\s*|아까\s*|방금\s*)(내가\s*)?(뭐\s*하고\s*있었지|뭐\s*하고\s*있었어|뭐\s*했지|열어\s*둔\s*(거|게)\s*뭐였지)|이번\s*주(에)?\s*(내가\s*)?뭐\s*했(어|지)", s):
        out.update(intent="activity", args={"days_ago": 0, "week": "이번" in s})   # 화면 활동 기록 (보고 배우기가 켜져 있어야 남음)
        return out
    if re.fullmatch(r"(지금\s*)?(집에\s*)?(켜진|켜져\s*있는)\s*(불|조명|전등|등|기기|플러그)\s*(이|은|는|들)?\s*(뭐야|뭐|뭐뭐|어디|어디야|있어|몇\s*개)?\s*[?]?|(불|조명|전등|기기)\s*(이|가)?\s*몇\s*개\s*(켜져|켜진)\s*(있어|있니|거야)?\s*[?]?|(어느|어디)\s*(불|조명)\s*(이|가)?\s*켜져\s*(있어|있니)?\s*[?]?", s):
        out.update(intent="home", args={"op": "list", "on_only": True})   # '켜진 불 뭐야', '불 몇 개 켜져 있어': 켜진 기기 보기만 (전에는 '켜진 불 뭐야'라는 기기를 켜려 했음)
        return out
    if re.fullmatch(r"(지금\s*)?(집에\s*)?(켜진|켜져\s*있는)\s*(거|것|기기)|(나갈|자기|잘)\s*(때|전에)\s*(끌|꺼야\s*할)\s*(거|것|게)\s*(있어|뭐야|있나)?", s):
        out.update(intent="home", args={"op": "list", "on_only": True})   # '지금 집에 켜진 거', '나갈 때 끌 거 있어?'
        return out
    m = re.fullmatch(r"((?:내|제|나의)\s*|(\S{1,6}?)\s*(?:의\s*)?)?(생일|결혼기념일|기념일|생신)\s*(까지|이|은|는)?\s*(며칠|몇\s*일|얼마나)\s*(남았어|남았지|남았나|남음|이야|야)?\??", s)
    if m:   # '내 생일까지 며칠', '엄마 생신까지 며칠': 기억시킨 날짜로만
        out.update(intent="date_calc", args={"fact": m.group(3), "who": (m.group(2) or "").strip()})
        return out
    if re.fullmatch(r"(자비스\s*|너\s*|네\s*)?(의\s*)?(버전|버젼)\s*(이|은)?\s*(뭐야|몇이야|알려\s*줘|알려줘|확인)?\s*[?？]?", s):   # '너 버전'도 (전에는 대화)
        from jarvis import __version__

        out.update(intent="notyet", args={"say": f"자비스 {__version__} 이에요."})
        return out
    if re.fullmatch(r"자비스\s*(설정|환경\s*설정|세팅)\s*(파일\s*)?(보여\s*줘|보여줘|열어|열어줘|어디야|어디\s*있어|바꾸고\s*싶어)|(자비스\s*)?(설정|세팅)\s*(파일\s*)?(보여\s*줘|보여줘|어디야|어디\s*있어)|(설정|세팅)\s*파일\s*(열어|열어줘)", s):
        out.update(intent="notyet", args={"say": "자비스 설정은 jarvis.toml 파일이에요 (jarvis.example.toml 을 본떠 만들어요). 메일·치지직 같은 연결은 '연결.bat'으로 해요. 윈도우 설정 화면은 '윈도우 설정 열어'라고 해 주세요."})
        return out   # 전에는 '자비스 설정'이라는 프로그램을 열려 했음
    if re.fullmatch(r"(사용법|쓰는\s*법|어떻게\s*써)\s*(좀\s*)?(알려\s*줘|알려줘|뭐야)?|(너|자비스)\s*(어떻게\s*써|사용법)\S*", s):
        out.update(intent="help", args={})
        return out
    if re.fullmatch(r"(지금\s*)?(무슨|어떤|뭔)\s*(프로그램|앱|창)\s*(이|들)?\s*(켜져|열려|떠)\s*(있어|있니|있지)", s) \
            or re.fullmatch(r"(지금\s*)?(뭐|뭐뭐)\s*(가\s*)?(켜져|열려|떠|실행\s*중|실행되고|돌아가고)\s*(있어|있니|있지|이야|야)?\s*[?]?", s) \
            or re.fullmatch(r"(지금\s*)?(켜진|켜져\s*있는|열린|열려\s*있는|실행\s*중인|돌아가는)\s*(프로그램|앱)\s*(들)?\s*(목록|뭐야|뭐|보여\s*줘|보여줘|알려\s*줘|알려줘)?\s*[?]?", s) \
            or (re.fullmatch(r"\S{1,8}\s*(창)?\s*(이|가)?\s*몇\s*개\s*(켜져|열려|떠)\s*(있어|있니|있지)?\s*[?]?", s)
                and not re.search(r"(불|조명|등|전등|스탠드|에어컨|선풍기|플러그|기기|티비|tv|TV|히터|보일러|가습기|제습기|창문)", s)):
        out.update(intent="window_list", args={"front": False})
        return out
    if re.fullmatch(r"(먼저\s*)?말\s*(좀\s*)?걸지\s*마\S*", s):
        out.update(intent="focus", args={"op": "quiet", "minutes": 60})
        return out
    if re.fullmatch(r"(이제\s*|다시\s*)*(말\s*걸어도\s*(돼|괜찮아)|알림\s*(다시\s*)?켜\S*|먼저\s*말\s*걸어도\s*(돼|괜찮아))", s):
        out.update(intent="focus", args={"op": "stop"})   # 전에는 '알림' 프로그램을 열려 했음
        return out
    if re.fullmatch(r"(반복\s*|매일\s*|정해\s*둔\s*)?(예약|반복\s*알림|매일\s*알림|루틴\s*예약)\s*(을|를|들)?\s*(다|전부|모두|싹)\s*(취소|꺼|끄|없애|멈춰|그만|지워|삭제)\S*", s):   # '예약 다 지워'도 지우지 않고 끔
        out.update(intent="schedule", args={"op": "cancel_all"})   # 지우지 않고 끔, 먼저 물음 (전에는 '반복 예약' 프로그램을 닫으려 했음)
        return out
    if re.fullmatch(r"(소리\s*내서\s*말하지\s*마|소리\s*내지\s*마|글로만\s*(대답|말)해?\s*(줘)?|말로\s*하지\s*마|(다시\s*)?말로\s*(대답\s*)?해\s*줘|(다시\s*)?소리\s*내서\s*(말|대답)해\s*줘?)", t.strip().rstrip(".!? ")) \
            or re.fullmatch(r"(목소리|음성|음성\s*대답|말로\s*대답|대답\s*소리|소리\s*내서\s*대답)\s*(을|를|은|는|좀)?\s*(꺼|꺼줘|켜|켜줘|하지\s*마|그만)\S*|말로\s*대답\s*(하지\s*마|해\s*줘|해줘)", s):
        out.update(intent="notyet", args={"say": "말로 대답하는 건 run-voice.bat 으로 켰을 때만 해요. 글로만 쓰려면 run.bat 이나 run-app.bat 으로 켜 주세요. 목소리 종류는 '여자 목소리로', '말 빠르게'처럼 바꿀 수 있어요."})
        return out   # 전에는 '음성' 프로그램을 열려 했음
    if re.fullmatch(r"(목소리|대답\s*소리)\s*(좀\s*)?(크게|작게|키워|줄여)\S*", s):
        out.update(intent="notyet", args={"say": "자비스 목소리 크기는 윈도우 소리 크기를 따라요. '볼륨 키워', '볼륨 30'처럼 말씀해 주세요."})
        return out
    if re.fullmatch(r"(말|말하는\s*거)\s*(좀\s*)?(더\s*)?(빠르게|빨리|천천히|느리게)\S*", s):
        out.update(intent="voice", args=voice_args(s))
        return out
    if re.fullmatch(r"(녹음|음성\s*녹음|소리\s*녹음)\s*(을|를)?\s*(시작|해|해줘|켜|그만|멈춰|꺼|들려\S*)\S*|방금\s*녹음\S*\s*들려\S*|마이크\s*테스트\S*", s):
        out.update(intent="notyet", args={"say": "소리 녹음과 마이크 테스트는 아직 못 해요. 화면 녹화는 '화면 녹화 시작', OBS 녹화는 'OBS 녹화 시작'이라고 해 주세요."})
        return out
    if re.fullmatch(r"(메일|이메일)\s*(을|를)?\s*(임시\s*저장|초안\s*저장)\S*", s):
        out.update(intent="notyet", args={"say": "메일 임시 저장은 아직 못 해요. 보내기 전에 늘 전체 내용을 보여 드리고 물어봐요."})
        return out
    if re.fullmatch(r"(방금|아까)\s*보낸\s*(메일|이메일)\s*(을|를)?\s*(취소|되돌려|회수|지워)\S*", s):
        out.update(intent="notyet", args={"say": "이미 보낸 메일은 되돌릴 수 없어요. 그래서 보내기 전에 늘 내용을 보여 드리고 물어봐요."})
        return out
    if re.search(r"(문자|카톡|카카오톡|메시지|디엠|DM)\s*(를|을|좀)?\s*(보내|전송)", s) and not re.search(r"(디스코드|메일|치지직|채팅)", s) \
            or re.search(r"(한테|에게|께)\s*(전화|통화)\s*(해|걸어|해줘|걸어줘)", s) \
            or re.search(r"^\s*(전화|통화)\s*(좀\s*)?(해|걸어|연결)\S*\s*[\d\-\s가-힣]*$", s):   # '전화 걸어 010-...' (전에는 대화)
        out.update(intent="notyet", args={"say": "문자·카톡·전화는 아직 못 해요. 메일이나 디스코드로는 보낼 수 있어요 (보내기 전에 물어봐요)."})
    elif re.search(r"(디코|디스코드)\s*(dm|DM|디엠|개인\s*메시지|귓속말|귓말)", s) or re.search(r"(dm|DM|디엠)\s*(보내|전송)\S*", s):
        out.update(intent="notyet", args={"say": "디스코드 개인 메시지(DM)는 아직 못 보내요. 채널에 올리기('디스코드에 \"8시 방송\" 올려줘')만 할 수 있어요. 아무것도 보내지 않았어요."})   # '디코 dm 보내 철수' (전에는 디스코드 최근 글을 봤음)
        return out
    if re.fullmatch(r"(퇴근|퇴근\s*시간)\S*\s*(까지\s*)?(얼마나|몇\s*시간|몇\s*분)\s*남았(어|지|나)|몇\s*시에\s*퇴근(이야|하지|해)?|(내\s*)?퇴근\s*시간\s*(이\s*)?(언제야|몇\s*시야)", s):
        out.update(intent="worktime", args={})   # 기억한 퇴근 시간으로만 셈 (모르면 모른다고)
        return out
    m = re.fullmatch(r"((?:이번\s*주|다음\s*주)?\s*(?:오늘|내일|모레|[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}\s*일)\s*까지)\s+(.{1,30}?)\s*(추가|추가해|추가해줘|넣어줘)", s)
    if m and not re.search(r"(일정|약속|회의|캘린더|메모|할\s*일)", m.group(2)):   # '내일까지 보고서 쓰기 추가': 기한 있는 할 일
        out.update(intent="todo", args={"op": "add", "text": f"{m.group(1)} {m.group(2)}"})
        return out
    if re.fullmatch(r"(방금|아까|마지막)\s*(에\s*)?(한\s*|쓴\s*|적은\s*)?메모\s*(뭐였지|뭐였어|뭐야|보여\s*줘|보여줘)", s):
        out.update(intent="memo", args={"op": "list"})   # 전에는 '무엇을 메모할지' 물었음
        return out
    m = re.fullmatch(r"((?:오늘|내일|모레|[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일)\s*(?:오전|오후|아침|점심|저녁|밤)?\s*(?:\d{1,2}\s*시)?)\s*(에)?\s*(.{0,12}?)\s*(있어|있나|있니|있나요|잡혀\s*있어|있었나)\s*\??", s)
    if m and m.group(1).strip() and not re.search(r"(할\s*일|메일|비|눈|택배|수\s*$|올\s*수|갈\s*수|오실|가능)", m.group(3)):   # '내일 3시 회의 있어?'
        if _CAL_AT.match(s) and re.search(r"\d\s*시", m.group(1)) and int(_CAL_AT.match(s).group(3)) <= 24:
            out.update(intent="calendar", args=calendar_args(s))   # '내일 9시에 뭐 있어': 그 시각만 (전에는 그날 일정을 다 보였음)
            return out
        wd = re.sub(r"\s*(이|가|은|는|도|좀)$", "", m.group(3).strip())
        args = {"op": "list", "text": s}
        if wd and not re.fullmatch(r"(일정|약속|스케줄|뭐|뭔가|무슨\s*일|일)", wd):
            args["word"] = wd   # '내일 3시 회의 있어?': 회의가 든 일정만
        out.update(intent="calendar", args=args)
        return out
    m = re.fullmatch(r"((?:오늘|내일|모레|[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일)\s*(?:오전|오후|아침|점심|저녁|밤)?\s*\d{1,2}\s*시(?:\s*반|\s*\d{1,2}\s*분)?)\s*(에)?\s+(.{1,20}?(약속|예약|회의|미팅|모임|저녁\s*약속|점심\s*약속|진료))", s)
    if m:   # '모레 저녁 7시 친구 약속': 넣을지 물어봄 (전에는 그 시간 일정 찾기로 갔음)
        out.update(intent="calendar", args={"op": "add", "text": s + " 넣어줘"})
        return out
    m = re.fullmatch(r"(나무\s*위키|나무위키|꺼라위키)\s*(에서|에)?\s*(검색\s*)?[:：]?\s*(.+?)(?:\s*(?:을|를)?\s*(?:검색|찾아|찾기)\S*)?", s) \
        or re.fullmatch(r"(.+?)\s*(을|를)?\s*(나무\s*위키|나무위키)\s*(에서|에)\s*(검색|찾아|찾기)\S*", s)
    if m:   # '나무위키 천마': 네이버에서 '천마 나무위키' 검색 (나무위키 주소 모양은 여기서 확인하지 못해서 네이버로)
        q = (m.group(4) if m.re.pattern.startswith("(나무") else m.group(1)).strip()
        if q and not re.fullmatch(r"(열어|켜|들어가|가|접속)\S*", q):
            out.update(intent="search_web", args={"query": q + " 나무위키", "site": "네이버"})
            return out
    m = re.fullmatch(r"(쿠팡|11번가|지마켓|g마켓|옥션|무신사|다나와)\s*(에서|에)\s*(.+?)\s*(을|를)?\s*(좀\s*)?(찾아|검색|알아봐|보여)\S*", s, re.I)
    if m:   # '쿠팡에서 마우스 찾아': 네이버에서 '쿠팡 마우스' 검색만 (사거나 담지 않음)
        out.update(intent="search_web", args={"query": f"{m.group(1)} {m.group(3).strip()}", "site": "네이버"})
        return out
    m = re.fullmatch(r"(?:길\s*(?:좀\s*)?(?:찾아|알려)\S*|네이버\s*지도|지도\s*(?:에서)?)\s+(.{2,20}?)(?:\s*(?:가는\s*길|까지))?\s*(?:좀\s*)?(?:보여\S*|찾아\S*|검색\S*)?", s) \
        or re.fullmatch(r"(.{2,20}?)\s*(?:까지|로|으로)?\s*(?:가는\s*)?길\s*(?:좀\s*)?(?:찾아|알려)\S*", s)
    if m and not re.search(r"(파일|폴더|메일|일정)", s) and not re.fullmatch(r"(열어|켜|띄워|들어가|접속)\S*", m.group(1).strip()):   # '길 찾아 서울역', '네이버 지도 강남역': 네이버에서 '서울역 가는 길' 검색 (전에는 대화)
        out.update(intent="search_web", args={"query": m.group(1).strip() + " 가는 길", "site": "네이버"})
        return out
    if re.fullmatch(r"(이거|이것|이\s*글|방금\s*거|복사한\s*거|복사한\s*글)\s*(좀\s*)?(검색|찾아\s*봐|찾아봐)\S*", s):
        out.update(intent="search_web", args={"query": "", "clipboard": True, "site": "네이버"})   # '이거 검색해': 복사해 둔 글로 검색 (전에는 '이거'를 검색했음)
        return out
    m = re.fullmatch(r"(네이버|구글|유튜브|다음|빙|위키|위키백과|위키피디아)\s*(에서|에)?\s*(검색|찾기)\s*[:：]?\s*(.+)", s) \
        or re.fullmatch(r"(위키|위키백과|위키피디아)\s*(에서|에)\s*(.+?)\s*(을|를)?\s*(검색|찾아)\S*", s)
    if m:   # '유튜브 검색 마크 건축', '위키에서 자비스 찾아': 그 사이트 검색 결과 화면
        site = "위키백과" if m.group(1).startswith("위키") else m.group(1)
        q = m.group(4) if m.re.pattern.startswith("(네이버") else m.group(3)
        out.update(intent="search_web", args={"query": q.strip(), "site": site})
        return out
    m = re.fullmatch(r"(이|그|방금|아까)\s*(파일|사진|이미지|그림|영상|동영상|소리)\s*(을|를)?\s*(png|jpe?g|webp|bmp|gif|mp4|mp3|wav|m4a|gif)\s*(파일)?\s*(으로|로)\s*(바꿔|변환)\S*", s, re.I)
    if m:
        out.update(intent="convert", args={"path": "", "fmt": m.group(4).lower()})
        return out
    if re.fullmatch(r"(이|그|방금|아까)?\s*(사진|이미지|그림)\s*(크기)?\s*(를|을|좀)?\s*(반으로\s*)?(줄여|작게\s*해|축소해)\S*", s):
        out.update(intent="files", args={"op": "resize", "path": "", "percent": None, "width": None})   # 방금 다룬 사진을 반으로
        return out
    if re.fullmatch(r"(이|그|방금|아까)\s*(찾은\s*)?(파일|문서)\s*(을|를|좀)?\s*(열어|열어줘|띄워|띄워줘)", s):
        out.update(intent="find_file", args={"op": "open", "number": 0})
        return out
    mk = re.match(r"^(바탕\s*화면|문서|내\s*문서|다운로드|사진|음악|동영상|비디오|[A-Za-z]:\\[^\s\"']*?|[A-Za-z]\s*드라이브)\s*(폴더)?\s*(에|에다|에다가|안에)\s*"
                  r"(?:[\"'“‘]?(.+?)[\"'”’]?\s*(?:이라는|라는|이란|란|이라고|라고)\s*(?:이름\s*(?:의|으로|로)?\s*)?|새\s*)?폴더\s*(?:하나\s*)?(?:를|을|좀)?\s*(?:만들어|생성해|생성)\S*\s*$", s)
    if not mk:   # '문서에 영수증 폴더 만들어줘'(이라는 없이), '방송자료 폴더 만들어줘'·'폴더 만들어 방송자료'(곳 없이: 바탕 화면에, 그렇게 말함)
        mk2 = re.match(r"^(?:(바탕\s*화면|문서|내\s*문서|다운로드|사진|음악|동영상|비디오|[A-Za-z]:\\[^\s\"']*?|[A-Za-z]\s*드라이브)\s*(?:폴더)?\s*(?:에|에다|에다가|안에)\s*)?"
                       r"([^\s\"']{1,40}|[\"'“‘][^\"'”’]{1,60}[\"'”’])\s*폴더\s*(?:하나\s*)?(?:를|을|좀)?\s*(?:만들어|생성해|생성)\S*\s*$", s) \
            or re.match(r"^(?:(바탕\s*화면|문서|내\s*문서|다운로드|사진|음악|동영상|비디오)\s*(?:폴더)?\s*(?:에|에다|에다가|안에)\s*)?폴더\s*(?:하나\s*)?(?:좀\s*)?(?:만들어|생성해)\S*(?:\s+|\s*[:：]\s*)([^\s\"']{1,40}|[\"'“‘][^\"'”’]{1,60}[\"'”’])\s*$", s)   # '문서에 폴더 만들어 사진'도 ('폴더 하나 만들어줘'를 '줘' 폴더로 만들던 것 고침)
        if mk2 and not re.fullmatch(r"(새|이|그|저|이런|아무|무슨|어떤|빈|하나|한|좀)", mk2.group(2).strip(" \"'“”‘’")):
            out.update(intent="files", args={"op": "mkdir", "where": re.sub(r"\s+", "", mk2.group(1) or "") or "바탕화면",
                                             "name": mk2.group(2).strip(" \"'“”‘’"), "default_where": not mk2.group(1)})
            return out
    if mk:   # '바탕화면에 새 폴더 만들어줘', '문서에 회의록이라는 폴더 만들어' (만들기만, 지우거나 옮기지 않음)
        out.update(intent="files", args={"op": "mkdir", "where": re.sub(r"\s+", "", mk.group(1)), "name": (mk.group(4) or "").strip()})
        return out
    mz = re.match(r"^(바탕\s*화면|문서|내\s*문서|다운로드|사진|음악|동영상|비디오|[A-Za-z]:\\[^\s\"']*|[A-Za-z]\s*드라이브)\s*(폴더)?\s*(는|은|이|가)?\s*(크기|용량)\s*(가|이|는|은)?\s*(얼마|몇|어느\s*정도|확인|알려|보여|\?|$)\S*", s) \
        or re.match(r"^(바탕\s*화면|문서|내\s*문서|다운로드|사진|음악|동영상|비디오|[A-Za-z]:\\[^\s\"']*)\s*(폴더)?\s*(는|은|이|가)?\s*(얼마나\s*(차지|커|크|많이\s*차지))\S*", s)
    if mz and re.fullmatch(r"[A-Za-z]\s*드라이브", mz.group(1)) and re.search(r"(용량|남은|공간)", s):   # 'd 드라이브 용량 확인': 남은 공간 (폴더 크기 세기는 오래 걸림)
        out.update(intent="system", args={"op": "disk", "drive": mz.group(1)[0].upper()})
        return out
    if mz:   # '사진 폴더 크기 얼마야' (보기만)
        out.update(intent="files", args={"op": "dirsize", "where": re.sub(r"\s+", "", mz.group(1))})
        return out
    fc_ = re.fullmatch(r"(바탕\s*화면|다운로드|문서|사진|음악|동영상|비디오)\s*(폴더)?\s*(에|에는)?\s*(있는\s*)?(파일|거)?\s*(이|가)?\s*(몇\s*개|얼마나\s*있어|몇\s*개야|몇\s*개\s*있어)\S*", s.strip().rstrip("? "))
    if fc_:   # '바탕화면 파일 몇 개' (전에는 화면 읽기): 폴더 크기와 파일 수 (보기만)
        out.update(intent="files", args={"op": "dirsize", "where": re.sub(r"\s+", "", fc_.group(1))})
        return out
    if re.search(r"(새\s*폴더|폴더)\s*(를|을|좀|하나)?\s*(만들어|생성)|(파일|폴더|문서)\S*\s*이름\s*(을|를)?\s*(바꿔|변경)|(파일|폴더)\s*(을|를|좀)?\s*(옮겨|이동|복사)", s) \
            and not re.search(r"(일정|알람|탭|창|방송|제목|카테고리|정리|노래|목록)", s):
        out.update(intent="notyet", args={"say": "파일 이름 바꾸기·옮기기·복사는 아직 못 해요. 탐색기에서 직접 해 주세요. 새 폴더는 '바탕화면에 새 폴더 만들어줘', '문서에 회의록이라는 폴더 만들어줘'처럼 어디에 만들지 말씀해 주시면 만들어요."})
        return out
    dm = _DELAY.match(s)
    if dm and re.search(r"(꺼|닫아|종료|끝내|열어|켜|실행)\S*$", s):
        rest = s[dm.end():].strip()
        if re.fullmatch(r"(좀\s*)?(다\s*)?(꺼|켜|닫아|열어|종료해|끝내)\S*", rest):
            out.update(intent="notyet", args={"say": "무엇을 끌지(켤지) 말씀해 주세요. 예: '" + s[:dm.end()].strip() + " 에어컨 꺼줘'"})
            return out
        if home_args(rest) is None and not re.search(r"(컴퓨터|pc|PC|피씨|불|조명|에어컨|선풍기|알려|알람|깨워|타이머|방송|녹화)", rest):
            out.update(intent="notyet", args={"say": "프로그램을 정한 시간에 열거나 닫기는 아직 못 해요. 그때 알려 드릴까요? 예: '" + s[:dm.end()].strip() + " 크롬 닫으라고 알려줘'"})
            return out   # 전에는 '1시간 뒤에 크롬'이라는 프로그램을 바로 닫으려 했음
    if re.fullmatch(r"(네이버\s*지도|지도)\s*(좀\s*)?(열어|켜|띄워)\S*", s):
        out.update(intent="act", args={"op": "open_url", "url": "https://map.naver.com"})   # 전에는 '네이버 지도' 프로그램을 열려 했음
        return out
    if re.fullmatch(r"(내일|모레)\s*뭐\s*해야\s*(돼|해|하지|되지)", s):
        out.update(intent="calendar", args={"op": "list", "text": s.split()[0] + " 일정"})
        return out
    if re.fullmatch(r"(급한|제일\s*급한|가장\s*급한)\s*(거|것|일|할\s*일)\s*(뭐야|뭐|있어|알려\s*줘|알려줘)?", s):
        out.update(intent="todo", args={"op": "urgent"})
        return out
    if re.fullmatch(r"(오늘|내일)\s*바쁜\s*날이야|(오늘|내일)\s*일정\s*많아", s):
        out.update(intent="calendar", args={"op": "list", "text": s.split()[0] + " 일정"})
        return out
    m = re.fullmatch(r"(\d{1,3})\s*분\s*(만|동안)?\s*(집중할게|집중하자|집중|공부할게|일할게)", s)
    if m:   # '30분만 집중할게': 그동안 먼저 말 걸지 않음
        out.update(intent="focus", args={"op": "quiet", "minutes": int(m.group(1))})
        return out
    m = re.fullmatch(r"(휴식|쉬는\s*시간|쉴게)\s*(\d{1,3})\s*분|(\d{1,3})\s*분\s*(만\s*)?(쉴게|휴식)", s)
    if m:   # '휴식 5분': 5분 타이머 (휴식)
        n = int(m.group(2) or m.group(3))
        out.update(intent="timer", args={"op": "add", "seconds": n * 60, "label": "휴식"})
        return out
    m = re.fullmatch(r"(\d{1,3})\s*(분|시간)\s*(뒤에|후에|있다가)\s*(다시\s*)?(불러|불러줘|깨워|깨워줘|말\s*걸어|말\s*걸어줘)", s)
    if m:   # '10분 뒤에 다시 불러줘'
        out.update(intent="remind", args={"minutes": int(m.group(1)) * (60 if m.group(2) == "시간" else 1), "text": "불러 달라고 하셨어요."})
        return out
    relay = bool(re.search(r"(다고|라고|냐고|자고)\s+.*(메일|문자|메시지|디스코드|카톡|답장|보내)", s))   # '송금했다고 메일 보내줘'는 전할 말
    if relay:
        pass
    elif re.search(r"(송금|계좌\s*이체|이체\s*해|돈\s*(좀\s*)?(보내|부쳐|송금|입금)|입금\s*해)", s):
        say = "돈 보내기는 자비스가 하지 않아요. 은행 앱에서 직접 해 주세요."
    elif re.search(r"(계좌|통장|은행)\s*(잔액|잔고|돈)|(카드|체크\s*카드|신용\s*카드)\s*(결제|사용|승인)?\s*(내역|명세|얼마)|(이번\s*달|지난\s*달|오늘)\s*(돈\s*)?(얼마\s*(나\s*)?썼|지출|소비)", s) and not re.search(r"(메일|이메일|문자|검색)", s):
        say = "은행·카드 정보는 자비스가 보지 않아요 (연결해 둔 곳도 없어요). 은행·카드 앱에서 직접 확인해 주세요."
    elif re.search(r"(주식|코인|비트\s*코인|이더리움|etf|ETF|코스피|코스닥|나스닥|선물|옵션|(?<![가-힣])금|달러|엔화|유로)\s*(을|를|좀)?\s*(\d+\s*(주|원|만\s*원|달러|그램|돈)\s*(어치)?\s*)?(사\s*줘|사줘|사$|사자|팔아|팔자|매수|매도|사\s*둬|사놔|환전\s*해)", s) or re.search(r"\d+\s*주\s*(만\s*|씩\s*)?(더\s*)?(사|팔|매수|매도)|(매수|매도)\s*(해|주문|걸어)", s):
        say = "주식·코인 사고팔기는 자비스가 하지 않아요. 시세는 '삼성전자 주가'처럼 물어보시면 네이버 검색을 열어 드려요."
    elif (re.search(r"(주문|결제|구매|구입)\s*(해줘|해\s*줘|해$|하자|진행\s*해)", s) and not re.search(r"(내역|확인|메일|조회|목록)", s)) \
            or (re.search(r"\S\s*(좀\s*|하나\s*|\d+\s*개\s*)?(사\s*줘|사줘|시켜\s*줘|시켜줘|배달\s*시켜|주문\s*넣어)\s*[.!]?$", s) and not re.search(r"(찾아|추천|알려|어디|얼마|최저가|비교|메모|할\s*일|라고|회전\s*시켜|작동\s*시켜|가동\s*시켜|실행\s*시켜|충전\s*시켜|정지\s*시켜|멈추게\s*시켜)", s)):   # '패딩 사줘', '치킨 시켜줘' (전에는 그냥 대화)
        say = "주문·결제는 자비스가 하지 않아요. 쇼핑몰 앱이나 사이트에서 직접 해 주세요."
    elif re.search(r"(택시|대리\s*기사|대리운전|카카오\s*T)\s*(좀\s*)?(불러|잡아|예약\S*|호출\S*)", s):
        say = "택시·대리 부르기는 자비스가 하지 않아요 (돈이 드는 일이라서요). 카카오T 같은 앱에서 직접 불러 주세요."   # 전에는 대화로 감
    elif re.search(r"(포맷|드라이브\s*초기화|디스크\s*초기화|(윈도우|pc|PC|컴퓨터)\s*(재설치|초기화)|레지스트리\s*(을|를)?\s*(지워|삭제|정리|수정|고쳐))", s):
        say = "포맷·초기화·재설치·레지스트리 고치기는 되돌릴 수 없어서 자비스가 하지 않아요."
    elif re.search(r"(비밀\s*번호|비번|암호|패스워드|password)\s*(가|이|는|은)?\s*(뭐야|뭐였지|알려|보여|말해)", s, re.I):
        say = "비밀번호는 말하거나 보여 드리지 않아요. 저장한 비밀번호는 그 앱이나 비밀번호 관리자에서 직접 확인해 주세요."
    elif re.search(r"(^|검색|방문|인터넷|브라우저|활동|화면|대화)\s*기록\s*(을|를|좀)?\s*(다\s*)?(지워|삭제|비워|없애)", s):
        say = "기록 지우기는 자비스가 하지 않아요. 브라우저 방문 기록은 크롬·엣지에서 Ctrl+Shift+Delete 로 직접 지울 수 있어요."
    elif re.search(r"(파일|폴더|문서|사진|동영상|영상)\S*\s*(을|를|좀)?\s*(다\s*)?(영구\s*)?(지워|삭제해|삭제\s*해줘|삭제$|비워|없애)", s) and not re.search(r"(메모|메일|할\s*일|알람|일정|기억|코드|스크립트|방법|어떻게|하는\s*법)", s):
        say = "파일이나 폴더를 지우는 일은 자비스가 하지 않아요 (되돌리기 어려워서요). 탐색기에서 직접 지워 주세요. 다운로드 폴더는 '다운로드 폴더 정리해줘'로 종류별로 옮길 수 있어요."
    elif re.fullmatch(r"(모든|모두|전부|다)\s*(창|프로그램|앱)\s*(을|를|다)?\s*(닫아|꺼|종료|끝내)\S*|(창|프로그램|앱)\s*(을|를)?\s*(다|전부|모두)\s*(닫아|꺼|종료|끝내)\S*", s):
        say = "여러 프로그램을 한 번에 닫지는 않아요 (저장 안 한 게 날아갈 수 있어요). '크롬 꺼줘'처럼 하나씩 말해 주세요. 바탕 화면만 보려면 '바탕 화면 보여줘'라고 해 주세요."
    elif re.fullmatch(r"(다|전부|모두|당장|싹\s*다|당장\s*다|지금\s*다)\s*(꺼|꺼줘|끄자|닫아|닫아줘|종료해)", s):
        say = "무엇을 끌지 말씀해 주세요. 예: '불 다 꺼줘', '크롬 꺼줘', '컴퓨터 꺼줘'"
    elif re.fullmatch(r"(자비스|너|니)\s*(좀\s*)?(꺼|꺼줘|꺼져|종료|종료해|끝내|그만\s*꺼)\S*", s):
        say = "자비스를 끄려면 채팅 창에 '/끝'이라고 하시거나 창을 닫아 주세요. 잠깐 조용히만 하려면 '30분 동안 말 걸지 마'라고 해 주세요."
    elif re.fullmatch(r"(이거|그거|이\s*파일|그\s*파일|파일|폴더|이\s*폴더|그\s*폴더|다|모두|전부|다운로드\s*폴더)\s*(을|를|좀)?\s*(다\s*)?(지워|삭제|삭제해|비워|휴지통으로\s*보내|없애)\S*|휴지통으로\s*보내\S*|모두\s*삭제\S*", s):
        say = "파일이나 폴더를 지우는 일은 자비스가 하지 않아요 (되돌리기 어려워서요). 탐색기에서 직접 지워 주세요. 다운로드 폴더는 '다운로드 폴더 정리해줘'로 종류별로 옮길 수 있어요."
    elif re.fullmatch(r"(기억|기억한\s*거|기억\s*전부)\s*(을|를)?\s*(다|전부|모두)?\s*(지워|삭제|없애|잊어)\S*|(다|전부|모두)\s*잊어\S*", s):
        say = "기억을 한꺼번에 잊지는 않아요. '나에 대해 뭐 기억해?'로 보고 '2번 기억 잊어줘'처럼 하나씩 말해 주세요 (지우지 않고 숨겨요)."
    elif re.fullmatch(r"(설정\s*)?초기화\s*(해\s*줘|해줘|해)?|(자비스\s*)?(설정|전부)\s*(을|를)?\s*(처음|원래)\s*(대로|으로)\s*(돌려|되돌려)\S*", s):
        say = "설정 초기화는 자비스가 하지 않아요. 말투만 되돌리려면 '말투 원래대로 해줘'라고 해 주세요."
    elif re.fullmatch(r"(로그\s*아웃|로그오프|사용자\s*전환)\s*(해\s*줘|해줘|해)?", s):
        say = "로그아웃은 아직 못 해요. '화면 잠가줘'로 잠글 수는 있어요."
    elif re.fullmatch(r"(전체\s*답장|모두에게\s*(답장|메일)|다\s*같이\s*답장)\s*(해\s*줘|해줘|보내\S*)?", s):
        say = "전체 답장은 아직 못 해요 (받는 사람이 늘어나는 일이라 만들지 않았어요). 보낸 사람에게만 답장하려면 '답장해줘'라고 해 주세요."
    if say:
        out.update(intent="notyet", args={"say": say})
        return out
    if re.fullmatch(r"(지금\s*바로\s*|당장\s*)?(시스템\s*종료|컴퓨터\s*종료|종료)\s*(해\s*줘|해줘|해)?", s) and not re.search(r"(프로그램|창|앱)", s):
        out.update(intent="system", args={"op": "shutdown", "minutes": 1})   # '시스템 종료': 늘 먼저 물음
        return out
    m_ = re.fullmatch(r"\s*(오늘|내일|어제|모레)?\s*(은|는)?\s*음력\s*(으로|로)?\s*(몇\s*월\s*)?(며칠|몇\s*일|날짜)\S*\s*\??\s*|\s*(다음|가까운|이번\s*달|다음\s*달)?\s*(공휴일|빨간\s*날)\s*(이|은|는)?\s*(언제|며칠|뭐)\S*\s*\??\s*", t)
    if m_:   # '오늘 음력 며칠', '다음 공휴일 언제야': 네이버 검색으로 (자비스는 음력·공휴일 표가 없음. 전에는 그냥 대화이거나 내 일정에서 찾았음)
        out.update(intent="search_web", args={"query": re.sub(r"\s*\?\s*$", "", t.strip()), "site": "네이버"})
        return out
    if re.search(r"(티비|tv|텔레비전|텔레비)\s*(의)?\s*채널", t, re.I) and re.search(r"(올려|내려|바꿔|돌려|넘겨|틀어|\d+\s*번)", t):
        out.update(intent="notyet", args={"say": "티비 채널 바꾸기는 아직 못 해요 (기기마다 방법이 달라요). 리모컨으로 바꿔 주세요. 아무것도 바꾸지 않았어요."})
        return out   # '티비 채널 올려' (전에는 '티비 채널'이라는 기기를 켜려 했음)
    if re.fullmatch(r"\s*(지금\s*|방송\s*)?(카테고리|게임\s*카테고리|방송\s*카테고리)\s*(는|가|이)?\s*(뭐야|뭐지|뭐로\s*돼\s*있어|알려\s*줘|뭐)\s*\??\s*", t):
        out.update(intent="live_setting", args={"op": "get"})   # '지금 카테고리 뭐야' (전에는 대화)
        return out
    if re.fullmatch(r"\s*(지금\s*)?녹화\s*(몇\s*분|얼마나|몇\s*시간)\s*(됐어|했어|지났어|째야)?\s*\??\s*", t):
        out.update(intent="obs", args={"op": "status"})   # '녹화 몇 분 됐어': OBS 녹화 시간 (전에는 대화)
        return out
    if re.search(r"(시청자|시청\s*인원|동접)\s*(수|가|이)?\s*(최고\s*|최대\s*)?(몇\s*명|얼마|몇)|^\s*(지금|현재|방송에)?\s*몇\s*명\s*(이나|이|정도)?\s*(보고|시청|들어와|와\s*있)", t):
        out.update(intent="notyet", args={"say": "시청자 수 보기는 아직 만들지 않았어요 (치지직 공식 문서에서 값 이름을 확인하지 못했어요). 방송 화면에서 확인해 주세요."})
        return out
    tm_ = re.fullmatch(r"\s*(?:마크|마인크래프트)\s*(?:서버\s*)?(?:에서\s*)?(?:의\s*)?(시간|날씨)\s*(?:을|를|좀)?\s*(멈춰\S*|고정\S*|정지\S*|다시\s*흐르게\S*|흐르게\S*)(?:\s*(?:해|해\s*줘|줘))?\s*", t)
    if tm_:   # '마크 시간 멈춰' (전에는 서버 상태만 봤음). 1.21.11 게임 규칙 minecraft:advance_time·advance_weather. 보내기 전에 물음
        rule_ = "minecraft:advance_time" if tm_.group(1) == "시간" else "minecraft:advance_weather"
        out.update(intent="minecraft", args={"op": "command", "cmd": f"gamerule {rule_} {'true' if '흐르' in tm_.group(2) else 'false'}"})
        return out
    gr_ = re.fullmatch(r"\s*(?:마크|마인크래프트)\s*(?:서버\s*)?(?:에서\s*)?(키프\s*인벤|킵\s*인벤|인벤\s*(?:세이브|유지)|keep\s*inventory|pvp|PVP|피브이피|몹\s*(?:스폰|생성)|낮밤|시간\s*흐름|날씨\s*바뀜|날씨\s*변화)\s*(?:을|를|좀)?\s*(켜|꺼|끄|켜\s*줘|꺼\s*줘|켜줘|꺼줘|고정\S*|멈춰\S*|풀어\S*|다시\s*\S+)\s*", t, re.I)
    if gr_:   # '마크 키프인벤 켜' (전에는 '마크 키프인벤' 앱을 열려 했음). 1.21.11 부터 바뀐 게임 규칙 이름 (minecraft:keep_inventory 등, Paper 26.x 대상). 보내기 전에 물음
        w_, v_ = re.sub(r"\s+", "", gr_.group(1).lower()), gr_.group(2)
        on_ = bool(re.match(r"(켜|풀어|다시)", v_))
        rule_ = ("minecraft:keep_inventory" if re.search(r"(키프|킵|인벤|keep)", w_) else "minecraft:pvp" if re.search(r"(pvp|피브이피)", w_)
                 else "minecraft:spawn_mobs" if "몹" in w_ else "minecraft:advance_time" if re.search(r"(낮밤|시간)", w_) else "minecraft:advance_weather")
        if rule_ in ("minecraft:advance_time", "minecraft:advance_weather") and re.match(r"(고정|멈춰)", v_):
            on_ = False
        out.update(intent="minecraft", args={"op": "command", "cmd": f"gamerule {rule_} {'true' if on_ else 'false'}"})
        return out
    if _MC.search(t) or re.match(r"^(마크|마인크래프트)\s*(서버\s*)?(의\s*)?(날씨|시간)", t) \
            or re.fullmatch(r"(서버\s*)?(tps|mspt|틱)\s*(이|가|는|은)?\s*(얼마\S*|몇\S*|어때\S*|확인\S*|알려\S*|보여\S*)?\s*\??", t.strip(), re.I) \
            or re.search(r"화이트\s*리스트", t) \
            or re.fullmatch(r"(날씨|비)\s*(을|를|좀)?\s*(맑게|비\s*오게|천둥\s*치게|그치게)\s*(해\s*줘|해줘|해|바꿔\S*|만들어\S*)?", t.strip()) \
            or re.fullmatch(r"시간\s*(을|를|좀)?\s*(낮|아침|밤|저녁|한밤|정오|자정)\s*(으로|로)\s*(해\s*줘|해줘|해|바꿔\S*|맞춰\S*)?", t.strip()) \
            or re.fullmatch(r"(서버\s*(에|에는)?\s*)?(누구\s*(있어|들어와\s*있어|접속했어)|접속자\s*(몇\s*명|누구|있어)?\S*)\s*\??", t.strip()) \
            or re.match(r"^플러그인\s*(을|를)?\s*(다시\s*불러|리로드)", t) \
            or re.match(r"^[A-Za-z0-9_]{3,16}\s*(을|를|님|씨)?\s*(좀\s*)?(크리에이티브|크리|서바이벌|서바|어드벤처|모험|관전|스펙테이터)\s*(모드)?\s*(로|으로)?\s*(좀\s*)?(바꿔|해|전환|만들어)?\S*\s*$", t, re.I) \
            or re.match(r"^[A-Za-z0-9_]{3,16}\s*(을|를|님|씨)?\s*(좀\s*)?(나|저|내)\s*(한테|에게|쪽으로|옆으로)\s*(좀\s*)?(텔레포트|텔포|tp|순간\s*이동)", t, re.I) \
            or re.match(r"^(마크|마인크래프트)\s+(몇\s*명|접속)", t) \
            or re.match(r"^(마크|마인크래프트)\s*(서버)?\s*(에서|에|의)?\s*(날씨|비)\s*(을|를|가|좀)?\s*(좀\s*)?(맑게|맑음|그치게|그쳐|그만\s*오게|안\s*오게|멈춰|비\s*오게|오게|내리게|천둥|번개)", t) \
            or re.match(r"^[A-Za-z0-9_]{3,16}\s*(한테|에게|님한테)?\s*(귓속말|귓말|귓)\s*(로)?\s*\S", t, re.I) \
            or re.match(r"^(마크|마인크래프트)\s*(서버)?\s*(에서|에)?\s+[A-Za-z0-9_]{3,16}\s*(을|를|님|씨|의|한테|에게|님한테)?\s*(좀\s*)?([A-Za-z0-9_]{3,16}\s*(한테|에게|로|으로)\s*)?(킥|밴|추방|강퇴|차단|오피|op\b|텔레포트|텔포|tp\b|크리|서바|모험|관전|게임\s*모드|겜모|" + _MC_ITEMS + ")", t, re.I) \
            or re.fullmatch(r"\s*(마크|마인크래프트)\s*(좀\s*)?(낮|아침|밤|저녁|한밤|정오|자정)\s*(으로|로)\s*(바꿔|해|만들어|돌려)?\S*\s*", t) \
            or re.match(r"^(마크|마인크래프트)\s+(접속자|누구|플레이어|난이도|게임\s*모드|월드\s*저장|저장|로그|에러|오류|tps|화이트|공지|전체\s*공지|메시지|채팅\s*으로)", t, re.I) \
            or re.fullmatch(r"\s*(마크|마인크래프트)\s+(킥|추방|강퇴|밴|차단|영구\s*정지)\s*(해\s*줘|해줘|해|시켜\S*)?\s+[A-Za-z0-9_]{3,16}\s*", t, re.I) \
            or re.match(r"^[A-Za-z0-9_]{3,16}\s*(을|를|님|씨)?\s*(좀\s*)?([A-Za-z0-9_]{3,16}\s*(한테|에게|로|으로)\s*)?(텔레포트|텔포|tp|순간\s*이동)", t, re.I) \
            or re.match(r"^[A-Za-z0-9_]{3,16}\s*(한테|에게|님한테)?\s*" + _MC_ITEMS + r"\s*(\d{1,4}\s*개)?\s*(좀\s*)?(줘|주세요|지급|줄래|줄\s*수|주실|주시|주라)", t, re.I) \
            or re.match(r"^[A-Za-z0-9_]{3,16}\s*(을|를|님|씨|의|한테)?\s*(좀\s*)?(킥|밴|추방|강퇴|(오피|op)\s*(줘|주세요|줄래|줄\s*수|주실|주시|주라|해|빼|뺏)|(게임\s*모드|겜모)\s*(크리|서바|모험|어드벤처|관전|스펙))", t, re.I):
        ma = minecraft_args(t)
        if ma.get("op") == "notyet":
            out.update(intent="notyet", args={"say": ma["say"]})
        else:
            out.update(intent="minecraft", args=ma)
        return out
    if _GAME.search(t):
        out.update(intent="game", args=game_args(t))
        return out
    if _OVERLAY.search(t):
        out.update(intent="overlay", args=overlay_args(t))
        return out
    mm = re.match(r"^(스포티파이|스포티|spotify|멜론|melon|지니\s*뮤직|지니|벅스|플로|flo|애플\s*뮤직|바이브)\s*(에서|으로|로)\s*(.+?)\s*(노래|음악|곡)?\s*(좀\s*)?(틀어|재생|들려|찾아)\S*\s*$", t.strip(), re.I)
    if mm:   # 공식 검색 주소 규칙을 확인하지 못해서 짐작한 주소로 열지 않음 (유튜브는 됨)
        out.update(intent="notyet", args={"say": f"{mm.group(1)}에서 곡을 찾아 틀기는 아직 못 해요 (공식 문서에서 검색 주소 규칙을 확인하지 못했어요). "
                                                    f"'{mm.group(1)} 켜줘'로 앱을 연 뒤 직접 찾아 주시거나, '유튜브에서 {mm.group(3)} 틀어줘'라고 해 주세요."})
        return out
    my = re.match(r"^(유튜브|유튭|youtube)(?:\s*(에서|에|으로|로)(?=\s)|\s*(?:열고|켜고|들어가서|가서|열어서|켜서)(?=\s))?\s+(.+?)\s*(좀\s*)?(틀어|재생해|재생|들려)\S*\s*$", t.strip(), re.I)
    if my and not re.search(r"(꺼|멈춰|정지|그만|채팅|댓글|구독자|조회\s*수|통계)", my.group(3)) and len(my.group(3)) <= 40 \
            and not re.fullmatch(r"(좀|아무거나|아무\s*거나|그거|이거|다시|다음|이전|계속)", my.group(3).strip()):
        out.update(intent="system", args={"op": "play_search", "query": my.group(3).strip()})   # '유튜브에서 재즈 틀어줘' (전에는 '노래'를 붙여야 알아들었고, '하이라이트'는 방송 표시로 갔음)
        return out
    hs = re.match(r"^(?:(유튜브|유튭|youtube|네이버|구글|google)\s*(?:에서|에)?\s+)?(.+?하이라이트.*?)\s*(좀\s*)?(찾아|검색해|검색)\S*\s*$", t.strip(), re.I)
    if _HL.search(t) and hs and not re.search(r"(방금|여기|지금|아까|오늘|어제|방송|내\s|목록|표시|저장)", t):   # '유튜브에서 롤 하이라이트 찾아줘': 검색 (전에는 방송 하이라이트 표시를 남겼음)
        q = re.sub(r"\s+", " ", hs.group(2)).strip()
        out.update(intent="search_web", args={"query": q, "site": {"유튜브": "유튜브", "유튭": "유튜브", "youtube": "유튜브", "네이버": "네이버", "구글": "구글", "google": "구글"}.get((hs.group(1) or "유튜브").lower(), "유튜브")})
        return out
    if _HL.search(t):
        out.update(intent="highlight", args=highlight_args(t))
        return out
    if _YT.search(t):
        out.update(intent="youtube_chat", args=youtube_args(t))
        return out
    if re.fullmatch(r"(방송\s*(시작|켰다는|켰다고)?\s*(알림|공지|소식)|방송\s*켰다고)\s*(을|를|좀)?\s*((디코|디스코드)\s*(에|에다|에다가)?\s*)?(올려|보내|띄워|써|알려)?\S*(\s*(디코|디스코드)\s*(에|에다|에다가)?)?", t.strip().rstrip(".! ")) and not re.search(r"['\"“”]", t):
        out.update(intent="notyet", args={"say": "디스코드에 올릴 말을 같이 말씀해 주세요. 예: '디스코드에 \"지금 방송 켰어요\" 올려줘' (올리기 전에 물어봐요). 아무것도 올리지 않았어요."})   # '방송 시작 알림 디코에' (전에는 디스코드 최근 글을 봤음)
        return out
    if re.fullmatch(r"(치지직|방송|채팅)\s*(채팅\s*)?(공지|고정\s*메시지|고정)\s*(써|올려|등록\S*|걸어\S*|해\s*줘|해줘|띄워\S*)\S*(\s+.{1,60})?", t.strip()):
        out.update(intent="notyet", args={"say": "치지직 채팅 공지(고정) 등록은 아직 못 해요 (공식 문서에서 확인하지 못했어요). 채팅으로 보내려면 '방송 채팅에 ~ 보내'라고 해 주세요. 아무것도 보내지 않았어요."})   # 전에는 최근 채팅을 보여 줬음
        return out
    if re.fullmatch(r"(디스코드|디코)\s*(앱|프로그램)?\s*(좀\s*)?(켜|열어|실행해|실행|띄워)\S*", t.strip()):
        out.update(intent="act", args={"op": "open_app", "target": "디스코드"})   # '디스코드 켜': 앱 열기 (봇 기능이 아님)
        return out
    if re.fullmatch(r"(디스코드|디코)\s*(앱|프로그램)?\s*(을|를)?\s*(좀\s*)?(강제\s*(로\s*)?)?(꺼|닫아|종료해|종료|끝내)\S*", t.strip()):
        out.update(intent="system", args={"op": "close_app", "target": "디스코드"})
        return out
    if _DISCORD.search(t):
        out.update(intent="discord", args={"op": "status" if re.search(r"(연결|상태)", t) else "recent"})
        return out
    if re.fullmatch(r"(유튜브|유튭|youtube)\s*(좀)?\s*(틀어|켜|켜줘|틀어줘|틀어\s*줘|켜\s*줘)", t.strip(), re.I):
        out.update(intent="act", args={"op": "open_url", "url": "https://www.youtube.com"})
        return out   # '유튜브 틀어'만: 유튜브 누리집 (전에는 '유튜브' 프로그램을 찾았음)
    if re.fullmatch(r"(치지직|트위치|숲|아프리카)\s*(을|를|좀)?\s*(켜|켜\s*줘|켜줘|켜\s*주세요)\s*[.!~]*", t.strip()):   # '치지직 켜줘': 누리집인지 방송인지 몰라 묻기만 (전에는 방송 채팅을 봤음)
        _sv = re.match(r"\s*(치지직|트위치|숲|아프리카)", t).group(1)
        out.update(intent="notyet", args={"say": f"{_sv} 누리집을 열까요, 방송을 켤까요? '{_sv} 열어' 또는 '방송 켜'라고 말씀해 주세요. 아무것도 하지 않았어요."})
        return out
    if re.fullmatch(r"(치지직|트위치|숲|아프리카)\s*(을|를|좀)?\s*(열어|띄워)\S*", t.strip()):
        out.update(intent="act", args={"op": "open_url", "url": {"치지직": "https://chzzk.naver.com", "트위치": "https://www.twitch.tv", "숲": "https://www.sooplive.co.kr", "아프리카": "https://www.sooplive.co.kr"}[re.match(r"\S+", t.strip()).group(0)]})
        return out   # '치지직 열어': 누리집 (전에는 방송 채팅을 읽었음)
    if re.fullmatch(r"(시청자|방송|치지직|유튜브)?\s*(채팅|챗)\S*\s*(을|를|좀)?\s*(다\s*)?(저장|기록|남겨|모아|파일로)\S*(\s*(해\s*줘|해줘|둬|놔|줘))?", t.strip().rstrip(".! ")):
        out.update(intent="notyet", args={"say": "시청자 채팅은 저장하지 않아요 (시청자들이 쓴 말이라서요). 방송 중에 보기·읽어 주기만 해요. 아무것도 저장하지 않았어요."})   # 전에는 최근 채팅을 보여 줬음
        return out
    if re.fullmatch(r"(방금|마지막|최근|막)\s*(온\s*)?(채팅|챗)\s*(뭐야|뭐였어|뭐라고\s*했어|보여\s*줘|보여줘|읽어\s*줘|읽어줘|좀)?\s*[?]?", t.strip()):
        out.update(intent="stream_chat", args={"op": "recent"})   # '마지막 채팅': 방송 채팅 최근 것 (전에는 대화)
        return out
    if _CHZZK.search(t) and not re.search(r"채팅\s*창", t):
        out.update(intent="stream_chat", args=chzzk_args(t))
        return out
    if re.search(r"(방화벽|백신|윈도우\s*디펜더|디펜더|실시간\s*보호|바이러스\s*(검사|백신)|보안\s*(프로그램|기능))\S*\s*(을|를|좀)?\s*(다\s*)?(꺼|끄|해제|중지|멈춰|비활성)", t):
        out.update(intent="notyet", args={"say": "방화벽·백신 끄기는 자비스가 하지 않아요 (컴퓨터 보안을 낮추는 일이라서요). 아무것도 바꾸지 않았어요."})   # '방화벽 꺼' (전에는 '방화벽' 앱을 닫으려 했음)
        return out
    sv_ = re.fullmatch(r"(백신|바이러스|악성\s*코드)\s*(검사|점검|확인|스캔)\s*(좀\s*)?(해\s*줘|해줘|해|돌려\S*)?|윈도우\s*(보안|디펜더)\s*(열어\S*|보여\S*|켜\S*)?|(vpn|VPN|브이피엔)\s*(설정|켜|꺼|연결\S*|끊어\S*)?\S*", t.strip().rstrip(".! "))
    if sv_:   # '바이러스 검사해', 'vpn 켜' (전에는 대화·'vpn' 앱 열고 닫기): 윈도우 보안·VPN 설정 화면만 엶 (검사·연결은 직접)
        vp_ = bool(re.search(r"(vpn|브이피엔)", t, re.I))
        out.update(intent="system", args={"op": "settings_page", "page": "network-vpn" if vp_ else "windowsdefender", "said": "VPN" if vp_ else "Windows 보안"})
        return out
    if re.fullmatch(r"(공유기|라우터|모뎀)\s*(을|를|좀)?\s*(재시작|재부팅|껐다\s*켜|리셋)\S*", t.strip().rstrip(".! ")):
        out.update(intent="notyet", args={"say": "공유기 다시 켜기는 자비스가 못 해요 (연결해 둔 곳이 없어요). 공유기 전원을 직접 껐다 켜 주세요. 인터넷 상태는 '인터넷 돼?'로 볼 수 있어요."})
        return out
    dv3_ = re.fullmatch(r"(프린터|프린트기|인쇄기|인쇄\s*대기열|프린터\s*대기열|블루투스\s*(이어폰|헤드셋|스피커|마우스|키보드)|에어팟|버즈|무선\s*이어폰|마우스\s*(감도|속도|설정)|키보드\s*(언어|설정)|입력\s*언어)\s*(을|를|좀)?\s*(연결\S*|추가\S*|보여\S*|열어\S*|바꿔\S*|설정\S*|해\s*줘|해줘)?", t.strip().rstrip(".!? "))
    if dv3_:   # '프린터 연결', '에어팟 연결', '마우스 감도' (전에는 대화): 윈도우 설정 화면만 엶 (연결은 직접, ms-settings 주소는 Microsoft 문서 표에 있는 것)
        w4_ = dv3_.group(1)
        pg4_ = "printers" if re.search(r"(프린|인쇄)", w4_) else "mousetouchpad" if "마우스" in w4_ and not w4_.startswith("블루투스") else "regionlanguage" if re.search(r"(언어|키보드\s*설정)", w4_) else "bluetooth"
        out.update(intent="system", args={"op": "settings_page", "page": pg4_, "said": {"printers": "프린터", "mousetouchpad": "마우스", "regionlanguage": "언어", "bluetooth": "블루투스"}[pg4_]})
        return out
    if re.fullmatch(r"(캡스\s*락|caps\s*lock|넘\s*락|num\s*lock|숫자\s*키|스크롤\s*락|한\s*영\s*(키|전환)?|한영)\s*(을|를|좀)?\s*(켜|꺼|끄|풀어|눌러|전환|바꿔)?\S*", t.strip().rstrip(".! "), re.I):
        out.update(intent="notyet", args={"say": "Caps Lock·Num Lock·한/영 같은 키는 아직 대신 눌러 드리지 못해요. 키보드에서 직접 눌러 주세요. 아무것도 하지 않았어요."})   # '캡스락 꺼' (전에는 '캡스락' 앱을 닫으려 했음)
        return out
    sp3_ = re.fullmatch(r"(시작\s*프로그램|시작\s*앱|부팅\s*프로그램|프로그램\s*(삭제|제거)|앱\s*(삭제|제거)|드라이버\s*업데이트|선택\s*업데이트)\s*(좀\s*)?(열어\S*|보여\S*|관리\S*|설정\S*|해\s*줘|해줘|하고\s*싶어|할래|어디서\s*해\S*|어떻게\s*해\S*)?", t.strip().rstrip(".!? "))
    if sp3_:   # '시작 프로그램', '프로그램 삭제', '드라이버 업데이트' (전에는 대화): 윈도우 설정 화면만 엶 (지우기·설치는 직접)
        w3_ = sp3_.group(1)
        pg_ = "startupapps" if re.match(r"(시작|부팅)", w3_) else ("appsfeatures" if re.search(r"(삭제|제거)", w3_) else "windowsupdate-optionalupdates")
        out.update(intent="system", args={"op": "settings_page", "page": pg_, "said": {"startupapps": "시작 프로그램", "appsfeatures": "앱 및 기능", "windowsupdate-optionalupdates": "선택적 업데이트"}[pg_]})
        return out
    fk_ = re.fullmatch(r"(?:작업\s*끝내기\s+(.{1,15})|(.{1,15}?)\s*(?:을|를)?\s*(?:강제\s*(?:로\s*)?(?:종료|꺼|끄)|작업\s*끝내기)\S*)", t.strip().rstrip(".! "))
    if fk_ and not re.search(r"(자비스|윈도우|컴퓨터|pc|PC|시스템|explorer|탐색기)", t):   # '디스코드 강제 종료' (전에는 디스코드 최근 글을 봤음): 앱 닫기 (먼저 물음)
        out.update(intent="system", args={"op": "close_app", "target": (fk_.group(1) or fk_.group(2)).strip()})
        return out
    nl_ = re.fullmatch(r"(야간|눈\s*보호|시력\s*보호|블루\s*라이트\s*차단|블루\s*라이트|저\s*전력|배터리\s*절약|절전\s*배터리)\s*(모드)?\s*(좀\s*)?(켜|켜\s*줘|켜줘|꺼|꺼\s*줘|꺼줘|해|해\s*줘|해줘|설정\S*)?", t.strip().rstrip(".! "))
    if nl_ and (nl_.group(2) or nl_.group(4) or re.search(r"(블루|보호)", t)):   # '야간 모드', '블루라이트 차단', '저전력 모드' (전에는 대화): 윈도우 설정 화면만 엶 (켜고 끄기는 직접)
        bs_ = re.match(r"(저\s*전력|배터리|절전)", nl_.group(1))
        out.update(intent="system", args={"op": "settings_page", "page": "batterysaver" if bs_ else "nightlight", "said": "배터리 절약 모드" if bs_ else "야간 모드"})
        return out
    if re.fullmatch(r"(스피커|이어폰|헤드셋|헤드폰|모니터\s*스피커)\s*(으로|로|에서)\s*(소리|출력)\s*(가|이)?\s*(나와|나오나|나오니|나오는\s*거\s*맞아|안\s*나와|안\s*나오는데|안\s*들려)\s*(요)?", t.strip().rstrip(".!? ")):
        out.update(intent="notyet", args={"say": "어느 장치로 소리가 나오는지는 아직 못 봐요. 바꾸시려면 '소리 설정 열어'라고 해 주세요. 지금은 아무것도 바꾸지 않았어요."})   # '스피커로 소리 나와?' (전에는 '스피커로 소리 나와'라는 집 기기를 찾았음)
        return out
    if re.fullmatch(r"(스피커|이어폰|헤드셋|헤드폰|모니터\s*스피커)\s*(으로|로)\s*(소리|출력)\s*(좀\s*)?(내\S*|나오게\S*|바꿔\S*|들려\S*)?(\s*해\s*줘|\s*해줘|\s*해|\s*해\s*주세요)?", t.strip().rstrip(".! ")):
        out.update(intent="system", args={"op": "settings_page", "page": "sound", "said": "소리"})   # '스피커로 소리' (전에는 대화): 소리 설정 화면을 엶
        return out
    if re.fullmatch(r"(전체\s*화면|풀\s*스크린|꽉\s*찬\s*화면)\s*(으로|모드로?)?\s*(좀\s*)?(해줘|해|바꿔줘|바꿔|만들어줘|켜줘|보기)?|전체\s*화면\s*(꺼줘|풀어줘|나가줘|그만)", t.strip().rstrip(".! ")):
        out.update(intent="act", args={"op": "shortcut", "key": "f11", "label": "전체 화면", "app": ""})   # 브라우저 전체 화면 켜고 끄기 (F11)
        return out
    if re.fullmatch(r"(화면\s*)?(캡처|캡쳐|스크린\s*샷|스샷)\s*(좀\s*)?(해\s*줘|해줘|해|떠\s*줘|떠줘|부탁해|해서\s*저장\S*|떠서\s*저장\S*)?", t.strip().rstrip(".! ")):
        out.update(intent="snapshot", args={"op": "save", "note": ""})   # '캡처해줘'
        return out
    m = re.fullmatch(r"(파일\s*)?탐색기\s*(에서|로)\s*(다운로드|문서|바탕\s*화면|사진|음악|동영상)\s*(폴더)?\s*(을|를)?\s*(열어|띄워)\S*", t.strip())
    if m:   # '파일 탐색기에서 다운로드 열어' -> 그 폴더 열기
        out.update(intent="act", args={"op": "open_app", "target": m.group(3).replace(" ", "") + " 폴더"})
        return out
    if _SNAP.search(t):
        out.update(intent="snapshot", args=snapshot_args(t))
        return out
    if re.fullmatch(r"(지금\s*)?(몇\s*시|시간|시각)\s*(좀\s*)?(야|예요|에요|이야|지|인지|좀|알려\s*줘|알려줘|돼|됐어|됐지)?\s*(지금)?\s*\??|"
                    r"(오늘\s*)?(며칠|몇\s*일|날짜|무슨\s*요일|몇\s*월\s*며칠)\s*(이야|야|예요|에요|이지|지|인지|알려\s*줘|알려줘)?\s*\??|오늘\s*(이\s*)?(며칠|몇\s*일|날짜|무슨\s*요일)\S*|(시계|시간)\s*(보여|보여줘|띄워|띄워줘)", t.strip()):
        out.update(intent="clock", args={})
        return out
    if re.search(r"알림\S*\s*(다|전부|모두|모든|\d+\s*번)?\s*(취소|꺼|지워|없애|그만)", t) and not re.search(r"(메일|새\s*메일|알림\s*소리|설정)", t):
        m = re.search(r"(\d+)\s*번", t)
        out.update(intent="timer", args=timer_args(t))   # 이름이 있으면 그 알림만 ('물 알림 그만')
        return out
    m = re.match(r"^(.{1,10}?)\s*(은|는|이|가)?\s*(다\s*됐어|다\s*됐나|얼마나\s*남았어|몇\s*분\s*남았어|언제\s*돼|아직이야)\s*\??$", t.strip())
    if m and not re.search(r"(일정|회의|메일|다운로드|업데이트|빨래|할\s*일|남은|시간|타이머|알람|알림|약속|미팅|까지|공간|용량|디스크|드라이브|배터리|저장|하드|램|메모리|준비|출근|퇴근|숙제|공부|일|청소)", m.group(1)):
        out.update(intent="timer", args={"op": "left", "label": m.group(1).strip()})   # '라면 다 됐어?': 그 이름 타이머 남은 시간
        return out
    if _TIMER.search(t) and re.search(r"(껐|켰|맞췄|취소했|지웠|꺼졌|껐었|맞춰\s*놨|맞춰\s*뒀)(어|다|어요|거든|잖아|는데|을걸|을\s*거|지|네)?", t) \
            and not re.search(r"(언제|몇|뭐|왜|어디)", t):
        out.update(intent="chat")   # '알람 껐거든?', '알람 껐을걸': 이미 한 일을 알리는 말 (전에는 '껐거든'이라는 알람을 맞췄음)
        return out
    m = re.fullmatch(r"\s*(?:(\d{1,3})\s*시간\s*)?(?:(\d{1,3})\s*분\s*)?(?:(\d{1,3})\s*초\s*)?(?:만\s*)?(?:좀\s*)?(재\s*줘|재줘|재|세\s*줘|세줘|세어\s*줘|카운트\S*)\s*[.!]?\s*", t)
    if m and any(m.group(i) for i in (1, 2, 3)):   # '3분 재줘': 타이머 (전에는 대화)
        secs = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
        if secs > 0:
            out.update(intent="timer", args={"op": "add", "seconds": secs, "label": ""})
            return out
    if re.fullmatch(r"\s*(지금\s*)?(몇\s*분|몇\s*초|얼마나)\s*(지났어|지났지|됐어|흘렀어)\s*[?？]?\s*", t):
        out.update(intent="timer", args={"op": "stopwatch", "do": "show"})   # '몇 분 지났어': 스톱워치 시간 (전에는 대화)
        return out
    if _TIMER.search(t) and not _CAL.search(t):
        out.update(intent="timer", args=timer_args(t))
        return out
    m = _DELAY.search(t) if (_MIN.search(t) or re.search(r"(분|시간)\s*(있다가|지나면|지나서)", t)) else None
    ms_ = re.search(r"(?:(\d{1,4})\s*분\s*)?(\d{1,4})\s*초\s*(뒤|후|있다가|지나면|지나서)(\s*에(?=\s|$))?\s*", t)
    if ms_ and (m is None or ms_.start() <= m.start()):
        m = ms_   # '30초 뒤에 라면 알려줘' (전에는 대화로 갔음)
    if m and ("알려" in t or re.search(r"(라고|으라고|하라고)\s*(좀\s*)?(말해|해)\s*(줘|주세요|줄래)|알림\s*(좀\s*)?(줘|해\s*줘|맞춰\S*)?\s*$", t)
              or re.search(r"[가-힣](하라고|으라고|라고)\s*[.!]?\s*$", t)):   # '1시간 뒤에 스트레칭하라고' (전에는 대화로 갔음)
        n = (int(m.group(1) or 0) + int(m.group(2)) / 60) if m is ms_ else delay_minutes(m)   # '10분 뒤에 회의 준비하라고 말해줘', '10분 뒤에 빨래 알림'도 (전에는 못 알아들음)
        what = re.sub(r"\s*(좀\s*)?(알려\s*줘|알려줘|알려\s*주세요|알려|말해\s*줘|말해줘|해\s*줘|해줘|알림\s*(좀\s*)?(줘|해\s*줘|맞춰\S*)?)\s*$", "",
                      (t[:m.start()] + " " + t[m.end():]).strip())
        what = re.sub(r"^\s*(알려\s*줘|알려줘)\s+", "", what).strip(" .,에")
        what = re.sub(r"^(나한테|저한테|나에게)\s+", "", what)
        if re.search(r"(라고|으라고|하라고)$", what):
            what = f"{what} 하셨어요"
        out.update(intent="remind", args={"minutes": n, "text": what or "알림"})
        return out
    t_r = re.sub(r"점심\s*시간", "12시", t)   # '점심시간에 알려줘'
    m2 = re.match(r"^(.*?\d{1,2}\s*시(?:\s*\d{1,2}\s*분|\s*반)?\s*에)\s*(.{1,15}?)\s*알림\s*(좀\s*)?(맞춰|해|줘|설정)?\S*\s*$", t_r) \
        or re.match(r"^((?:이번\s*달\s*|다음\s*달\s*|담\s*달\s*)?(?:\d{1,2}\s*월\s*)?\d{1,2}\s*일\s*에)\s*(.{1,15}?)\s*알림\s*(좀\s*)?(맞춰|해|줘|설정)?\S*\s*$", t_r)   # '1월 1일에 월세 알림' (전에는 대화)
    if m2:   # '5시에 퇴근 알림'
        t_r = f"{m2.group(1)} {m2.group(2)} 알려줘"
    mm = re.match(r"^(.+?에)\s*(알려|말해)\s*(줘|주세요)\s+(.+)$", t_r)
    if mm and not re.search(r"(메일|날씨|일정|뉴스)", mm.group(4)):   # '1월 1일에 알려줘 새해 인사': 내용이 뒤에 옴
        t_r = f"{mm.group(1)} {mm.group(4)} 알려줘"
    m = re.search(r"^(.+?)\s*(이?라고|하라고|으라고|라고)\s*(좀\s*)?(알려|말해|해)\s*(줘|주세요|줄래)\s*$", t_r) \
        or re.search(r"^(.+?)\s+(알려|말해)\s*(줘|주세요|줄래)\s*$", t_r) or re.search(r"^(.+?에)\s*()(알려|말해)\s*(줘|주세요|줄래)\s*$", t_r)
    if m and not re.search(r"(메일|날씨|일정|스케줄|미세\s*먼지|환율|뉴스|방법|어떻게|뭐|왜|누가|어디|비밀번호|비번|\d+\s*(분|시간)\s*(전|뒤|후)|^\s*(오늘|내일|모레|이번\s*주)?\s*(해야\s*)?할\s*일\s*(좀\s*)?(알려|말해))", t) \
            and not (not re.search(r"(라고|하라고|으라고)\s*(알려|말해)", t) and not re.search(r"\d{1,2}\s*시|\d{1,2}:\d{2}", t) and web_search_args(t)):   # '내일 할 일 알려줘'는 알림이 아니라 할 일 목록, '오늘 경기 결과 알려줘'는 검색
        from jarvis.mind.when import parse_when

        w = parse_when(t_r)
        if w.day is not None or w.has_time:   # '저녁 8시에 약 먹으라고 해줘', '금요일에 보고서 내라고 알려줘'
            from jarvis.mind.when import DATE_WORDS

            src = re.sub(r"(오전|오후|아침|저녁|밤|새벽|낮|점심)\s*(?=\d)", " ", DATE_WORDS.sub(" ", m.group(1)))   # '저녁 8시'의 '저녁'
            part = "" if re.search(r"\d{1,2}\s*시(?!간)|\d{1,2}:\d{2}", src) else "오전|오후|아침|저녁|밤|새벽|낮|점심|"   # 시각이 따로 있으면 '점심'은 알릴 내용
            what = re.sub(r"(오늘|내일|낼|모레|글피|이번\s*주|다음\s*주|담주|다음\s*달|이번\s*달|[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}\s*일|"
                          + part + r"\d{1,2}\s*시(?!간)\s*(\d{1,2}\s*분|반)?|\d{1,2}:\d{2}|쯤|에는|에)\s*", " ", src)
            what = re.sub(r"\s+", " ", what).strip(" .,")
            said = m.group(2) if m.group(2) and m.group(2).endswith("라고") else ""
            out.update(intent="remind", args={"at_text": t_r, "text": f"{what}{said} 하셨어요" if what and said else (what or "알림")})
            return out
    if _SELECT.search(t):
        out.update(intent="selection", args={"task": t})
        return out
    if _PAGE.search(t) and not _URL.search(t):
        out.update(intent="page", args={"task": t})
        return out
    m = _SNIP_USE.search(t)
    if m and (m.group(2) or _snippet_exists(m.group(1).strip(" '\""))
              or (re.search(r"(붙여|입력)", t) and re.search(r"(주소|이메일|전화\s*번호|폰\s*번호|아이디|인사말|서명)", m.group(1)))):   # '내 이메일 주소 붙여넣어': 상용구 (없으면 저장하는 법을 알려 줌, 전에는 메일 목록을 봤음)
        out.update(intent="snippet", args={"op": "paste" if re.search(r"(붙여|입력|쳐)", t) else "copy",
                                            "name": m.group(1).strip(" '\"")})
        return out
    if _CLIP.search(t):
        out.update(intent="clipboard", args={"task": t})
        return out
    if _TODO.search(t) and not re.search(r"(일정|캘린더)", t):
        out.update(intent="todo", args=todo_args(t))
        return out
    if re.fullmatch(r"\s*(오늘|내|남은)?\s*(할\s*거|남은\s*일|밀린\s*일)\s*(목록|리스트)?\s*(뭐\s*있어|뭐야|뭐\s*있지|보여\s*줘|알려\s*줘|있어)?\s*\??\s*", t):
        out.update(intent="todo", args={"op": "overdue"} if "밀린" in t else {"op": "list", "all": False})   # '오늘 할 거', '남은 일' (전에는 대화로 갔음)
        return out
    if re.fullmatch(r"\s*(노래|음악|곡)?\s*(셔플|랜덤\s*재생|무작위\s*재생)\s*(해|켜|해줘|켜줘)?\s*|\s*(\d{1,3}\s*초|\d{1,2}\s*분)\s*(앞으로|뒤로|넘겨|건너뛰어|되감아)\s*(가|가줘|줘|넘겨줘|감아줘)?\s*", t):
        out.update(intent="notyet", args={"say": "반복·셔플과 몇 초 넘기기는 재생 앱마다 단축키가 달라서 아직 못 해요. 재생 중인 앱에서 눌러 주세요. 재생·멈춤·다음 곡·이전 곡은 할 수 있어요."})
        return out
    if re.fullmatch(r"\s*(방송|송출)\s*(시작|켜기)\s*전\s*(에\s*)?(체크|점검|확인|준비)\S*\s*", t):
        out.update(intent="stream_prep", args={})   # '방송 시작 전 체크': 방송 준비 확인 (전에는 그때 할 일로 봐서 못 한다고 했음)
        return out
    if re.fullmatch(r"\s*(오늘\s*)?(방송|송출)\s*(몇\s*시에|언제)\s*(켰어|켰지|시작했어|시작했지|켰더라)\s*[?？]?\s*", t):
        out.update(intent="stream_report", args={})   # '방송 몇 시에 켰어': 방송 중이면 지금까지, 아니면 마지막 방송 (시작 시각 포함, 전에는 대화)
        return out
    if re.fullmatch(r"\s*(이번\s*주|이번\s*달|지난\s*주|한\s*주|일주일)\s*(동안\s*)?(방송|송출)\s*(시간|몇\s*시간|얼마나)\S*\s*[?？]?\s*", t):
        out.update(intent="notyet", args={"say": "여러 방송을 합친 시간은 아직 못 세요. '방송 요약'이라고 하시면 마지막 방송(또는 지금 방송) 시간과 숫자를 보여 드려요."})
        return out
    if re.fullmatch(r"\s*(오늘\s*)?(클립|하이라이트)\s*(몇\s*개|얼마나)\s*(야|있어|땄어|했어|남겼어)?\s*[?？]?\s*", t):
        out.update(intent="highlight", args={"op": "list"})   # '클립 몇 개': 남긴 하이라이트 목록 (전에는 대화)
        return out
    if re.fullmatch(r"\s*(방송\s*중\s*|채팅\s*|시청자\s*)?(질문|물어본\s*거)\s*(들)?\s*(정리|모아|뭐\s*있어|뭐야|보여)\S*\s*[?？]?\s*", t):
        out.update(intent="stream_chat", args={"op": "faq"})   # '방송 중 질문 정리': 자주 나온 질문 (채팅은 저장하지 않고 지금 읽은 것만, 전에는 대화)
        return out
    if stream_when(t):
        out.update(intent="notyet", args={"say": "방송이 언제 시작하고 끝날지는 제가 미리 알 수 없어서, 그때에 맞춰 하는 건 아직 못 해요. 지금은 아무것도 하지 않았어요. "
                                                 "'10시 50분에 알려줘'처럼 시각으로 말씀해 주시면 그때 알려 드려요."})
        return out   # '방송 종료 5분 전에 알려줘', '방송 끝나면 공지 올려': 전에는 방송을 끄려 했음
    ob = obs_args(t) if (_OBS.search(t) or obs_source_args(t) or re.search(r"(obs|OBS|오비에스|방송)\s*녹화\S*\s*(파일|폴더)?\s*(은|는|이|가)?\s*(어디|어딨)", t)) else None
    if ob is not None:
        out.update(intent="obs", args=ob)
        return out
    if re.fullmatch(r"(비|눈)\s*(가|이)?\s*(오면|내리면|올\s*것\s*같으면)\s*(나한테\s*)?(알려|말해)\S*", t.strip().rstrip("? ")):
        out.update(intent="weather", args={"op": "watch_refuse"})   # '비 오면 알려줘': 날씨를 지켜보다 알리기는 아직 없음
        return out
    if re.fullmatch(r"(새\s*)?(메일|이메일)\s*(이|가)?\s*(오면|들어오면|도착하면)\s*(바로\s*)?(알려|말해)\S*", t.strip().rstrip("? ")):
        out.update(intent="mail", args={"op": "notify_state"})   # '메일 오면 알려줘': 새 메일 알림 켜져 있는지
        return out
    m = re.fullmatch(r"(매일\s*)?아침\s*브리핑\s*(은|을|를)?\s*((오전|아침)?\s*\d{1,2}\s*시(\s*반|\s*\d{1,2}\s*분)?)\s*(으로|로|에)?\s*(해\s*줘|해줘|바꿔\S*|맞춰\S*|해)?", t.strip().rstrip(".! "))
    if m:   # '아침 브리핑 7시로': 그 시각 반복 예약
        from jarvis.mind.schedule import parse as parse_schedule

        hh = m.group(3) if re.search(r"(오전|아침)", m.group(3)) else "아침 " + m.group(3)
        sch = parse_schedule(f"매일 {hh}에 브리핑해줘")
        if sch:
            out.update(intent="schedule", args=sch)
            return out
    if re.fullmatch(r"매일\s*아침\s*(에\s*)?브리핑\s*(해\s*줘|해줘|해|좀\s*해\s*줘)", t.strip().rstrip(".! ")):
        out.update(intent="briefing", args={"op": "auto_info"})   # 아침 첫 사용 때 자동으로 함
        return out
    if _BRIEF.search(t) and not _MAIL.search(t):
        out.update(intent="briefing")
        return out
    if re.search(r"(바쁜|일정\s*많은|제일\s*빡빡한|한가한|여유\s*있는)\s*날", t) and re.search(r"(이번\s*주|다음\s*주|담주|이번\s*달|다음\s*달)", t):
        out.update(intent="calendar", args={"op": "busy_days", "free": bool(re.search(r"(한가|여유)", t)), "text": t})
        return out
    if _CAL_AT.match(t.strip()) and int(_CAL_AT.match(t.strip()).group(3)) <= 24:
        out.update(intent="calendar", args=calendar_args(t))   # '3시에 뭐 있어' (전에는 대화로 갔음)
        return out
    m = re.match(r"^(.{1,15}?)\s*(끝나고|끝나면)\s*(는|엔|에는)?\s*(뭐|무슨\s*(일|일정|약속))\s*(있|해|하)", t)
    if m and re.search(r"(회의|미팅|약속|수업|진료|치과|병원|면접|상담|일정|세미나|발표)", m.group(1)):
        out.update(intent="calendar", args=calendar_args(t))   # '회의 끝나고 뭐 있어'
        return out
    if re.search(r"(자주\s*쓰는\s*(명령|말|기능)|요즘\s*(내가|나|제가)?\s*(뭘|뭐|무슨\s*걸)\s*자주\s*(해|시켜|부탁해|써))", t):
        out.update(intent="usage_stats", args={"days": 7})
        return out
    if re.fullmatch(r"(오늘|내일|낼|모레)\s*(은|는)?\s*(일정\S*\s*)?몇\s*시에?\s*(끝나|끝)\S*", t.strip().rstrip("?")):
        out.update(intent="calendar", args={"op": "last", "text": t})   # '모레 몇 시에 끝나': 그날 마지막 일정
        return out
    if re.fullmatch(r"(지금\s*|오늘\s*)?(밖|밖에|바깥|바깥은)?\s*(은\s*)?몇\s*도(야|예요|에요|지|냐)?", t.strip().rstrip("? ")):
        out.update(intent="weather", args=weather_args("지금 날씨"))   # '지금 몇 도야': 바깥 기온
        return out
    mt_ = re.fullmatch(r"(내일|낼|모레|주말|토요일|일요일|이번\s*주)\s*(은|는)?\s*(최고|최저)?\s*(기온\s*)?몇\s*도(야|예요|에요|지|냐|래|라던데)?", t.strip().rstrip("? "))
    if mt_:   # '내일 몇 도야': 그날 날씨 (전에는 못 알아들음)
        out.update(intent="weather", args=weather_args(f"{mt_.group(1)} 날씨"))
        return out
    if re.search(r"몇\s*시(에|까지)?\s*(일어나야|나가야|출발해야|준비해야)", t) and not re.search(r"(알람|깨워)", t):
        out.update(intent="calendar", args={"op": "first", "text": t})   # '내일 몇 시에 일어나야 돼': 그날 첫 일정
        return out
    m = re.match(r"^((?:크롬|엣지|웨일|브라우저|파이어폭스)\s*(?:에서|으로|로)\s*)?(네이버|유튜브|구글|다음|치지직|숲|아프리카|트위치|깃허브|지메일)\s*(을|를|좀|에|으로|로)?\s*(열어|켜|띄워|들어가|접속해|접속|가\s*줘|가줘|가)\S*\s*$", t.strip())
    if m and m.group(2) == "다음" and (m.group(4).startswith("가") or m.group(3) in ("으로", "로", "에")):
        m = None   # '다음으로 가'는 다음 누리집이 아님
    if m and (m.group(1) or m.group(2) in ("네이버", "구글", "다음", "깃허브", "지메일") or m.group(4).startswith(("들어가", "접속", "가")) or m.group(2) == "유튜브"
              or (m.group(2) in ("치지직", "트위치", "숲", "아프리카") and re.match(r"(열어|띄워)", m.group(4)))):   # '치지직 열어': 누리집 (전에는 채팅을 읽었음). '치지직 켜'는 방송 켜기와 헷갈려서 그대로   # 누리집 이름 -> 주소 ('유튜브 열어'는 사이트) ('유튜브 들어가'는 사이트)
        site = {"네이버": "https://www.naver.com", "유튜브": "https://www.youtube.com", "구글": "https://www.google.com", "다음": "https://www.daum.net",
                "치지직": "https://chzzk.naver.com", "숲": "https://www.sooplive.co.kr", "아프리카": "https://www.sooplive.co.kr",
                "트위치": "https://www.twitch.tv", "깃허브": "https://github.com", "지메일": "https://mail.google.com"}[m.group(2)]
        out.update(intent="act", args={"op": "open_url", "url": site})
        return out
    m = re.match(r"^((?:https?://)?(?:[a-z0-9-]+\.)+(?:com|net|org|kr|co\.kr|io|tv|me|dev))(/\S*)?\s*(을|를|좀)?\s*(열어|들어가|띄워)\S*\s*$", t.strip(), re.I)
    if m:   # 'naver.com 열어줘'
        url = m.group(1) + (m.group(2) or "")
        out.update(intent="act", args={"op": "open_url", "url": url if url.lower().startswith("http") else "https://" + url})
        return out
    if re.fullmatch(r"(반복\s*)?(예약|예약된\s*(거|것|게|일)|예약해\s*둔\s*(거|것|게|일))\s*(뭐|뭐\s*있어|뭐\s*있지|목록|보여\s*줘|보여줘|알려\s*줘|있어|몇\s*개)\S*", t.strip().rstrip("?")):
        out.update(intent="schedule", args={"op": "list"})   # '예약된 거 뭐 있어': 반복 예약 목록
        return out
    if re.fullmatch(r"(타이머|알람)\s*(이|가)?\s*(얼마나|몇\s*분)?\s*(남았어|남았지|남았나|얼마\s*남았어)", t.strip().rstrip("?")):
        out.update(intent="timer", args={"op": "left", "label": ""})   # '타이머 얼마 남았어'
        return out
    if re.fullmatch(r"(오늘|내일|낼|모레|이번\s*주)\s*(많이\s*)?(바빠|바쁘지|바쁘냐|바쁜가|일정\s*많아)", t.strip().rstrip("?")):
        out.update(intent="calendar", args={"op": "list", "text": t})   # '오늘 바빠?': 그날 일정
        return out
    m = re.match(r"^(\d{1,3})\s*번\s*예약\s*(을|를|은|는)?\s*(취소|꺼|끄|지워|빼|없애|그만)", t.strip())
    if m:   # '1번 예약 취소' = /예약취소 1
        out.update(intent="schedule", args={"op": "cancel", "id": int(m.group(1))})
        return out
    m = re.match(r"^(.{1,12}?)\s*(반복\s*)?예약\s*(을|를|은|는)?\s*(좀\s*)?(취소|꺼|끄|지워|빼|없애|그만)\S*\s*$", t.strip())
    if m and re.fullmatch(r"(컴퓨터|컴|pc|PC|피씨)\s*(끄기|종료|꺼짐|재시작|재부팅)", m.group(1).strip()):   # '컴퓨터 끄기 예약 취소': 윈도우 끄기 예약을 풂 (자비스 예약 목록이 아님)
        out.update(intent="system", args={"op": "shutdown_cancel"})
        return out
    if m and not re.search(r"(다|전부|모두|모든|반복|\d|번)", m.group(1)):   # '날씨 예약 취소' (전에는 날씨를 알려 줬음)
        out.update(intent="schedule", args={"op": "cancel", "word": m.group(1).strip()})
        return out
    mm_ = re.match(r"^메모\s*(에서|를|좀)?\s*(검색|찾기|찾아)\S*\s*[:：]?\s*(.+)$", t.strip()) or re.match(r"^(.+?)\s*(을|를)?\s*메모\s*(에서)\s*(검색|찾아)\S*$", t.strip())
    if mm_:   # '메모 검색 장보기', '장보기 메모에서 찾아줘' (전에는 웹 검색으로 갔음)
        q = mm_.group(3) if mm_.re.pattern.startswith("^메모") else mm_.group(1)
        out.update(intent="memo", args={"op": "find", "query": re.sub(r"\s*(해줘|해|줘)$", "", q.strip())})
        return out
    mr_ = re.match(r"^(대화|얘기|채팅\s*기록|대화\s*기록)\s*(에서|중에)\s*(.+?)\s*(을|를)?\s*(검색|찾아)\S*$", t.strip())
    if mr_:   # '대화에서 치과 검색해줘': 나눈 대화에서 찾기
        out.update(intent="recall", args={"text": f"{mr_.group(3)} 얘기 했던 거 찾아줘"})
        return out
    sq = web_search_args(t)
    if sq:   # '네이버에서 날씨 검색해줘', '구글에 X 쳐줘', 'X 네이버에 검색해줘', '인터넷에 X 검색', 'X 검색 좀 해줘'
        out.update(intent="search_web", args=sq)
        return out
    if re.fullmatch(r"(오늘|요즘|최신|주요)?\s*(뉴스|헤드라인)\s*(좀)?\s*[.?]?|(뉴스\s*)?(헤드라인|속보)\s*(좀\s*)?(있어|있나|알려\s*줘|알려줘|뭐야|뭐\s*있어)?\s*\??|(\S+\s*)?말고\s*뉴스\s*(좀\s*)?(알려\s*줘|알려줘|보여\s*줘)?", t.strip()):   # '속보 있어?', '뉴스 헤드라인', '날씨 말고 뉴스'
        out.update(intent="news", args={"topic": ""})
        return out
    if not _MAIL.search(t) and re.search(r"(답장|회신)\s*(좀\s*)?(해|보내|써)", t) and not re.search(r"(채팅|디스코드|댓글|문자|카톡|카카오|슬랙|dm)", t, re.I):
        out.update(intent="mail", args={"op": "reply", "number": 0, "text": t})   # '거기에 알겠다고 답장해줘': 방금 읽은 메일에 답장
        return out
    m = re.match(r"^(.+?)\s*(한테서|에게서|한테|에게|에서)\s*(온|보낸)\s*(거|것|게|연락)\s*(있|왔)\S*\s*\??$", t.strip())
    if m and not re.search(r"(택배|문자|카톡|전화)", t):
        out.update(intent="mail", args={"op": "from", "name": re.sub(r"(님|씨)$", "", m.group(1).strip())})   # '엄마한테 온 거 있어?': 메일로 찾음
        return out
    if _MAIL.search(t):
        out.update(intent="mail", args=mail_args(t))
        return out
    m = re.fullmatch(r"(.{1,12}?)\s*(관련\s*)?(뉴스|소식)\s*(좀)?", t.strip().rstrip("? "))
    if m and not _MAIL.search(t) and not re.search(r"(새\s*소식|무슨|좋은|나쁜|기쁜)", m.group(1)):   # '경제 뉴스', 'IT 뉴스'
        out.update(intent="news", args=news_args(t))
        return out
    mc = re.fullmatch(r"(비트코인|이더리움|리플|도지\s*코인|솔라나)\s*(은|이|지금)?\s*(얼마|얼마야|얼마예요|몇\s*원|어때)", t.strip().rstrip("? "))
    if mc:   # '비트코인 얼마야' (전에는 대화로 갔음): 시세 검색 화면만 엶 (사고팔기는 하지 않음)
        out.update(intent="search_web", args={"query": f"{mc.group(1)} 시세", "site": "네이버"})
        return out
    mk = re.fullmatch(r"(오늘\s*|지금\s*)?(코스피|코스닥|나스닥|다우|S&P\s*500|금값|금\s*시세|은값|기름값|유가|휘발유\s*값?|경유\s*값?|국제\s*유가)\s*(지수|시세)?\s*(은|이|가)?\s*(얼마|얼마야|어때|몇이야|몇|올랐어|내렸어|떨어졌어|알려\s*줘|알려줘|좀)?", t.strip().rstrip("? "), re.I)
    if mk:   # '코스피 어때', '기름값': 날마다 바뀌는 값이라 검색 결과 화면을 엶 (지어내지 않음, 전에는 그냥 대화)
        q = re.sub(r"\s+", " ", mk.group(2)).strip()
        q = {"금값": "금 시세", "은값": "은 시세", "기름값": "휘발유 가격", "휘발유": "휘발유 가격", "휘발유 값": "휘발유 가격", "경유": "경유 가격", "경유 값": "경유 가격"}.get(q, q)
        out.update(intent="search_web", args={"query": q if re.search(r"(시세|가격|유가)", q) else f"{q} 지수", "site": "네이버"})
        return out
    if re.fullmatch(r"(현관\s*)?문\s*(이|은)?\s*(잘\s*)?(잠겼|잠겨\s*있|잠가져\s*있|열려\s*있|닫혀\s*있)\S*", t.strip().rstrip("? ")):
        out.update(intent="home", args={"op": "state", "device": "현관문"})   # '문 잠겼어?': 현관문 상태만 봄 (전에는 대화로 갔음)
        return out
    m = re.fullmatch(r"(.{1,15}?)\s*(의\s*)?(가격|주가|시세)\s*(은|이)?\s*(얼마|얼마야|어때|알려\s*줘|알려줘|좀)?", t.strip().rstrip("? "))
    sm = re.fullmatch(r"(?:주식\s+(\S{1,12})|(\S{1,12})\s*주식\s*(?:은|이)?\s*(?:얼마|얼마야|어때|몇\s*원|올랐어|내렸어|떨어졌어))", t.strip().rstrip("? "))
    if re.fullmatch(r"(좀\s*)?(더\s*)?(크게|작게|조용히|작은\s*소리로|큰\s*소리로)\s*(좀\s*)?(말해|말해\s*줘|말해줘|얘기해\S*|대답해\S*)", t.strip().rstrip(".! ")):
        up_ = re.search(r"(크게|큰)", t)   # '더 크게 말해' (전에는 대화): 목소리 크기만 따로는 못 바꿈
        out.update(intent="notyet", args={"say": "제 목소리 크기만 따로 바꾸기는 아직 못 해요. 컴퓨터 소리 전체를 " + ("키우려면 '소리 키워'" if up_ else "줄이려면 '소리 줄여'") + "라고 해 주세요. 아무것도 바꾸지 않았어요."})
        return out
    if re.fullmatch(r"(너\s*|네\s*|니\s*)?(이름|부르는\s*이름|호출어)\s*(을|를)?\s*(\S{1,10}\s*(으로|로)\s*)?(바꿔|바꾸자|바꿀래|변경\S*)\S*(\s+\S{1,10})?|(너\s*)?이름\s*자비스\s*말고\s*.{0,15}", t.strip().rstrip(".! ")) and not re.search(r"(파일|폴더|사진|창|탭|일정|메일|할\s*일|별명)", t):
        out.update(intent="notyet", args={"say": "부르는 이름(호출어) 바꾸기는 아직 못 해요. 설정의 wake_words 값이지만, 다른 이름을 알아듣는지는 확인하지 못했어요. 아무것도 바꾸지 않았어요."})   # 전에는 대화
        return out
    if re.fullmatch(r"(다음|이번\s*주|내일|오늘)\s*방송\s*(은|이)?\s*(언제|몇\s*시|무슨\s*요일)\S*", t.strip().rstrip("? ")):
        out.update(intent="calendar", args={"op": "find", "word": "방송", "text": t})   # '다음 방송 언제야': 일정에서 '방송' 찾기 (전에는 대화)
        return out
    vu_ = re.fullmatch(r"(유튜브|영상|동영상|쇼츠|클립)?\s*(에|을|를)?\s*(업로드|올려|올리기|편집|자막|썸네일)\s*(을|를|좀)?\s*(해|해\s*줘|해줘|만들어\S*|달아\S*|넣어\S*|줘)?|(썸네일|자막)\s*(을|를|좀)?\s*(만들어|달아|넣어)\S*|(클립|녹화\s*파일|영상)\s*(을|를|좀)?\s*편집\S*", t.strip().rstrip(".! "))
    if vu_ and (vu_.group(1) or vu_.group(6) or vu_.group(9) or vu_.group(3) in ("썸네일", "자막", "편집") or re.match(r"(업로드|편집)", t.strip())):   # '유튜브 업로드', '썸네일 만들어' (전에는 대화)
        out.update(intent="notyet", args={"say": "영상 올리기·편집·썸네일·자막 만들기는 자비스가 아직 못 해요 (올리기는 공개되는 일이라 만들지 않았어요). 아무것도 하지 않았어요. 방송 중 장면 표시는 '클립 따줘'로 할 수 있어요."})
        return out
    if re.fullmatch(r"(방송\s*)?(녹화|녹화된)\s*(파일|영상)\s*(은|는|이)?\s*(어디|어딨\S*|어디\s*있\S*|어디\s*저장\S*)", t.strip().rstrip("? ")):
        out.update(intent="obs", args={"op": "record_dir"})   # '녹화 파일 어디' (전에는 '녹화'라는 이름의 파일을 찾았음): OBS 녹화 폴더
        return out
    pl_ = re.fullmatch(r"(?:(지금|오늘|밤에|새벽에)\s*)?(?:(문\s*연|문\s*여는|영업\s*(?:중인|하는)|24\s*시간|일요일에?\s*하는)\s*)?(?:근처\s*|가까운\s*|주변\s*)?(약국|병원|응급실|편의점|마트|주유소|은행|세탁소|카페|식당|빨래방|철물점|동물\s*병원)\s*(?:이|은|는)?\s*(어디\S*|어딨\S*|찾아\S*|알려\S*|있어\S*|좀)?", t.strip().rstrip("? "))
    if pl_ and (pl_.group(2) or pl_.group(4)):   # '병원 어디', '지금 문 연 약국' (전에는 대화): 네이버 검색 (지도는 위치를 보고 보여 줌)
        out.update(intent="search_web", args={"query": " ".join(x for x in (re.sub(r"\s+", " ", pl_.group(2) or "근처"), pl_.group(3)) if x), "site": "네이버"})
        return out
    gw_ = re.fullmatch(r"([가-힣A-Za-z0-9]{1,12}(?:역|공항|터미널|대학교|대학|병원|시청|구청|공원|해수욕장|타워|월드|랜드))\s*(?:까지|에)\s*(?:가려면\s*)?(?:얼마나\s*걸려|몇\s*분\s*걸려|몇\s*시간\s*걸려|몇\s*분|몇\s*시간|어떻게\s*가|가는\s*법)\S*", t.strip().rstrip("? "))
    if gw_:   # '서울역까지 얼마나 걸려' (전에는 대화): 길찾기 검색 (지어내지 않음)
        out.update(intent="search_web", args={"query": f"{gw_.group(1)} 가는 길", "site": "네이버"})
        return out
    if re.fullmatch(r"(내|나의|지금\s*내|여기)\s*(위치|어디\s*야|어디야|어디|주소)\s*(어디\S*|알려\S*|뭐야)?", t.strip().rstrip("? ")):
        out.update(intent="notyet", args={"say": "지금 위치는 자비스가 몰라요 (위치 정보를 쓰지 않아요). 집 주소를 기억시켜 두셨다면 '우리 집 주소 뭐야'로 물어보세요."})   # 전에는 대화
        return out
    dw_ = re.fullmatch(r"(?:(?:단어|낱말)\s*)?(?:뜻|의미)\s*(?:좀\s*)?(?:알려\s*줘|알려줘|찾아\s*줘|찾아줘)\s*[:：]?\s*([가-힣A-Za-z]{1,15})|['\"“]?([가-힣A-Za-z]{1,15}?)['\"”]?\s*(?:이|가|은|는)?\s*(?:무슨\s*)?(?:뜻|의미)\s*(?:이야|야|가\s*뭐야|뭐야|좀|알려\s*줘|알려줘|찾아\s*줘|찾아줘)?|([가-힣]{1,10})\s*(?:을|를)?\s*(영어|일본어|중국어)\s*(?:로|으로)\s*(?:뭐야|뭐라고\s*해|뭐지)?", t.strip().rstrip("? "))
    if dw_ and not re.search(r"(이거|그거|저거|이\s*말|그\s*말|방금|무슨\s*뜻이야\s*$)", t) and (dw_.group(1) or dw_.group(2) or dw_.group(3)) not in ("내", "니", "네", "그", "이", "무슨", "그게", "이게", "너", "나"):
        w_ = (dw_.group(1) or dw_.group(2) or dw_.group(3)).strip()   # '의연하다 뜻', '사과 영어로' (전에는 대화): 지어내지 않고 네이버 검색(사전) 결과를 엶
        out.update(intent="search_web", args={"query": f"{w_} {dw_.group(4)}로" if dw_.group(3) else f"{w_} 뜻", "site": "네이버"})
        return out
    if re.fullmatch(r"(이번\s*주\s*)?로또\s*(번호|당첨\s*번호|결과|몇\s*번)\s*(뭐야|뭐였어|알려\s*줘|알려줘|좀|나왔어)?", t.strip().rstrip("? ")):
        out.update(intent="search_web", args={"query": "로또 당첨 번호", "site": "네이버"})   # '로또 번호' (전에는 대화): 당첨 번호 검색. 사기는 하지 않음
        return out
    fo_ = re.fullmatch(r"(오늘|내일|이번\s*주|올해|새해|\d{4}년)?\s*(의\s*)?((?:[가-힣]{1,3}\s*)?(?:띠|자리)\s*)?(운세|별자리\s*운세|띠\s*운세|운세\s*봐\s*줘)\s*(좀|알려\s*줘|알려줘|봐\s*줘|봐줘|어때)?", t.strip().rstrip("? "))
    if fo_:   # '오늘 운세', '쥐띠 운세' (전에는 대화): 지어내지 않고 검색 결과를 엶
        out.update(intent="search_web", args={"query": re.sub(r"\s+", " ", f"{fo_.group(1) or '오늘'} {(fo_.group(3) or '').strip()} 운세").strip(), "site": "네이버"})
        return out
    bm_ = re.fullmatch(r"(?:(\d{1,4}(?:-\d{1,2})?)\s*번\s*)?(버스|지하철|전철)\s*(은|는|이)?\s*(언제\s*(와|오지|올까|와요)|도착\S*|막차\S*|첫차\S*|시간\S*)\s*(시간)?\s*(알려\s*줘|알려줘|좀|언제야|몇\s*시야)?", t.strip().rstrip("? "))
    if bm_:   # '146번 버스 언제 와', '지하철 막차' (전에는 대화): 날마다 바뀌는 값이라 검색 결과를 엶. 번호 없는 버스는 물어봄
        if bm_.group(2) == "버스" and not bm_.group(1) and not re.search(r"(막차|첫차)", t):
            out.update(intent="notyet", args={"say": "몇 번 버스인지 같이 말씀해 주세요. 예: '146번 버스 언제 와'. 네이버 검색으로 열어 드려요."})
        else:
            kw_ = "막차 시간" if "막차" in t else ("첫차 시간" if "첫차" in t else "도착 정보")
            q_ = f"{bm_.group(1)}번 버스 {kw_}" if bm_.group(1) else f"{bm_.group(2)} {kw_}"
            out.update(intent="search_web", args={"query": q_, "site": "네이버"})
        return out
    if re.fullmatch(r"(오늘|요즘|지금|이번\s*주)?\s*(주식|주식\s*시장|증시|코스피|코스닥)\s*(은|는|이)?\s*(어때|어때요|어떄|분위기\s*어때|어떻게\s*됐어|올랐어|내렸어|떨어졌어)", t.strip().rstrip("? ")):
        out.update(intent="search_web", args={"query": "오늘 증시", "site": "네이버"})   # '주식 어때' (전에는 '어때 주가'를 찾았음): 사고팔기는 아님
        return out
    if not m and sm and (sm.group(1) or sm.group(2)) not in ("내", "제", "우리", "공부", "투자", "어때", "얼마", "뭐", "요즘", "오늘") and not re.search(r"(사|팔|매수|매도|주문)", t):
        m = re.match(r"(.*)()(주가)", f"{sm.group(1) or sm.group(2)}  주가")   # '삼성전자 주식 얼마', '주식 삼성전자' (전에는 대화): 사고팔기는 아님
    if m and not re.search(r"(환율|달러|엔화|유로)", t):   # '비트코인 가격', '삼성전자 주가': 날마다 바뀌는 값이라 검색 결과 화면을 엶 (지어내지 않음)
        out.update(intent="search_web", args={"query": f"{m.group(1).strip()} {m.group(3)}", "site": "네이버"})
        return out
    if _NEWS.search(t) and not _MAIL.search(t) and (re.search(r"(알려|보여|정리|요약|뭐|있어|읽어|찾아)", t) or re.search(r"(뉴스|헤드라인)\s*\d{1,2}\s*(개|건|가지)\s*(만|씩)?\s*$", t.strip())):
        out.update(intent="news", args=news_args(t))
        return out
    if _WEATHER.search(t) and not _CAL.search(t) and not (re.search(r"(바람|몇\s*도)", t) and re.search(r"(선풍기|에어컨|서큘|히터|온풍기|드라이기|보일러|냉장고|방|거실|실내|집)", t) and not re.search(r"(날씨|기온|비|눈|밖)", t)) and not (re.search(r"(습도|온도)", t) and re.search(r"(에어컨|방|안방|거실|실내|집|가습기|제습기|침실|센서)", t)) \
            and not (re.search(r"(추워|춥|더워|덥)", t) and re.search(r"(에어컨|냉난방기|히터|보일러|난방)", t)) and not re.fullmatch(r"(아\s*)?(너무\s*)?(추워|춥다|더워|덥다)[.!~]*", t.strip()) and not t.startswith("화면에서") and not re.search(r"(직접|대신)\s*해", t):
        out.update(intent="weather", args=weather_args(t))
        return out
    la = locate_args(t)
    if la is not None:   # '화면에서 저장 단추 어디 있어?': 보기만 (누르지 않음)
        out.update(intent="screen_locate", args=la)
        return out
    if re.fullmatch(r"\s*(이|지금\s*뜬|화면에\s*뜬|방금\s*뜬|이\s*창에\s*뜬)\s*(에러|오류|경고|에러\s*메시지|오류\s*메시지|알림\s*창|팝업|창)\s*(은|는)?\s*(뭐야|뭐지|뭐라는\s*거야|무슨\s*뜻이야|왜\s*떠|어떻게\s*해)\s*\??\s*", t):
        out.update(intent="read_screen")   # '이 에러 뭐야': 화면을 읽고 설명 (전에는 화면을 보지 않고 대화로 갔음, 누르지는 않음)
        return out
    if re.fullmatch(r"\s*(최근|요즘|최근에)\s*(연|열어\s*본|만든|수정한|저장한|받은)?\s*(파일|문서)\s*(들|목록)?\s*", t):   # '최근 파일', '최근 문서' (전에는 대화)
        out.update(intent="find_file", args=find_file_args("최근 파일 찾아줘"))
        return out
    if re.fullmatch(r"\s*(와이파이|wifi|wi-fi)\s*(연결|설정|목록)\s*", t, re.I):   # '와이파이 연결' (전에는 대화): 설정 화면
        out.update(intent="system", args={"op": "settings_page", "page": "network-wifi", "said": "와이파이"})
        return out
    fx = re.fullmatch(r"\s*([^\s\\/:*?\"<>|]{1,40})\.(docx?|xlsx?|pptx?|pdf|txt|hwpx?|csv|png|jpe?g|mp4|mp3)\s*(파일)?\s*(을|를|좀)?\s*(열어|띄워|실행해)\S*\s*", t, re.I)
    if fx:   # '보고서.docx 열어' (전에는 '보고서.docx'라는 프로그램을 열려 했음): 그 이름 파일을 찾아서 하나면 엶
        out.update(intent="find_file", args={"op": "find", "query": fx.group(1), "exts": [fx.group(2).lower()], "days": None, "open_one": True})
        return out
    m = re.match(r"^(.{1,20}?)\s*(파일|문서)\s*(을|를|좀)?\s*(열어|띄워)\S*\s*$", t.strip()) \
        or re.match(r"^(.{1,20}?)\s+(pdf|PDF|엑셀|워드|한글\s*파일|피피티|ppt|PPT|xlsx|docx|hwp)\s*(을|를|좀)?\s*(열어|띄워)\S*\s*$", t.strip())   # '보고서 엑셀 열어'도
    if m and not re.match(r"^\d+\s*번", m.group(1)) and not re.search(r"(최근|방금|다운로드)", m.group(1)):
        fa = find_file_args(re.sub(r"\s*(을|를|좀)?\s*(열어|띄워)\S*\s*$", " 찾아줘", t.strip()))
        out.update(intent="find_file", args={**fa, "open_one": True})   # '보고서 파일 열어줘': 찾아서 하나면 엶
        return out
    m = re.search(r"(\d+)\s*번\s*(파일|문서)?\s*(열어|읽어|요약|보여)", t)
    if m and re.search(r"(파일|문서)", t):
        out.update(intent="find_file", args={"op": "open" if "열어" in t else "read", "number": int(m.group(1)), "task": t})
        return out
    if _FILE.search(t) and (re.search(r"(찾아|어디|있어\?|찾기)", t)
                            or re.fullmatch(r"(오늘|어제|이번\s*주에?|지난\s*주에?|저번\s*주에?|최근에?)?\s*\S{1,10}?\s*(파일|문서)\s*(들)?\s*(을|를)?\s*(다|전부|모두)?\s*(보여\s*줘|보여줘|목록|뭐\s*있어)\S*\s*\??", t.strip())
                            or re.fullmatch(r"(이번\s*주에?|지난\s*주에?|저번\s*주에?)\s*(받은|만든|저장한|다운\s*받은)\s*(파일|문서|거)\s*(뭐야|뭐\s*있어|보여\s*줘|보여줘)?\s*\??", t.strip())):   # 'pdf 파일 다 보여줘', '이번 주에 받은 파일'
        fa_ = find_file_args(t)
        if re.fullmatch(r"\s*(찾기|검색|찾아\S*|좀)?\s*", str(fa_.get("query") or "")) and str(fa_.get("query") or "") and not fa_.get("exts") and not fa_.get("days"):
            out.update(intent="notyet", args={"say": "어떤 파일을 찾을까요? '보고서 파일 찾아줘', '어제 받은 pdf'처럼 이름이나 종류를 같이 말씀해 주세요."})   # '파일 찾기': 전에는 '찾기'라는 이름을 찾았음
            return out
        out.update(intent="find_file", args=fa_)
        return out
    m = re.match(r"^(오늘\s*)?(일정|회의|미팅|수업)\s*(이|가|들)?\s*(다\s*)?(끝나면|끝나고\s*나면|끝난\s*뒤에?)\s+(.+)$", t.strip())
    if m:   # '오늘 일정 끝나면 불 꺼줘': 오늘 마지막 일정이 끝나는 시각에 그 일을 예약
        out.update(intent="calendar", args={"op": "after_events", "word": "" if m.group(2) == "일정" else m.group(2), "cmd": m.group(6).strip(), "text": t})
        return out
    m = re.search(r"^(.+?)\s*(시작하면|시작할\s*때|시작\s*전에)\s*(알려|알림|말해)", t)
    if m and re.search(r"(일정|약속|회의|미팅|진료|치과|수업|면접|방송)", m.group(1)) and not re.search(r"(매일|매주|마다|방송)", t):
        out.update(intent="calendar", args={"op": "remind_before", "minutes": 0, "src": m.group(1).strip(), "text": t})
        return out
    m = re.search(r"^(.+?)\s*(\d{1,3})\s*(분|시간)\s*전에\s*(미리\s*)?(알려|알림|말해|깨워)", t)
    if m and not re.search(r"(매일|매주|마다)", t):   # '회의 30분 전에 알려줘': 그 일정만 따로
        n = int(m.group(2)) * (60 if m.group(3) == "시간" else 1)
        out.update(intent="calendar", args={"op": "remind_before", "minutes": n, "src": m.group(1).strip(), "text": t})
        return out
    if re.search(r"(회의|미팅|약속)\S*\s*(몇\s*개|몇\s*번|몇\s*건)", t) and re.search(r"(오늘|내일|모레|이번\s*주|다음\s*주|담주|요일|\d+\s*일)", t):
        out.update(intent="calendar", args=calendar_args(t))
        return out
    if re.search(r"(오늘|내일|모레|낼)\s*(오전|오후|아침|저녁|밤|낮)\S*\s*(에|엔|에는)?\s*(뭐|무슨\s*(일|약속|일정))\s*(있|해|하)", t) \
            and not re.search(r"(날씨|먹|하지|할까|하면|방송)", t):
        out.update(intent="calendar", args={"op": "list", "text": t})
        return out
    if re.search(r"(주말|이번\s*달|다음\s*달|이달|크리스마스|성탄절|설날|추석|새해)\S*\s*(에|엔|에는)?\s*(뭐|무슨\s*(일|약속|일정))\s*(있|해|하)", t) \
            and not re.search(r"(날씨|방송|게임|영화|할\s*거|먹|하지|할까|하면)", t):
        out.update(intent="calendar", args={"op": "list", "text": t})
        return out
    if re.search(r"(다음|그\s*다음)\s*\S+(\s*\S+)?\s*까지\s*(얼마나|몇\s*(분|시간))\s*(남았|남아)", t) \
            or re.search(r"(남은|남아\s*있는|앞으로\s*있는)\s*(일정|약속|스케줄)|(지금|현재)\s*(진행\s*중|하는\s*중)\S*\s*(일정|회의|약속)", t):
        out.update(intent="calendar", args=calendar_args(t))
        return out
    m = re.search(r"(오늘|내일|모레|이번\s*주|다음\s*주|담주|이번\s*달|다음\s*달|[월화수목금토일]요일)\S*\s*(\S+)\s*(다|전부|모두)?\s*(보여|알려|뭐\s*있|있어)", t)
    if m and re.fullmatch(r"(회의|미팅|약속|면접|수업|진료|병원)", m.group(2)) and not re.search(r"(메일|파일)", t):
        out.update(intent="calendar", args={"op": "list", "word": m.group(2), "text": t})
        return out
    if re.search(r"(\d{1,2}\s*시)", t) and re.search(r"(넣어|잡아|추가해|등록해|추가|등록)\S*\s*$", t) \
            and not re.search(r"(할\s*일|메모|알림|알람|타이머|메일|루틴|장바구니|장보기|플레이리스트|파일|폴더|예약\s*\d|목록)", t) and not re.search(r"(매일|매주|마다|평일|주말)", t):
        out.update(intent="calendar", args={"op": "add", "text": t})   # '내일 3시에 미용실 넣어줘'
        return out
    m = re.match(r"^(.{1,15}?)\s*(일정|약속|예약)?\s*(을|를)?\s*(좀\s*)?(취소|취소해|빼|빼줘|지워|지워줘|없애)\S*\s*$", t.strip())
    if m and re.search(r"(회의|미팅|약속|면접|진료|치과|병원|수업|상담|미용실|저녁|점심)", m.group(1)) and not re.search(r"(\d+\s*번|타이머|알람|알림|할\s*일|메모|메일)", t):
        out.update(intent="calendar", args={"op": "delete", "text": t})   # '팀 회의 취소해줘': 늘 먼저 물음
        return out
    if re.search(r"(회의|미팅|약속|면접|진료|치과|병원|수업|상담)\S*\s*(예약|일정)?\s*(을|를|도)?\s*(좀\s*)?(잡아|넣어|추가|등록)", t) and re.search(r"(\d{1,2}\s*시|오늘|내일|모레|요일|\d{1,2}\s*일)", t) \
            and not re.search(r"(메일|할\s*일|알림)", t):
        out.update(intent="calendar", args={"op": "add", "text": t})
        return out
    if re.match(r"^(.{1,15}?)\s*(끝나고|끝나면|다음에|다음엔|후에|뒤에)\s*(는|엔|에는)?\s*(뭐|무슨\s*(일|일정|약속))\s*(있|해|하)", t) \
            and re.search(r"(회의|미팅|약속|면접|수업|진료|치과|병원|상담|일정|점심|저녁)", t) and not re.search(r"\d+\s*(분|시간)", t):
        out.update(intent="calendar", args=calendar_args(t))   # '회의 다음에 뭐 있어': 그 일정 바로 다음 일정 (전에는 대화로 갔음)
        return out
    _day = r"(오늘|내일|낼|모레|글피|(이번\s*주|다음\s*주|담주)?\s*[월화수목금토일]요일|\d{1,2}\s*월\s*\d{1,2}\s*일)"
    _hm = r"((오전|오후|아침|저녁|밤|점심|낮)\s*)?\d{1,2}\s*시(\s*\d{1,2}\s*분|\s*반)?"
    _bare = re.fullmatch(_day + r"\s+(" + _hm + r"\s+([가-힣A-Za-z][가-힣A-Za-z ]{0,14}?)|([가-힣A-Za-z][가-힣A-Za-z ]{0,14}?)\s+" + _hm + r")(\s*\d{1,2}\s*시간)?", t.strip().rstrip(".!~ "))
    if _bare and not re.search(r"(줘|해|야|어|지|까|나|니|요|다|꺼|켜|틀어|닫아|열어|잠가|알람|타이머|깨워|알려|날씨)$", t.strip().rstrip(".!~ ")) and "?" not in t:
        out.update(intent="notyet", args={"say": f"'{t.strip()}' 일정을 넣을까요? 넣으려면 '{t.strip()} 일정 추가해'라고 말씀해 주세요. 아직 넣지 않았어요."})
        return out   # '내일 3시 치과': 시키는 말이 없어서 넣지 않고 물음 (전에는 그냥 대화)
    _allday = re.fullmatch(_day + r"\s+(휴가|연차|반차|출장|여행|생일|기념일|쉬는\s*날|휴무|휴방|시험|이사|결혼식)", t.strip().rstrip(".!~ "))
    if _allday and "?" not in t:   # '다음 주 월요일 휴가': 하루 일정 (넣지 않고 물음, 전에는 대화)
        out.update(intent="notyet", args={"say": f"'{t.strip()}' 일정을 넣을까요? 넣으려면 '{t.strip()} 일정 추가해'라고 말씀해 주세요. 아직 넣지 않았어요."})
        return out
    me_ = re.fullmatch(r"\s*(.{1,12}?)\s*(은|는|이|가)?\s*(몇\s*시에|언제)\s*(끝나|끝나지|끝나\?|마쳐|끝이야|끝나는지)\S*\s*[?？]?\s*", t)
    if me_ and find_word(me_.group(1) + " 언제야"):   # '회의 언제 끝나': 그 일정 찾기 (끝나는 시각도 보여 줌, 전에는 대화)
        out.update(intent="calendar", args={"op": "find", "word": find_word(me_.group(1) + " 언제야"), "text": t})
        return out
    if re.search(r"(일정|약속|회의|미팅)\S*\s*(의\s*)?(제목|이름|메모|설명|장소|반복)\s*(을|를|좀)?\s*(바꿔|고쳐|추가|넣어|달아|변경|으로|로)", t) \
            or re.fullmatch(r"(일정|약속)\s*(을|를)?\s*(매주|매일|반복)\s*(으로|로)?\s*(바꿔|해|해줘|만들어)?\S*", t.strip()):
        out.update(intent="notyet", args={"say": "일정 제목·메모·장소·반복 바꾸기는 아직 못 해요. 시각 옮기기('3시 회의 4시로 옮겨')와 지우기('치과 일정 취소', 먼저 물음)는 할 수 있어요. 아무것도 바꾸지 않았어요."})
        return out   # 전에는 일정 목록을 보이거나 빈 메모를 만들었음
    if find_word(t) and not re.search(r"(메일|파일|택배|배송|기억)", t):   # '다음 치과 언제야'
        out.update(intent="calendar", args={"op": "find", "word": find_word(t), "text": t})
        return out
    if move_args(t) and not re.search(r"(매일|매주|마다)", t):
        out.update(intent="calendar", args=move_args(t))
        return out
    if _CAL.search(t) and not re.search(r"(매일|매주|마다)", t):
        out.update(intent="calendar", args=calendar_args(t))
        return out
    m = _DELAY.search(t)
    if m:   # '30분 뒤에 거실 불 꺼줘': 그때 한 번만
        rest = (t[:m.start()] + " " + t[m.end():]).strip()
        h = home_args(rest)
        if h is not None and h.get("op") == "act":
            n = delay_minutes(m)
            out.update(intent="home", args={**h, "delay_min": n, "command": rest})
            return out
    m = re.search(r"(\d{1,3})\s*초\s*(뒤|후|있다가|지나면|지나서)(\s*에(?=\s|$))?\s*", t)
    if m and 0 < int(m.group(1)) <= 600:   # '10초 뒤에 불 꺼' (전에는 '10초 뒤에 불'이라는 기기를 찾았음)
        rest = (t[:m.start()] + " " + t[m.end():]).strip()
        h = home_args(rest)
        if h is not None and h.get("op") == "act":   # 예약은 heartbeat_minutes 간격으로 확인해서 초 단위는 못 맞춤: 하지 않고 분으로 말해 달라고 함
            out.update(intent="notyet", args={"say": f"집 기기 예약은 분 단위로 해요. '1분 뒤에 {rest}'처럼 말씀해 주세요. 지금 하지는 않았어요."})
            return out
    at = at_time(t) if not re.search(r"(매일|매주|마다|평일|주말마다)", t) else None
    if at is not None:   # '거실 불 10시에 꺼줘': 그 시각에 한 번 (전에는 시각을 무시하고 바로 껐음)
        h = home_args(at[1])
        if h is not None and h.get("op") == "act" and not h.get("if_state"):
            out.update(intent="home", args={**h, "at_ts": int(at[0]), "command": at[1]})
            return out
    h = home_args(t)
    if h is not None:
        out.update(intent="home", args=h)
        return out
    ua = home_undo_args(t)
    if ua is not None:
        out.update(intent="home", args=ua)
        return out
    sy = system_args(t)
    if sy is not None:
        if sy.get("op") == "notyet":
            out.update(intent="notyet", args={"say": sy["say"]})
        else:
            out.update(intent="system", args=sy)
        return out
    m = re.match(r"^(메모장|노트패드|notepad|워드패드|워드|한글|엑셀)\s*(?:에|에다|에다가)\s*['\"“]?(.+?)['\"”]?\s*(?:이?라고\s*)?(?:써|쓰|입력|적어|쳐|타이핑)\S*$", t.strip(), re.I)
    if m:   # '메모장에 장보기 목록 적어줘': 열고(이미 열려 있으면 앞으로) 그 창에 씀
        out.update(intent="act", args={"op": "open_type", "target": m.group(1).strip(), "text": m.group(2).strip()})
        return out
    m = re.match(r"^(\S+(?:\s\S+)?)\s*(?:을|를)?\s*(?:열고|켜고|열어서|켜서)\s*['\"“]?(.+?)['\"”]?\s*(?:이?라고\s*)?(?:써|쓰|입력|적어)\S*$", t.strip())
    if m:   # '메모장 열고 안녕 써줘': 열고, 그 창이 앞에 오면 씀
        out.update(intent="act", args={"op": "open_type", "target": m.group(1).strip(), "text": m.group(2).strip()})
        return out
    m = re.match(r"^(유튜브|넷플릭스|치지직|트위치|멜론|스포티파이)\s*(좀\s*)?(틀어|켜)\s*(줘|주세요)?\s*$", t.strip())
    if m:
        out.update(intent="act", args={"op": "open_app", "target": m.group(1)})
        return out
    m = _OPEN.search(t)
    if m and re.search(r"(실행|띄워)", t[m.end(1):]) and re.search(r"(^(이|그|저|방금|아까)\s|코드|파일|명령|스크립트|업데이트|검사|매크로|배치|\.(py|bat|exe|ps1|cmd)\b)", m.group(1).strip()) \
            and m.group(1).strip() not in __import__("jarvis.parts.control", fromlist=["APP_ALIASES"]).APP_ALIASES:
        m = None   # '그 파일 실행해줘', '이 코드 실행해줘', '윈도우 업데이트 실행해줘'는 프로그램 이름이 아님
    if m and not _URL.search(t):
        out.update(intent="act", args={"op": "open_app", "target": re.sub(r"\s*(을|를|좀)$", "", m.group(1).strip())})   # '크롬 좀 열어' (전에는 '크롬 좀'을 찾음)
        return out
    m = _HOTKEY.search(t)
    if m:
        out.update(intent="act", args={"op": "hotkey", "key": m.group(1).lower()})
        return out
    hk = ko_hotkey(t)
    if hk:   # '컨트롤 c 눌러줘', 'ctrl z', 'f5 키 눌러' (전에는 못 알아들음)
        out.update(intent="act", args={"op": "hotkey", "key": hk})
        return out
    if re.fullmatch(r"(화면\s*|페이지\s*)?(스크롤\s*(을\s*)?(좀\s*)?(내려|올려)|(밑|아래)\s*(으로|로)\s*(좀\s*)?내려|위\s*(으로|로)\s*(좀\s*)?올려)\S*", t.strip()):
        out.update(intent="act", args={"op": "scroll", "amount": 5 if "올려" in t else -5})
        return out
    if re.fullmatch(r"(여기|거기|지금\s*위치)\s*(를|을)?\s*(좀\s*)?(클릭|눌러)\S*", t.strip().rstrip(".! ")):
        out.update(intent="act", args={"op": "click_here", "button": "left"})   # '여기 클릭' (전에는 대화): 마우스가 있는 곳 클릭
        return out
    m = re.search(r"(아래|밑|위)\s*(으로|로)?\s*(\d{1,2})\s*(번|칸)\s*(스크롤|내려|올려)", t)
    if m:   # '아래로 3번 스크롤': 휠 3칸
        n = int(m.group(3))
        out.update(intent="act", args={"op": "scroll", "amount": n if m.group(1) == "위" else -n})
        return out
    if re.search(r"(아래로|위로)\s*(좀\s*)?(많이\s*|조금\s*|살짝\s*)?(스크롤|내려|올려)", t):
        big = 15 if "많이" in t else (2 if re.search(r"(조금|살짝)", t) else 5)
        out.update(intent="act", args={"op": "scroll", "amount": -big if "아래" in t else big})
        return out
    m = re.fullmatch(r"(화면\s*|페이지\s*)?(조금만?|살짝|약간|많이|쭉|한참)\s*(더\s*)?(아래로\s*|위로\s*)?(내려|올려|스크롤)\S*", t.strip())
    if m:   # '조금만 내려줘', '많이 올려줘'
        n = 15 if m.group(2) in ("많이", "쭉", "한참") else 2
        up = "올려" in t or "위로" in t
        out.update(intent="act", args={"op": "scroll", "amount": n if up else -n})
        return out
    m = re.search(r"(오른쪽|왼쪽|옆)\s*(으로)?\s*(스크롤|밀어|넘겨)", t)
    if m and not re.search(r"(창|반으로|화면\s*반)", t):
        out.update(intent="act", args={"op": "hscroll", "amount": -5 if m.group(1) == "왼쪽" else 5})
        return out
    if re.fullmatch(r"(이|지금|현재|앞|맨\s*앞)?\s*창\s*(하나)?\s*(만)?\s*(캡처|캡쳐|스샷|스크린\s*샷)\s*(을|를)?\s*(좀\s*)?(해|떠|찍어)?\s*(줘|주세요)?\s*[.!]?\s*", t.strip()):
        out.update(intent="notyet", args={"say": "창 하나만 캡처하기는 아직 못 해요. '화면 캡처'는 화면 전체를 저장하고, '부분 캡처'는 캡처 도구를 열어 창이나 영역을 고를 수 있어요. 아무것도 저장하지 않았어요."})
        return out   # '이 창만 캡처' (전에는 그냥 대화)
    if t.startswith("화면에서") or "직접 해줘" in t or "대신 해줘" in t:
        out.update(intent="computer_task", args={"goal": t})
        return out
    if re.search(r"(코드|프로그램|스크립트)\s*(짜|만들어|작성)", t):
        out.update(intent="write_code", args={"goal": t})
        return out
    m = _CLICK.search(t)
    if m:
        out.update(intent="act", args={"op": "click", "number": int(m.group(1))})
        return out
    m = re.fullmatch(r"\s*['\"“‘]?(.+?)['\"”’]?\s*(?:(?:이?라고)\s*(?:쳐|타자\s*쳐|타이핑\s*해|써|적어|입력\s*해)|(?:이?라고\s*)?타이핑\s*해)\s*(?:줘|주세요|줄래)?\s*[.!]?\s*", t) \
        or re.fullmatch(r"\s*['\"“‘](.+?)['\"”’]\s*(?:써|적어|입력\s*해|쳐)\s*(?:줘|주세요|줄래)?\s*[.!]?\s*", t)   # '안녕하세요 라고 써줘', '"안녕" 써줘' (전에는 대화)
    if m:   # '안녕이라고 쳐줘', '안녕 타이핑해줘': 앞 창에 글 입력 (전에는 그냥 대화). '박수 쳐줘'처럼 '라고'가 없는 '쳐'는 그대로
        out.update(intent="act", args={"op": "type", "text": m.group(1).strip()})
        return out
    if t.startswith("입력해") or t.endswith("입력해줘") or (t.endswith("입력해") and len(t) > 4 and not re.search(r"(주소|비밀|비번|암호|번호|카드|계좌)", t)):
        out.update(intent="act", args={"op": "type", "text": t.replace("입력해줘", "").replace("입력해", "").strip(" :")})
        return out
    m = _URL.search(t)
    if m:
        task = _URL.sub("", t).strip(" .,")
        if re.search(r"(요약|번역|정리|설명)", task):
            out.update(intent="read_web", args={"url": m.group(0), "task": task})
        else:
            out.update(intent="read_web", args={"url": m.group(0)})
        return out
    if "화면" in t:
        out.update(intent="read_screen")
        return out
    if any(w in t for w in ("검색", "찾아봐", "찾아 봐", "찾아줘")) and not re.search(_NOT_WEB, t) and not re.search(r"(했지|했었지|했나|했어\s*\??$|했던)", t):
        q = re.sub(r"(검색\S*|찾아\s*\S*)", "", t).strip(" .,")
        q = re.sub(r"\s*(좀|을|를)$", "", re.sub(r"\s+", " ", q)).strip()
        if not q:
            out.update(intent="notyet", args={"say": "무엇을 검색할지 말씀해 주세요. 예: '강아지 사료 검색해줘', '네이버에서 날씨 검색해줘'"})   # 전에는 '검색해줘'를 검색
            return out
        out.update(intent="search_web", args={"query": q})
        return out
    # 질문('나 뭐 좋아해?')이나 '좋아하다'는 칭찬·불만이 아님 (배움 점수에 잘못 들어가지 않게)
    is_q = t.rstrip().endswith("?") or re.search(r"(뭐|뭘|누구|언제|어디|어떤|무슨|왜|몇|어때|인가|일까|나요$|니$)", t.rstrip())
    pos_t = re.sub(r"좋아(하|해|했|할)", "", t)
    fb = 1 if any(w in pos_t for w in _POS) else (-1 if any(w in t for w in _NEG) else 0)
    if fb and re.search(r"(기분|컨디션|몸|머리|하루|날씨|잠을|입맛|배가)", t) and not re.search(r"(너|니|자비스|답|대답|말투)", t):
        fb = 0   # '오늘 기분 별로야': 내 이야기이지 자비스 답 평가가 아님 (전에는 배움 점수를 깎았음)
    if fb and len(t) <= 20 and not is_q:
        out.update(intent="feedback", feedback=fb)
        return out
    mpk = re.fullmatch(r"(오늘\s*)?(차\s*|주차\s*)?(를|는)?\s*(.{1,20}?)\s*(에|에다)\s*(주차\s*)?(했어|해\s*놨어|했다|댔어|대\s*놨어|세웠어|세워\s*놨어)", t.strip().rstrip(".!~ "))
    if mpk and (mpk.group(2) or mpk.group(6) or re.search(r"(층|구역|주차장|열|번)", mpk.group(4))):
        out.update(intent="remember_offer", args={"text": f"주차: {mpk.group(4).strip()}", "subject": "주차"})   # '주차 3층 B구역에 했어': 기억할지 물음
        return out
    mput = re.fullmatch(r"(내\s*)?(열쇠|키|차\s*키|지갑|여권|카드|안경|이어폰|충전기|리모컨|우산|도장)\s*(를|을|는|은)?\s*(.{1,20}?)\s*(에|에다|안에|위에|밑에)\s*(뒀어|둬\s*놨어|놨어|놓았어|넣어\s*놨어|넣어\s*뒀어|넣었어|뒀다|놨다)", t.strip().rstrip(".!~ "))
    if mput:   # '열쇠 서랍에 뒀어': 기억할지 물음 (전에는 그냥 대화)
        out.update(intent="remember_offer", args={"text": f"{mput.group(2)}: {mput.group(4).strip()}{mput.group(5)}", "subject": mput.group(2)})
        return out
    fs = fact_statement(t)
    if fs is not None:   # '내 차는 소나타야': 기억할지 물음 (같은 주제 기억이 있으면 생각 부품이 '바꿀까요?'로 바꿈)
        out.update(intent="remember_offer", args={"text": fs[1], "subject": fs[0]})
    return out
