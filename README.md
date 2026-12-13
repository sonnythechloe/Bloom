# BLOOM — 2026-12-14 완성본 (조명 / 제어 웹)

## 구성
- `bloom/bloom.ino`: 실제 작동 확인한 RGB 점검 버전(BLOOM_RGB_CHECK). 터치로 켜면 노란색 RGB(255,205,0), 웹에서 켜면 온도별 팔레트와 습도별 밝기. 12 LED, D2/D4/D6, 9600 baud. 기본 밝기 145, 웹 최대 설정 190, 300mA LED 전류 추정 제한(하드웨어 보호 회로 아님). 진단 lampMode, ledRGB 유지.
- `docs/index.html`: 승인한 꽃, 그래프, UI, 터치 꽃가루 효과 및 암호 없는 전시 제어 코드 그대로.
- `docs/config.js`: Bloom 프로젝트 URL과 공개 publishable key. 비밀 키 없음.
- `bridge/bridge.py`: 기존 Arduino/웹/Supabase 브리지 변경 없이 유지.
- `schema.sql`: 기존 초기화 SQL 대신 현재 제어 함수와 전시 만료를 반영한 참고용 재구성본. 기존 Supabase 프로젝트에서는 실행하지 말 것. 비밀 코드와 실시간 데이터는 포함하지 않음.
- `setup_cloud.py`, `requirements.txt`, `.gitignore`, `docs/.nojekyll`: 기존 파일 유지.

## 현재 맥에서 실행
이미 작동 중인 원본 폴더는 유지하고, 이 압축본은 별도 보관한다. 같은 맥의 기존 가상환경 및 홈 디렉터리 설정을 그대로 사용한다. 원본과 이 폴더의 브리지를 동시에 실행하지 않는다.
```sh
source ~/.lumen_bloom_venv/bin/activate
export SSL_CERT_FILE="$(python -m certifi)"
python bridge/bridge.py --port /dev/cu.usbmodem1101
```
http://localhost:8000/ 접속. Arduino는 최신 코드가 이미 업로드된 상태라면 재업로드할 필요 없다. 다른 보드에 설치할 때는 Arduino IDE에서 Arduino Uno, 포트를 선택하고 DHT sensor library, Adafruit Unified Sensor, Adafruit NeoPixel을 설치하여 업로드한다. 시리얼 모니터는 브리지 실행 전에 닫는다.

## 전시 설정
2027-01-17 23:59:59 KST까지 코드 없이 조명 제어 가능, 2027-01-18 00:00 KST부터 개인 제어 코드 필요. 공개 기간에는 외부인도 명령을 보낼 수 있다. 1초 요청 제한, 브리지 명령 유효기간 10초. DB에서 만료가 이미 설정되어 있어 별도 SQL 실행 불필요.

## 비밀 설정 및 백업
홈 디렉터리 `~/.bloom_cloud.json`에는 서버 비밀 키가 있어 ZIP에 포함하지 않았다. 현재 맥에서는 그대로 사용한다. 다른 맥으로 옮길 때는 이 파일을 안전하게 별도 이전하거나 `python setup_cloud.py`로 다시 설정하고, 필요한 가상환경/라이브러리를 설치한다. 비밀 키와 전시 코드는 GitHub나 채팅에 올리지 말 것. 이 ZIP은 코드/공개 설정 아카이브이지 전체 DB 데이터 덤프가 아니다.

## GitHub Pages (아직 배포하지 않은 경우)
GitHub 저장소에 코드와 공개 설정만 올리고 Settings > Pages > main /docs 선택. 실제 HTTPS URL이 발급된 뒤 `python bridge/bridge.py --port /dev/cu.usbmodem1101 --page '실제 HTTPS 주소'` 실행 시 QR을 생성한다. qr.png는 실행 시 생성되는 파일이라 미포함. 브리지, 맥북, USB, 인터넷 유지. 모바일 페이지에서 실제 센서값과 ON/OFF를 검증한다. 물을 전자 부품에 직접 분사하지 않는다.

제품 소개 웹 및 디자인 시스템은 이 아카이브에 포함되지 않는다. 이 묶음은 기존 작동 코드의 보존용이며 새로운 하드웨어 테스트나 배포는 수행하지 않았다.
