# 직접 빌드하기

## 준비물
- 원본 롬 (README의 해시와 일치): `Tactics Ogre - Let Us Cling Together (Japan) (Rev 2).sfc` 를 작업 폴더 상위에 둡니다.
- Python 3.12 이상, `pip install pillow numpy`
- 글꼴: `docs/FONT_CREDITS.md` 참고
- 번역 대본 `work/data/tr/*.txt` (저장소 미포함). `textdump.py` 로 추출한 대사·사전 번호와 같은 `번호:문장` 형식
- 검수용: snes9x libretro 코어(`tools/libretro/snes9x_libretro.dll`, 저장소 미포함)

## 순서
1. `tools/*` 를 `work/tools/` 에 복사합니다.
2. 원문 추출: `python tools/textdump.py` → 대사·사전 원문 목록
3. 번역 대본을 같은 번호로 작성
4. 빌드: `python tools/make.py out/ko.sfc`
   - `statfont` → `savefix` → `ctitle` → `vcond` → `xlabel` → `slabel` → `wmap` → `btnlabel` → `cmdlabel` 순서로 그림 글자 모듈을 적용합니다.
5. xdelta: `xdelta3 -e -0 -s 원본.sfc out/ko.sfc 패치.xdelta`

## 검수 도구
- `emu.py` — 창 없는 snes9x(libretro) 래퍼(입력·스크린샷·상태저장·WRAM/VRAM 접근), `play.py` — 키 시퀀스 재생
- `cpu65.py` — 65816 추적 실행기(DMA·쓰기 감시), `dis65.py` — 65816 역어셈블
- `lz.py` — 원본 압축 해제·글리프 표, `labels.py` — 라벨 그림 추출
