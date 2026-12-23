# Python-Text-Chat

Python 3.15 기반 다중 접속 텍스트 채팅 프로그램입니다. 서버 하나에 여러 클라이언트가 접속해 공용 채팅방에서 대화합니다.

## 주요 특징
- 계정, 비밀번호, 회원가입, 로그인 없음
- 클라이언트별 난수 ID를 클라이언트 폴더에 저장하고 재사용
- client_multi.bat으로 한 PC에서 여러 테스트 클라이언트 실행
- TCP + asyncio, UTF-8 JSON Lines 통신
- SQLite 대화 기록 및 최근 메시지 불러오기
- 접속자 목록, 접속/퇴장 알림, 자동 재접속
- 선택적 TLS 지원
- 외부 패키지 없이 Python 표준 라이브러리만 사용

## 요구 사항
Windows에서는 Python 3.15.x와 Python Launcher(py)가 필요합니다. 배치 파일은 다른 Python 버전으로 자동 대체하지 않습니다.

## 실행
1. 서버 PC에서 server.bat 실행
2. 각 클라이언트 PC에서 client.bat 실행
3. 클라이언트 최초 실행 때 서버 주소와 포트를 입력
4. 주소 설정은 config/client.json에 저장됨

기본 서버 포트는 TCP 8765입니다. LAN의 다른 PC에서 접속하려면 서버 PC의 사설 IP를 사용하고 Windows 방화벽에서 TCP 8765 인바운드를 허용하세요.

## 한 PC에서 여러 클라이언트 테스트
서버를 먼저 server.bat으로 실행한 뒤 다른 콘솔에서 다음을 실행합니다.

    client_multi.bat

기본으로 테스트 클라이언트 3개를 각각 별도 콘솔 창에서 실행합니다. 개수를 지정할 수도 있습니다.

    client_multi.bat 5

최대 20개까지 실행할 수 있습니다. 각 인스턴스는 client/instances/local_1/client_id.txt처럼 별도 식별값을 사용하고, 접속 주소/포트는 config/client.json을 공유합니다. 최초 실행 시 config/client.json이 없으면 localhost:8765 기본 설정을 자동 생성하므로 여러 창에서 동시에 설정을 입력할 필요가 없습니다. 다른 서버에 접속하려면 실행 전에 config/client.json의 host와 port를 수정하세요.

각 창은 일반 클라이언트와 동일하게 /help, /who, /id, /quit 명령을 지원합니다. 창을 닫거나 /quit을 입력해 개별 종료할 수 있습니다.

## 클라이언트 식별값
일반 client.bat은 client/client_id.txt를 사용합니다. 다중 실행 인스턴스는 각각 client/instances/<인스턴스명>/client_id.txt에 ID를 저장합니다. 최초 실행 시 암호학적으로 안전한 난수 32바이트를 생성하고 SHA-256 해시의 64자리 16진수 값으로 저장하며 재실행 시 같은 값을 사용합니다. 테스트 인스턴스는 이름별 ID를 계속 재사용합니다.

이 ID는 익명 클라이언트를 구분하기 위한 값이지 계정이나 신원 인증 수단이 아닙니다. 같은 ID를 가진 두 클라이언트의 동시 접속은 서버가 거부합니다.

## 외부 네트워크 및 보안
외부 접속에는 공인 IP/도메인, 포트 포워딩 또는 공개 서버가 필요합니다. 계정 인증이 없으므로 서버 주소를 아는 사람은 접속을 시도할 수 있습니다. 인터넷 공개 전 TLS와 방화벽/IP 접근 제한을 설정하세요.

TLS 사용 시 서버의 config/server.json에서 tls_enabled를 true로 설정하고 인증서와 개인 키 경로를 지정합니다. 클라이언트의 config/client.json에서 tls_enabled를 true로 설정하고 ca_file에 신뢰할 CA 인증서 경로를 지정합니다. 인증서 검증을 끄는 옵션은 제공하지 않습니다. TLS는 전송 암호화와 서버 인증서 검증을 제공하지만 클라이언트 ID 소유자의 신원을 증명하지는 않습니다.

## 설정 및 데이터
- config/server.json: 서버 설정(최초 실행 때 자동 생성)
- config/client.json: 클라이언트 접속 설정(최초 실행 때 입력 후 저장)
- config/*.example.json: 설정 예시
- data/chat.db: SQLite 대화 기록
- logs/: 실행 로그. 다중 클라이언트는 인스턴스마다 로그 파일 분리

실제 설정, ID, DB, 로그 파일은 Git에 커밋되지 않습니다.

## 테스트
Python 3.15 환경에서 다음 명령을 실행합니다.

    py -3.15 -m compileall -q common server client tests
    py -3.15 -m unittest discover -s tests -v

자세한 설계는 plan.md를 참조하세요.

## GitHub Actions
.github/workflows/ci.yml은 main 브랜치 push, pull request 및 수동 실행을 대상으로 합니다. Ubuntu와 Windows 실행기 각각에 Python 3.15를 설치하고 compileall, 단위 테스트, 실제 TCP 통합 테스트를 실행합니다.
