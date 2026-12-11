# 서울행 · 증강 윷놀이 시제품

실제 접속: https://subway-yut.43-200-27-67.sslip.io/

2026-12-10 기존 AWS Lightsail 서버에 독립 배포. 기반 커밋은 `594bcf2a5a2a3eaac7716e85e10f0d64a36a3a0b`이며 정식 QuickPlay와 통합하지 않았다.

## 시작

혼자 검증하려면 닉네임과 출발·도착역을 고른 뒤 **AI와 1대1 시작**을 누른다. 즉시 2인 경기로 시작하며 증강을 고른 뒤 자기 턴에 윷을 던진다. AI도 같은 규칙/확률로 증강·던지기·이동을 선택한다. 기본 상대는 완주·잡기·목적지까지 거리를 평가하며 외부 AI API를 사용하지 않는다. AI 연습방에는 다른 사람이 들어올 수 없다. 한 판 종료 후 나가기→AI와 1대1 시작으로 다시 한다.

친구와 하려면:

1. 닉네임과 출발·도착역을 선택하고 새 방을 만든다. 두 역의 최단거리는 4~20역이어야 한다.
2. 초대 링크를 친구에게 전달한다. 친구는 별도 모바일 브라우저에서 닉네임 입력 후 입장한다.
3. 방장이 경기 시작을 누르고, 각자 증강 3개 중 하나를 선택한다.
4. 자기 턴에 윷을 던지고 말과 이동할 역을 고른다. 내 말 두 개가 목적지에 도착하면 승리한다.

2~4인 지원. 초기 및 3·6·9라운드 증강 선택. 윷·모·잡기는 추가 턴. 출발역 이외에서 같은 역의 내 말은 업힌다. 환승은 표시된 노선 연결을 따라 이동한다. 목적지는 이동 도중 도달해도 완주한다. 30라운드 이후 무승부다.

## 지도 확대·축소 추가

지도 위 ＋ / − 버튼으로 1~4배 확대·축소하고 전체 보기로 되돌린다. 확대 상태에서는 모바일 터치 스크롤, PC 마우스 왼쪽 버튼을 누른 채 잡아끌기를 지원한다. 5px 이상 이동한 드래그는 역 선택으로 처리하지 않는다. 핀치 확대는 포함하지 않았다. 공개 HTTPS의 모바일 화면과 PC 실제 마우스 입력 자동화로 확대·스크롤·드래그·일반 역 클릭을 확인했다. 이전 서버 파일은 `/opt/subway-yut/server.before-zoom.py`에 보관했다. 완전 제거 시 이 백업도 삭제한 후 디렉터리를 제거한다.

## 검증 및 수정

