# RoboMaster TT Simulator (Unity 6.3 LTS + Python)

## Windows 디지털 트윈 실행

**[Start-DigitalTwin.bat](Start-DigitalTwin.bat)**을 열면 RoboMaster TT 데스크톱 앱이 데모 모드에서 시작합니다. 처음 설치하는 PC에서는 **[Setup-DigitalTwin.bat](Setup-DigitalTwin.bat)**을 먼저 실행하세요.

앱에서 **Unity**를 선택하면 기존 3D 시뮬레이터와 연결됩니다. **실기 연결**에서는 TT의 상태와 하단 카메라 영상을 수신하고, 인쇄 지도 기준으로 비행 위치를 보여줍니다. 명령을 보내려면 앱의 비행 제어 버튼을 사용하세요. [실기 연결, 좌표계 및 테스트 안내](Documentation/DIGITAL_TWIN.md)

## 기존 Unity 시뮬레이터

이 프로젝트는 **RoboMaster TT / Tello Talent**를 위한 Unity 3D 시뮬레이터 + **DJITelloPy 호환 Python 드라이버**입니다.
기존 사용자 Python 스크립트의 `from djitellopy import Tello`를 그대로 사용할 수 있게 설계했습니다.

> **개발 및 테스트 상태:** Python API/가상 TCP/영상 패킷/기본 영상 처리 **11개 자동 테스트 통과**. Unity Editor 실행 및 C# 컴파일은 제작 환경에 Unity가 설치되어 있지 않아 **실제 검증되지 않았습니다.** 실제 하드웨어용 비행/센서 정확도 역시 측정·보정 전입니다.

## 1. 설치 요건

- **Unity Hub + Unity 6.3 LTS, 권장 6000.3.28f1 이상 같은 지원 라인의 보안 패치 버전**
- **Windows 11**
- Unity 프로젝트는 **URP 17.3.0** 패키지를 사용합니다. 초기 실행 때 패키지를 내려받아야 하므로 인터넷이 필요할 수 있습니다.
- Python **3.11 권장**, 3.12도 사용 가능
- Python용 OpenCV, NumPy (`Python/requirements-sim.txt`)
- 실제 비행 시 별도로 설치할 DJITelloPy (`Python/requirements-real.txt`)

## 2. Unity 프로젝트 열기 (중요)

1. 다운로드 ZIP을 해제합니다.
2. Unity Hub에서 **Add project from disk**를 선택하고 `RoboMasterTT-Simulator/UnityProject` 폴더를 선택합니다. **최상위 폴더가 아니라 UnityProject 폴더**입니다.
3. Unity 6.3 LTS를 선택해 엽니다. URP 패키지 임포트와 스크립트 컴파일이 끝나야 합니다.
4. **첫 로드 직후 편집기 스크립트가 장면과 프리팹을 자동 생성합니다.** 실제 `.unity`/`.prefab`/`.mat`/URP `.asset` 파일은 이 단계에서 생성됩니다. 프로젝트 ZIP에는 해당 에셋을 생성하는 **C# 에디터 생성기**가 포함됩니다.
5. 자동 생성이 되지 않았다면 Unity 상단 메뉴 **Tools → RoboMaster TT → Rebuild All Scenes and Prefabs**를 누릅니다. 이미 생성된 장면·프리팹에 사용자가 가한 변경은 재생성 시 덮어쓰기 되므로, 확인 대화상자를 읽고 진행하세요.
6. **Assets/Scenes/Main.unity** 장면을 열고 **Play(▶)**를 누릅니다. Unity의 화면 왼쪽 위에는 상태/명령 콘솔, 오른쪽에는 두 카메라 화면이 표시됩니다.
7. 메인 뷰는 **마우스 우클릭 드래그**로 회전하고 **휠**로 줌합니다. 구버전 입력 API가 비활성화됐다는 오류가 나면 **Project Settings → Player → Active Input Handling → Both**로 바꾸세요.

생성되는 편집 가능한 에셋:

- `Assets/Scenes/Main.unity`
- `Assets/Scenes/TestRoom.unity`
- `Assets/Scenes/ObstacleRoom.unity`
- `Assets/Prefabs/RoboMasterTT.prefab`
- `Assets/Prefabs/Obstacle.prefab`
- `Assets/Prefabs/TrackingTarget.prefab`
- `Assets/Materials/*.mat`, `Assets/ScriptableObjects/TTFlightProfile.asset`

> 위 파일은 Unity 에디터에서 생성되기 때문에 **ZIP 내부에 처음부터 들어 있지는 않습니다.** C# 소스, 생성 도구, 설정은 ZIP에 있습니다. 자동 생성이 실패하면 Unity Console에 표시되는 오류를 먼저 확인하세요.

