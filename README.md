# 택틱스 오우거 (SFC) 비공식 한글패치

슈퍼 패미컴 일본판 **タクティクスオウガ (Tactics Ogre: Let Us Cling Together)** (Rev 2) 비공식 한국어 패치입니다. 이 저장소에는 제작 도구와 기술 문서만 있고, 패치 파일(xdelta)은 [Releases](../../releases)에서 받을 수 있습니다. 게임 원본·일본어 원문·번역 대본은 포함하지 않습니다.

![타이틀](docs/images/01_title.png)

## 게임 소개

『택틱스 오우거』는 퀘스트가 1995년에 슈퍼 패미컴으로 낸 시뮬레이션 RPG로, 「오우거 배틀 사가」의 7번째 이야기에 해당합니다. 마츠노 야스미가 각본과 감독을 맡았습니다. 무대는 민족 분쟁으로 갈라진 발레리아 섬입니다. 월스타인 사람인 소년 데님이 누나 카츄아, 친구 바이스와 함께 해방 전쟁에 뛰어듭니다. 쿼터뷰 전장에서 유닛마다 돌아오는 차례(WT)에 따라 움직이고, 높낮이와 방향, 날씨, 원소가 싸움을 좌우합니다. 선택에 따라 이야기와 결말이 달라집니다.

## 적용 방법
1. 아래 해시와 일치하는 **원본 롬** 을 준비합니다. (헤더 없는 3MB `.sfc`)
   - PowerShell: `Get-FileHash -Algorithm MD5 -LiteralPath '.\Tactics Ogre - Let Us Cling Together (Japan) (Rev 2).sfc'`
2. xdeltaUI 같은 도구로 xdelta를 적용합니다. (Patch = xdelta, Source File = 원본 롬, Output File = 새 파일명)
   - 명령줄:
     ```
     xdelta3 -d -s "Tactics Ogre - Let Us Cling Together (Japan) (Rev 2).sfc" TacticsOgre_KO_v1.6.xdelta "Tactics Ogre - Let Us Cling Together (Korean).sfc"
     ```
3. 만들어진 `.sfc` 를 에뮬레이터(Snes9x, bsnes, Mesen 등)에서 실행합니다. (롬이 4MB로 늘어납니다.)

| 항목 | 값 |
| --- | --- |
| 원본 롬 크기 | 3,145,728 바이트 |
| 원본 롬 MD5 | `e60fef5d311e06ab16a127f1c7718958` |
| 원본 롬 SHA-1 | `93e975f1e59004ba3da5646c57a721e8ff34b3a0` |
| xdelta 크기 | 359,674 바이트 |
| xdelta SHA-256 | `d289afd592b375cd110a3965b6a5e009ed067f5a74aad097c5c760aa5bda7015` |
| 결과 롬 크기 | 4,194,304 바이트 |
| 결과 롬 MD5 | `947d263d3cbb7d19ccadd39c4073bc7f` |
| 결과 롬 SHA-256 | `767222f265c2a62b7fe59ebc4a583412f75bf4e2d999adb3e879ee716271bdb8` |

## 주의
- 원본에서 만든 **상태저장(세이브 스테이트)** 과 원본 세이브 파일(.srm)은 쓰지 마세요. 글자 코드가 달라 이름이 깨집니다. 새로 시작하세요.
- 이전 버전(v1.1~v1.5)의 **세이브 파일(.srm)** 은 v1.6에서 그대로 이어서 쓸 수 있고, `•`로 깨져 저장된 캐릭터·기사단 이름도 불러올 때 복구됩니다. 상태저장은 이미 깨진 글자까지 저장되어 있으므로, 게임 안에서 저장한 뒤 불러오는 편이 안전합니다.
- xdelta는 압축하지 않은 형식입니다.

## 한글화 내용
- 본편 대사·이벤트·튜토리얼·워렌 리포트·도움말 등 **문장 5,607개 전체** 직접 번역 (기계 번역 사용하지 않음)
- 유닛·클래스·아이템·마법·특수 기술·지명 등 **단어 2,509개**
- 한글 1,177자 글꼴 (갈무리11 Condensed 원래 크기, 단색 글자 + 그림자)
- 이름 입력판 한글화, 세이브 데이터에 한글 이름 저장
- 그림 글자: 전투 커맨드 라벨 26개, 「승리 조건」, 장(章) 제목 7개, 월드맵 지명 36개와 날짜, 상태 패널 「X:커맨드」, 편성·출격·장비 화면의 버튼 안내와 장비 부위

## 그대로 둔 것
- 타이틀 로고와 타이틀 메뉴(NEW GAME 등), 스태프 롤, 원래 영어인 그래픽(FIGHT IT OUT, WAR FUNDS, LEADER, STEP, TIME 등)
- 월드맵 배경 지도에 그려진 영문 지명

## 알려진 문제
- 이미 이름이 깨진 채 만들어진 상태저장을 불러오면 그 화면의 글자는 깨진 채로 보입니다. 게임 안에서 저장하고 다시 불러오면 이름이 복구됩니다.
- 글자 깨짐이나 잘림이 보이면 Issues에 알려 주세요.

## 검증 범위
에뮬레이터에서 오프닝·이름 입력·생일·신탁 질문, 튜토리얼 레슨 1~10, 1·2장 초반 전투, 월드맵 이동, 저장·불러오기, 편성·상태 화면, 워렌 리포트, 옵션을 확인했습니다. v1.2에서는 이슈로 제보받은 장면들과 상점, 출격 화면도 확인했습니다. v1.3에서는 클래스 체인지 화면, 상점 하위 메뉴(구입·매각·동지 모집), 전투 커맨드 창을 확인했고, 고친 문장은 검사 도구로 줄 길이와 쪽 구조를 모두 확인했습니다(화면으로는 일부만). 후반 장과 엔딩은 직접 확인하지 못했습니다. 문제를 발견하면 Issues에 알려 주세요.

## 스크린샷
| | |
| --- | --- |
| ![튜토리얼](docs/images/02_tutorial.png) | ![전투](docs/images/03_battle.png) |
| ![전투 명령](docs/images/04_command.png) | ![월드맵](docs/images/05_worldmap.png) |
| ![편성](docs/images/06_formation.png) | ![상태](docs/images/07_status.png) |
| ![워렌 리포트](docs/images/08_warren.png) | ![세이브](docs/images/09_save.png) |

## 문서
- [CHANGELOG.md](CHANGELOG.md) — 변경 기록
- [docs/TECHNICAL.md](docs/TECHNICAL.md) — 구조와 한글화 방법
- [docs/BUILD.md](docs/BUILD.md) — 직접 빌드하는 방법
- [docs/FONT_CREDITS.md](docs/FONT_CREDITS.md) — 글꼴
- [RIGHTS.md](RIGHTS.md) — 권리 및 외부 자료