- 무임승차로 이동한 승객이 운반자에게 곧바로 잡히는 오류 수정.
- 급행의 같은 턴 반복 보너스를 막아 '매 턴 첫 윷·모' 설명과 일치시킴.
- `augment`의 잘못된 숫자 형식이 실패 응답 후 상태를 바꾸는 오류 수정. 정수 검증을 상태 변경 전에 수행.
- 옛 역명 뚝섬유원지를 자양으로 갱신. [철도산업정보센터 역코드 자료](https://data.kric.go.kr/rips/M_04_01/detail.do?id=391).
- 외부 직접 노출 대신 기본 127.0.0.1 바인딩, 요청 제한·서버 오류 안내 보완.
- 독립 검토에서 증강 입력 오류를 실제 재현했고 수정 후 상태 불변 검사 통과.

| 검사 | 실제 결과 |
|---|---|
| 기존 저장소 typecheck / lint / test | 통과 / 통과 / 58개 통과 |
| Python 규칙 | Windows Python 3.14, 16개 통과 |
| 규칙 + 실제 HTTP | AWS Python 3.12, 18개 통과 |
| 증강 12종 | 이동 가산·재도전·방어·복수·잡기 보상·동승·일회 보너스·업기·방문 보너스 검사 |
| 권한·잘못된 이동·중복 | 상대 턴·잘못된 토큰·이동 거부, 동시 동일 버전 요청은 한 번만 성공 |
| 외부 HTTPS 모바일 브라우저 2개 | 390×844 / 360×800, 터치 탭으로 두 경기 완료(42회 및 최종본 27회 조작), 양쪽 승리 결과 동일 |
| 초대·상태 동기화·복귀 | 초대 코드 자동 입력, 3택1, 새로고침, 오프라인 후 온라인·재로드 복귀 통과 |
| 화면 | 가로 페이지 넘침 없음, 실제 화면 이미지 확인, 브라우저 JS 오류 없음 |
| 운영 | 시제품 단독 재시작 후 HTTPS 정상, systemd enable 확인, 인증서 자동 갱신 타이머 활성 |

Windows의 로컬 HTTP는 리스닝 중에도 클라이언트 접속 시간 초과로 완료하지 못했다. 서버 HTTP 검증은 AWS 임시 디렉터리에서 실행했고, 브라우저 검증은 Windows에서 공개 HTTPS로 실행했다. 모의 API 응답으로 대전한 것이 아니다.

미검증: 실제 휴대폰 두 대의 터치·지도 스와이프·앱 내 브라우저, 장시간·다수 동시접속, LTE/5G 품질, AWS CPU 버스트 잔량, 서버 전체 재부팅. 기존 운영 서비스를 보호하기 위해 서버를 재부팅하지 않았다. 모든 역의 최신 공식 연결 데이터와의 전수 대조는 하지 않았다.

## 한계

- 서울 지하철 전체가 아니라 실제 인접 구간 일부로 구성한 게임판이다. 도심·한강·강남 및 역의 상대적 위치를 반영한 자체 구간도이며 정확한 축척 지도는 아니다. 교차 선 자체는 환승을 뜻하지 않는다. 기존 연결 관계와 게임 규칙은 유지했다.
- 목적지를 선택하면 서버가 해당 목적지의 한 경로를 사용한다. 같은 목적지로 가는 복수 경로를 따로 고르는 UI는 없다.
- DB 없이 메모리에 방을 저장한다. 시제품 프로세스 재시작 시 방 소멸, 마지막 유효 게임 변경 후 약 2시간에 방 만료.
- 같은 브라우저에서는 새로고침·연결 끊김·탭 종료 후 초대 링크나 첫 화면으로 재접속해 복귀한다. 참여자 토큰을 localStorage에 보관하고 서버가 검증하며, 초대 URL에는 넣지 않는다. 서버에서 방 만료를 확인하거나 '나가기'를 누르면 해당 복귀 정보를 지운다. 방은 마지막 유효 게임 변경 후 2시간에 만료하며, 로컬에 기록된 옛 만료 시각만으로 토큰을 버리지 않는다. 다른 브라우저·기기, 브라우저 데이터 삭제, 서버 재시작 후 복귀는 지원하지 않는다. 카톡 인앱에서는 입장 전에 Chrome/Safari로 열도록 안내한다.
- 실시간 1초 주기 조회 방식이며 로그인·매칭·영구 전적·나간 사람 제거·정식 QuickPlay 연동은 없다.
- 재미·게임 밸런스 승인은 실제 친구 대전으로 확인해야 한다.

## 배포 및 자원

- 기존 서버 `43.200.27.67`, `/opt/subway-yut/server.py`, `127.0.0.1:8012`.
- `subway-yut.service`: 임시 시스템 사용자, 읽기 전용 파일 시스템, 메모리 상한 96MiB, CPUQuota 25%, 최대 태스크 32.
- Nginx 전용 파일 `/etc/nginx/sites-available/subway-yut`와 sites-enabled 심볼릭 링크. 기존 서비스 설정 파일·DB·인증 변경 없음.
- 무료 sslip.io 방식과 기존 Certbot 재사용. 신규 인스턴스·유료 서비스·도메인 구매 없음. 기존 AWS 기본료는 유지되며 실제 청구서/전송량 초과 여부는 조회하지 않음.
- 메모리 전체 909MiB. 배포 전 사용 519/가용 389MiB → 최종 사용 499/가용 410MiB. 캐시·기존 프로세스 변동이 포함되므로 감소를 시제품 효과로 해석하지 않는다. 시제품 MemoryCurrent 11,026,432바이트(약 10.5MiB).
- 전후 `vmstat 1 3` 짧은 표본에서 CPU 유휴율 100%. 지속 부하 측정이 아니다.
- 커리어노트·클래스브릿지·모의면접 루트 HTTP 200, 기존 PID 각각 77486/77487/77458 유지, NRestarts 0. 기존 앱의 로그인·저장 흐름은 재실행하지 않음.
- 배포 파일 SHA256: `371fe34d6086f42113554206478ca0c43ea5e0cc0c642d7b664a6df288eb3361` (로컬·원격 일치).
- 최초 Nginx 재읽기 직후 TLS 검사에서 이전 인증서 응답으로 자동 복구가 실행됨. 발급 인증서와 설정 일치를 확인한 후 재적용했고 HTTPS 정상. 설치 스크립트에 새 워커 준비를 기다리는 제한된 재시도 추가.

## 재현

```sh
python -B -m unittest discover -s prototypes/subway_yut -v
HOST=127.0.0.1 PORT=8765 python prototypes/subway_yut/server.py
# 기존 저장소 Playwright 사용. CHROME_PATH에는 설치된 Chromium 경로 지정 가능.
node prototypes/subway_yut/browser-check.mjs https://subway-yut.43-200-27-67.sslip.io
```

브라우저 검사는 테스트 방을 생성하고 실제 게임을 진행한다. 운영 주소에서 대량 반복하지 않는다. 증강·윷 결과는 무작위다. `test-results/subway-yut/`에 화면 이미지를 남긴다.

## 중지·복구·제거 (AWS SSH에서 실행)

시제품만 중지(진행 중 방 소멸):

```sh
sudo systemctl disable --now subway-yut.service
```

다시 시작:

```sh
sudo systemctl enable --now subway-yut.service
```

외부 연결 제거는 아래의 정확한 시제품 대상만 사용한다. 기존 Nginx 서비스는 종료하지 않는다.

```sh
sudo unlink /etc/nginx/sites-enabled/subway-yut
sudo nginx -t && sudo systemctl reload nginx
sudo systemctl disable --now subway-yut.service
```

완전 제거는 위 연결 해제 후 수행한다. 시제품 코드·테스트 파일과 인증서를 제거하며 기존 서비스·DB는 대상이 아니다. 재배포 시 이 저장소에서 복구할 수 있다.

```sh
sudo rm /etc/nginx/sites-available/subway-yut /etc/systemd/system/subway-yut.service
sudo systemctl daemon-reload
sudo certbot delete --cert-name subway-yut.43-200-27-67.sslip.io
sudo rm /opt/subway-yut/server.py
sudo rmdir /opt/subway-yut
# 임시 검증 자료는 /home/ubuntu/subway-yut-review 및 /home/ubuntu/subway-yut-tests.log.
# 내용 확인 후 필요하면 별도로 삭제한다.
```

새 호스트에 `deploy/install.sh`를 그대로 실행하지 않는다. 서버 주소·경로·포트·기존 상태를 먼저 확인해야 한다. 이 스크립트는 대상이 이미 존재하면 중단하는 최초 설치용이며, 재설치는 운영 상태를 보고 판단한다.

## 2026-12-12 지도·복귀 배포 기록

- 변경 파일: server.py, 핵심 검증 recovery-check.mjs. 기존 게임 로직/연결 데이터 유지.
- 지도 사실 참고: [서울시 노선도](https://english.seoul.go.kr/wp-content/uploads/2025/09/route-map.pdf), [서울교통공사 노선도 자료 안내](https://www.data.go.kr/data/15120713/fileData.do?recommendDataYn=Y). 공식 이미지 파일을 수정하거나 배포하지 않고 자체 SVG를 작성했다. 현재 전체 노선 데이터 전수 대조는 범위 밖이다.
- typecheck/lint 및 58개 기존 검사 통과. Python 규칙/HTTP 18개 통과. 최초 제한 환경의 로컬 연결 EACCES는 정상 실행 권한으로 재검사해 통과.
- 배포 전 후보 HTML+기존 AWS API, 배포 후 실제 HTTPS에서 각각 2인 입장·증강·이동·모바일 확대·닫은 탭 복귀·낡은 로컬 만료 시각·오프라인 복귀·새로고침·잘못된 토큰 거부·나가기 검사 통과. 재현: `CHROME_PATH=... node prototypes/subway_yut/recovery-check.mjs https://subway-yut.43-200-27-67.sslip.io`. 화면은 test-results/subway-yut/map-mobile.png.
- 실기기 Chrome/Safari/카카오톡 전환, 재미, 전체 한 판은 이번 변경에서 재검증하지 않았다.
- 배포 직전 전체 메모리 사용 528/가용380MiB → 배포 후 사용533/가용376MiB, 전체909MiB. 시제품 약10.4MiB. 짧은 CPU 표본 유휴98~100% →100%, 장기 부하 자료 아님.
- 기존 3개 앱 PID 77486/77487/77458 유지, HTTPS 모두200. Nginx/DB/인증 수정 없음, 추가 유료 자원 없음.
- 이번 서버 파일 SHA256: `123af5b06218440ec081eeadb3ff9343e64bbb8c3c02eaba588f46ddcbdfad91` (로컬/원격 일치). 위 이전 배포 수치는 당시 기록이다.
- 복구: `sudo cp /opt/subway-yut/server.before-map-recovery.py /opt/subway-yut/server.py` 후 `sudo systemctl restart subway-yut`. 재시작 시 RAM 방 초기화. 완전 제거 시 이 백업 파일도 확인 후 함께 제거해야 한다.

## 2026-12-12 후속: 표준 노선도 형태

- 기본 화면을 수평·수직·45도 연결, 얇은 노선과 작은 역 표시로 변경했다. 정확한 지리 축척보다 가독성을 우선한다. 회색 점선은 미포함 2호선 서쪽 구간의 형태 안내이며 클릭/이동 불가다. 전체 수도권 노선 확장은 아니다.
- 이전 지리형 지도는 `archive/geographic-map.html`에 보존하고 미사용 상태와 복원 참고 위치를 주석/README에 기록했다.
- 69개 게임 역 좌표 누락 없음. 독립 검토에서 HTML 외 Python 구문이 이전과 같음을 확인. 필수 typecheck/lint/test 58개, 시제품 18개 통과.
- 실제 AWS HTTPS 두 모바일 크기 브라우저로 지도 역 직접 터치 이동, 확대/전체 보기, 탭 종료 및 오프라인 복귀 확인. 실휴대폰 조작감과 전체 경기 재검증은 미실시.
- 배포 전 사용516/가용392MiB → 배포 후 사용507/가용402MiB, CPU 짧은 표본 유휴100%, 시제품 약10.4MiB. 다른 서비스 PID 동일, HTTPS 모두200. Nginx/DB 변경 및 신규 비용 자원 없음.
- 최신 배포 SHA256: `278d3353d45c9858470df79b1e21c5659ec582b297440bcca4c8c35ca4ff0f05`.
- 직전 지리형 화면 배포본으로 복구: `sudo cp /opt/subway-yut/server.before-schematic.py /opt/subway-yut/server.py` 후 `sudo systemctl restart subway-yut`. 재시작 시 방 초기화. 완전 제거 시 백업 파일도 함께 확인한다.

## 2026-12-12 AI 1대1·PC 드래그 배포

- `create`의 `mode: ai`는 사람+AI 2명으로 즉시 시작한다. 기본값 `friends`는 기존 친구 대전과 같다. AI는 기존 action 검증으로만 행동하며 봇 토큰을 클라이언트에 노출하지 않는다. AI 방의 join 및 외부 봇 조작을 거부한다.
- 인증된 state 조회 시 AI가 0.8초 이상 간격으로 한 행동만 처리한다. 잠금 안에서 실행해 동시 조회가 중복 턴을 만들지 않는다. 사람의 증강 선택을 기다리고, 보고 있는 사람이 없으면 멈췄다가 복귀 시 재개한다. 기다리는 상태는 화면에 표시한다.
- 완주, 잡기, 목적지 거리 기반 기본 상대이며 학습 모델/외부 API가 아니다. 난이도 조절·최적 전략·재미는 검증되지 않았다. 기존 12종/추가 턴/업기/승리/30라운드 규칙 유지.
- 마우스 좌클릭 5px 이상 드래그와 역 클릭을 분리. 포인터가 지도 밖에서 놓여도 종료 처리. 터치는 기존 브라우저 스크롤을 사용한다.
- typecheck/lint, 기존 58개 및 Python 23개 통과. 독립 검토에서 동시 조회 32건당 1행동 및 JSON `_bot` 조작 거부 확인.
- `CHROME_PATH=... node prototypes/subway_yut/ai-check.mjs [URL]`: 로컬과 배포 HTTPS에서 AI 한 판 종료(각 AI 승리), 지도 밖까지 드래그 후 말 위치 불변, 이후 역 클릭 이동, 탭 종료 복귀 통과. 배포 HTTPS의 기존 recovery-check도 통과. 실제 휴대폰·다른 PC 브라우저 사용성과 난이도는 미검증.
- 전후 메모리 사용516/가용392MiB → 사용512/가용396MiB. 시제품 약10.7MiB. CPU 유휴 짧은 표본99~100% →100%. 기존 서비스 PID 77486/77487/77458 유지 및 HTTPS 200, Nginx/DB/인증 변경 없음, 신규 유료 자원 없음.
- 배포 SHA256: `61056a6514d38fe6c26d798b4a4362761ac2b73472e0e9af53f1db84ddd55f16` (로컬/원격 일치).
- 복구: `sudo cp /opt/subway-yut/server.before-ai-drag.py /opt/subway-yut/server.py` 후 `sudo systemctl restart subway-yut`. 재시작 시 방 초기화. 완전 제거 시 백업도 확인한다.