## 3. Python 설치 및 실행 (Windows PowerShell)

```powershell
cd RoboMasterTT-Simulator\Python
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-sim.txt
```

PowerShell에서 스크립트 실행 정책으로 Activate.ps1을 실행하지 못한다면 다음처럼 `.venv\Scripts\python.exe`를 직접 사용하면 됩니다.

**Unity의 Play 버튼을 먼저 누른 뒤** Python에서 실행하세요.

```powershell
.\run_sim.bat
.\run_sim.bat examples\camera_test.py
.\run_sim.bat examples\object_tracking.py
.\run_sim.bat examples\waypoint_flight.py
.\run_sim.bat examples\height_pid.py
.\run_sim.bat examples\bottom_color_detection.py
```

또는 `python`을 직접 사용할 경우 아래처럼 올바른 `PYTHONPATH`를 설정합니다.

```powershell
$env:PYTHONPATH = "$PWD\simulated;$PWD\common;$PWD"
python .\examples\basic_flight.py
```

실행 흐름: Unity ↔ 로컬 TCP 제어, Unity → JPEG TCP 영상 (카메라별 독립 포트). Unity가 실행 중이지 않으면 Python에서 연결 오류가 발생합니다.

## 4. 실제 RoboMaster TT에서 실행

```powershell
# 드론 연결 시, Unity용 Fake djitellopy 경로가 들어 있지 않은 별도 환경 사용 권장
python -m pip install -r requirements-real.txt
.\run_real.bat examples\basic_flight.py
```

실기 비행 전 확인: Wi-Fi 연결, 충분한 공간, 추락 위험, 프로펠러 및 사람과의 거리, 비상 정지 절차. `run_real.bat`는 `simulated/` 경로를 추가하지 않으므로 설치된 실제 `djitellopy`를 읽습니다.

**참고:** 기본 Tello 카메라는 `tello.get_frame_read().frame`으로 사용하고, 추가 하단 카메라는 `tt_extra_camera.TTBottomCamera`라는 **별도 인터페이스**를 사용합니다. 실제 하단 카메라는 연결 방식이 결정되지 않았으므로, 현재 실제 환경에서는 OpenCV `VideoCapture(camera_source)` 장치(USB 카메라/스트림 등)에 대한 어댑터입니다. RoboMaster TT가 별도 부착 카메라를 자동으로 전송하지는 않습니다.

## 5. 시뮬레이션 기능

### 기본 비행/물리
- 이륙, 착륙, 전후/좌우/상하, 회전, `go_xyz_speed`, 연속 RC 제어
- Rigidbody 가속도·감속·관성·충돌·중력, 호버링 제어, 응답 시간 파라미터
- 이착륙 중 재명령 오류, 비상 모터 정지 후 낙하, 충돌/명령 실패 기록
- **모터별 정밀 유체역학 모델은 구현하지 않습니다.** 실제 TT와 제어 오차는 다를 수 있습니다.

### 카메라/센서
- 전방 카메라 기본 1280×720 30fps, **독립 추가 하단 카메라** 기본 640×480 30fps
- OpenCV `numpy.ndarray` (BGR) 기반 영상 처리
- 전방 FPS 및 해상도 설정 지원, 두 카메라 Inspector에서 FOV/장착 위치 설정 가능
- 높이/ToF 레이캐스트, 속도·가속도·자세, 배터리와 온도 등 시뮬레이션 정보
- **내장 하방 VPS와 추가 카메라는 다른 장치**입니다. 내장 VPS 영상과 Mission Pad 영상 인식은 구현 대상이 아닙니다.

### 자율 비행
- 전방 영상에서 빨간 물체의 HSV 마스크·윤곽선 검출
- 영상 중심점·크기 기반 PID 객체 추적
- 상대 명령/추정 좌표로 웨이포인트 경유
- SDK 높이 값 기반 PID 고도 제어
- 위치 오차를 장기적으로 줄이려면 추가적인 **카메라 기반 실제 위치 추정**이 필요합니다. 제공된 웨이포인트 데모는 상대 이동 명령을 이용한 dead reckoning으로, 진짜 위치 피드백 PID가 아닙니다.

### UI/로깅
- 실내 테스트룸, 장애물 테스트룸, 자유 추적 카메라, 전후방 FPV 화면
- 드론 위치·속도·배터리·높이 UI, 비행 궤적 표시, Pause/Resume/Reset, 로컬 명령 콘솔
- 수신 명령, 완료 결과, 충돌 이벤트 CSV 로그: Unity `Application.persistentDataPath/TT_SimulatorLogs` 아래

