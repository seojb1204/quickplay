# 이전 지리형 지도 보관

`geographic-map.html`은 표준 노선도 전환 직전 화면을 그대로 보존한 참고 자료다. 좌표·라벨·한강·그리기 코드를 포함한다. 현재 서버가 제공하거나 실행하는 파일이 아니다.

향후 지리형 모드를 만들 때 이 파일의 좌표와 draw 함수를 참고한다. 인증/복귀/게임 UI는 중복된 과거 사본이므로 현재 server.py를 기준으로 사용한다. 현재 지도는 server.py의 coords, labelOffsets, transitPoints, draw에서 관리한다.
