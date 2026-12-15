# 대본에서 유튜브 영상 만들기

이번 세로 영상의 실제 웹 제작 방식과 자체 검수 기준은 [PRODUCTION_WORKFLOW.md](PRODUCTION_WORKFLOW.md)에 기록했습니다. 아래 내용은 초기 API 기반 자동 파이프라인 설명입니다.

대본을 넣고 Finder에서 `run.command`를 더블클릭하면 씬 분석, 한국어 음성, 이미지, 자막 합성, MP4 렌더링을 차례로 실행합니다. 최초 1회는 `setup.command`를 더블클릭해 필요한 Python 패키지와 Remotion을 설치하세요.

## Finder에서 넣을 파일

- `input/script.txt`: 전체 내레이션. 직접 작성한 대본을 그대로 넣습니다.
- `input/character.png` (선택): 넣었을 때만 Gemini 이미지 생성의 캐릭터/화풍 참고 이미지로 사용합니다.
- `input/bgm.mp3` (선택): 배경음악. 내레이션이 잘 들리도록 전체 영상에서 15% 볼륨으로 재생합니다.
- `.env`: Gemini와 ElevenLabs API 키를 넣습니다. ElevenLabs voice ID는 선택사항이며, 비워 두면 계정에서 한국어 음성을 찾아 사용합니다. 한국어 음성을 찾지 못하거나 API 요청이 실패하면 Edge TTS로 처리됩니다. Supertone 키 칸도 준비되어 있으나 현재 연동은 ElevenLabs입니다.

키 설정 예:

```dotenv
GEMINI_API_KEY=여기에_Gemini_API_키
ELEVENLABS_API_KEY=여기에_ElevenLabs_API_키
# 선택사항: 비워 두면 계정의 한국어 음성을 자동으로 선택합니다
ELEVENLABS_VOICE_ID=
```

## 작업 흐름

1. `src/step1_parse.py`가 원문 내레이션을 보존하며 4~6초 씬으로 나누고 `output/scenes.json`, `output/grok_prompts.md`를 만듭니다. Gemini 키가 없거나 응답이 원문을 바꾸면 로컬 분할로 전환합니다.
2. `src/step2_audio.py`는 ElevenLabs를 먼저 시도하고, 키/voice ID가 없거나 API 요청이 실패하면 `ko-KR-InJoonNeural` Edge TTS를 사용합니다.
3. `src/step3_images.py`는 Gemini 이미지 생성으로 16:9 장면을 만들며 이미 있는 `output/images/scene_N.png`는 덮어쓰지 않습니다. `input/character.png`가 있으면 참고 이미지로 전달합니다. 직접 만든 위스크 이미지도 이 폴더에 넣으면 됩니다.
4. `src/step4_render.py`가 그록 클립(`output/clips/scene_N.mp4`) 또는 스틸 이미지(클립이 없을 때 Ken Burns 확대)를 씬 순서대로 합성합니다. 자막과 전환 효과음, BGM을 포함해 `output/final.mp4`를 렌더링합니다. Remotion의 Chromium 실행이 막히면 포함된 FFmpeg 렌더로 자동 전환합니다.

## 주의할 점

씬 길이는 지정된 글자 수 기준을 씬별 4~6초로 제한합니다. 따라서 원고가 짧으면 영상도 짧습니다. 현재 넣어 둔 대본은 약 40~60초 분량이며, 3분 영상이 필요하면 직접 작성한 3분 분량 대본으로 `input/script.txt`를 교체하세요. 파이프라인은 임의의 문장을 추가하지 않습니다.

Gemini 이미지 생성, ElevenLabs 음성 생성은 각 서비스의 계정/API 한도와 요금에 따릅니다. ElevenLabs API key에는 `voices_read`와 `text_to_speech` 권한이 필요하며, 직접 `ELEVENLABS_VOICE_ID`를 설정하면 음성 목록 조회 단계를 건너뜁니다. Gemini 이미지 생성 할당량이 없으면 이미지를 만들지 못하며, 직접 이미지/클립이 없을 경우 대체 화면이 표시됩니다. Edge TTS 음성 생성에는 인터넷 연결이 필요합니다.

## 출력

- `output/scenes.json`: 전체 씬 메타데이터
- `output/grok_prompts.md`: 씬별 한국어 대사, 이미지 프롬프트, 그록 비디오 프롬프트
- `output/audio/`, `output/images/`, `output/clips/`: 씬별 소스 파일
- `output/final.mp4`: 1920×1080, 30fps 최종 영상

`run.command` 실행은 기존 음성/이미지를 보존하고 이미 생성된 파일을 다시 만들지 않습니다. 새로운 대본으로 재생성하려면 이전 장면 파일을 Finder에서 지운 후 실행하세요. 그록 MP4도 파일명을 `scene_1.mp4`, `scene_2.mp4`처럼 씬 번호와 맞춰 저장합니다.
