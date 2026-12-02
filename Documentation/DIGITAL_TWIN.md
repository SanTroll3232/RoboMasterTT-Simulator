# RoboMaster TT Digital Twin

Windows 데스크톱에서 DJI RoboMaster TT, 기존 Unity 시뮬레이터, 내장 데모를 같은 지도와 비행 제어 화면으로 사용합니다.

## 시작

1. Windows에 Git과 Tkinter가 포함된 Python 3.11~3.13을 설치한 뒤 루트의 `Setup-DigitalTwin.bat`을 실행합니다. 최초에는 GitHub 및 PyPI 접속이 필요합니다.
2. `Start-DigitalTwin.bat`을 엽니다. **데모**가 먼저 시작합니다. 지도에서 목표를 정하고 이륙, 이동, 정지, 귀환, 착륙을 시험할 수 있습니다.
3. **Unity**를 선택하면 로컬에 포함된 `UnityProject.exe`가 시작됩니다. 이미 실행한 Unity가 `127.0.0.1:9911`에서 대기 중이면 그 인스턴스를 사용합니다. Windows 앱 제어가 동봉 실행 파일을 차단하는 PC에서는 Unity Editor로 `UnityProject`를 열어 `Assets/Scenes/Main.unity`를 실행한 뒤 **Unity**를 선택합니다. 카메라 패널은 데모와 Unity에서 인쇄 지도 기반 합성 영상을 표시합니다.

## 실제 기체 연결

1. AprilTag 배치가 팀 설정과 일치하는 2.50 × 2.50 m 인쇄 지도를 깝니다. 기체를 정문 **HOME**에 놓고 지도의 위쪽(+Y)을 보게 한 상태에서 전원을 켭니다.
2. PC를 기체의 `TELLO-…` 또는 `RMTT-…` Wi-Fi에 연결합니다. 기존 TT 제어 프로그램이나 카메라 수신 프로그램은 종료하고, **실기 연결**을 선택합니다. TT SDK 명령·상태·영상은 UDP 8889·8890·11111을 사용합니다.
3. **실기 연결됨**, 배터리, 고도, 자세와 하단 영상의 수신 상태를 확인합니다. 이륙 후 위치 표시가 **카메라 위치**로 바뀌면 지도 목표 이동과 귀환을 사용할 수 있습니다. 위치가 잠시 사라지면 명령을 누적한 추정 위치를 표시합니다. **제자리 정지**, **착륙**과 별도 확인이 있는 **모터 정지**는 활성 비행에서 사용할 수 있습니다.
4. XIAO 카메라를 쓸 경우 바닥에 착지한 상태에서 **ESP32**를 선택해 MJPEG 주소(예: `http://192.168.0.50:81/stream`)를 입력합니다. 앱이 카메라 모듈을 다시 실행한 뒤 ESP32를 선택합니다. 실행 환경 변수 `TT_ESP32_URL`로 주소를 미리 지정할 수 있습니다.

명령 접수와 비행 완료는 별개 상태입니다. 하단 이벤트와 **비행 기록**에서 접수 결과와 실행 오류를 확인합니다. 영상 패널의 **확대**로 실시간 영상을 별도 창에 표시합니다. **사건 사진**은 참조 위치 인식 모듈이 사진 슬롯에서 감지해 중계한 이미지를 표시합니다. 실기 연결에서 앱 연결이 끊기면 중계 서버는 기존 설정에 따라 착륙을 시도합니다. 창을 닫거나 모드를 바꾸기 전에는 착륙을 확인하세요.

## 모델과 지도 축척

- 기체 외형의 가로·깊이·높이는 각각 **92.5 × 98 × 41 mm**입니다. DJI의 확장 키트 제외 사양을 기준으로 시각화 지오메트리를 구성했습니다. 지도 위 실제 기체 모델과 센서 고도는 같은 미터 좌표계에서 렌더링합니다. 찾기 쉽게 기체 둘레에 마커를 표시하며, 오른쪽 자세 패널에서는 같은 모델을 확대합니다. [DJI RoboMaster TT 사양](https://www.dji.com/robomaster-tt)
- **인쇄 지도**는 참조 저장소의 2500 × 2500 픽셀 원본입니다. [인쇄 지도 원본](https://github.com/tiswowo1234-max/drone-control-app/blob/a9a48e942e93641f42fdfdbd32552707fed3a68d/app/assets/map.png)
- **3D 트윈**은 기존 Unity의 KAIST OBJ 건물 형상을 인쇄 지도 좌표에 정합한 화면입니다. 건물 높이는 기존 메시의 값을 축소한 시각화이며, 바닥에 놓는 인쇄 지도의 실제 장애물을 나타내지는 않습니다. 평면 원점은 지도의 왼쪽 아래이며, 목표의 위·경도는 참조 설정에 있는 네 모서리에서 보간한 캠퍼스 지도 좌표입니다. TT의 GPS 측정값은 없습니다. [좌표와 정합 설정](https://github.com/tiswowo1234-max/drone-control-app/blob/a9a48e942e93641f42fdfdbd32552707fed3a68d/config/settings.toml)
- 지도 데이터 © OpenStreetMap contributors, ODbL. [OpenStreetMap 저작권](https://www.openstreetmap.org/copyright)

## 코드와 로그

- `DesktopTwin/relay.py`는 참조 서버의 명령·안전·지도 API를 사용하고 자세·거리 등 센서 값을 데스크톱 상태 스트림에 추가합니다. `DesktopTwin/camera.py`는 기존 AprilTag / ESP32 위치 인식 프로그램을 시작합니다. 두 프로세스는 같은 PC에서 통신하며 웹소켓과 사진 API는 임의 포트의 IPv4 루프백에 바인딩합니다.
- 참조 브랜치는 `DesktopTwin/reference`에 커밋 `a9a48e942e93641f42fdfdbd32552707fed3a68d`로 고정합니다. 데스크톱 작업 코드는 상위 프로젝트에 있고, 참조 체크아웃의 Git push 주소는 비활성화합니다. UGV는 현재 앱의 제어 범위에 포함되지 않습니다. [참조 브랜치](https://github.com/tiswowo1234-max/drone-control-app/tree/feat/ugv-car-control)
- 앱 모드별 최근 중계·카메라·Unity 로그는 `DesktopTwin/logs`에서 확인할 수 있습니다.