## 6. 네트워크 프로토콜

| 포트 | 내용 | 형식 |
|---|---|---|
| `127.0.0.1:9911` | 명령, 응답, 상태 | UTF-8 한 줄 JSON request/response |
| `127.0.0.1:9913` | 전방 JPEG 스트림 | 4바이트 big-endian 길이 + JPEG |
| `127.0.0.1:9914` | 외부 하단 JPEG 스트림 | 4바이트 big-endian 길이 + JPEG |

주요 명령 예시:

```json
{"id":"1","op":"takeoff","a":0,"b":0,"c":0,"d":0,"value":""}
```

명령은 완료 후 응답하는 방식이며, `rc`만 즉시 수락합니다. 가상 라이브러리는 동시에 여러 명령이 전송되지 않게 잠금 처리하고, 개별 Python 사용 스크립트의 명령 순서를 유지합니다.

## 7. 설정 및 모델링 주의

- `Config/network_config.json` 및 `Config/camera_config.json`은 기본 설정 기록과 Python의 환경 변수 참고용입니다. **Unity 자동 적용 설정 파일은 아니며, 현재 서버 포트/FOV 등 실제 Unity 설정은 Scene/Prefab Inspector 값이 기준**입니다.
- 외부 하단 카메라 위치(드론 좌표계), 해상도, FOV, 카메라 질량(미확정)은 실제 하드웨어 결정 후 재보정해야 합니다. `RoboMasterTT.prefab`의 `DroneFlightController.externalCameraMassKg` 필드를 설정하면 Rigidbody 전체 질량과 무게중심에 반영됩니다.
- 모델은 기본 Unity Primitive로 만든 **교육용 간략 3D 모델**입니다. DJI 공식 CAD나 정밀 형상, 공기역학적 특성은 아닙니다.
- 정확한 세계 좌표는 Unity 내부 디버깅만을 위해 따로 유지하며, `get_current_state()`에는 넣지 않습니다. `get_sim_debug_state()`는 시뮬레이터 전용이며 실제 드론 코드에 사용하지 마세요.
- 영상이 상하 반전되어 보이면 Python 실행 전에 `TT_SIM_FLIP_VIDEO=1` 환경 변수를 설정하세요.
- 외부 영상과 감지용 색상 인식은 주변 환경/조명/카메라 특성에 따라 결과가 달라집니다.
- Unity의 Pause는 물리 시간을 정지시키므로 실행 중인 이동 명령이 오래 정지하면 요청 시간 초과가 발생할 수 있습니다.

## 8. Python 테스트

```powershell
cd Python
python -m unittest discover -s tests -v
```

현재 제공된 테스트: API 명령 매핑, 유효성 검증, 상태 정보 분리, 스트리밍 on/off, raw 명령, PID, 상대 웨이포인트, JPEG 프레이밍, 외부 하방 영상, OpenCV 색상 검출. **Unity 통합 테스트는 Unity 에디터 실행 후 별도로 확인해야 합니다.**

## 9. 문제 해결

- **`Connection refused`**: Unity 씬을 열고 Play 시작; 기본 포트 9911 확인.
- **카메라 검은 화면**: Play 시작, `streamon()` 실행, 첫 프레임 수신 대기, 포트 9913/9914 확인.
- **Unity가 기본 빈 장면만 표시**: `Tools > RoboMaster TT > Rebuild All Scenes and Prefabs` 실행.
- **Unity Console 컴파일 오류**: 프로젝트에 Unity 6.3 / URP 17.3 패키지가 설치되었는지 확인하고 해당 오류 메시지를 공유.
- **마젠타색 모델**: 프로젝트에 URP Asset이 적용되었는지 `Project Settings > Graphics`에서 확인한 뒤 생성 메뉴 다시 실행.
- **오른쪽 마우스 입력 오류**: Input Handling을 Both로 설정.
- **시간 초과**: Play 상태, 물리 시간/게임 일시정지, Unity Console 오류, 길어진 이동 거리 확인.
- **실제 하단 카메라 미연결**: 실제 장착 카메라 소스와 전송 드라이버를 먼저 설정해야 합니다.

## 10. 공식 참고 자료

- Unity 6.3 URP 호환성: https://docs.unity.com/en-us/engine/6000.3/manual/render-pipelines/universal-render-pipeline/requirements
- DJITelloPy API: https://djitellopy.readthedocs.io/en/latest/tello/
- DJI/RoboMaster TT SDK 3.0: https://dl.djicdn.com/downloads/RoboMaster%20TT/Tello_SDK_3.0_User_Guide_en.pdf
- Unity 보안 패치 안내: https://activation.unity3d.com/security/unity-emudhra-compromise
