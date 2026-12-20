# 자비스 설치 스크립트 (윈도우 10/11)
# 사용법: 저장소 폴더에서 PowerShell 을 열고
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
# 설치할 때마다 먼저 물어봅니다.
#   -Yes        : 모든 질문에 예 (자동 설치용)
#   -SkipOllama : Ollama 설치·모델 받기 건너뛰기
#   -SkipOcr    : 글자 인식(PaddleOCR) 건너뛰기
#   -SkipMelo   : MeloTTS 건너뛰기
#   -SkipBrowser: 브라우저 조작(크로미엄) 건너뛰기
#   -SkipTorch  : 자체 언어 모델 학습용 PyTorch 건너뛰기
#   -SkipAutostart : 윈도우 시작할 때 켜기 건너뛰기

param([switch]$Yes, [switch]$SkipOllama, [switch]$SkipOcr, [switch]$SkipMelo, [switch]$SkipBrowser, [switch]$SkipTorch, [switch]$SkipAutostart)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location -Path $PSScriptRoot

function Ask($q) {
    if ($Yes) { Write-Host "$q (y/n) y"; return $true }
    $a = Read-Host "$q (y/n)"
    return ($a -eq "y" -or $a -eq "Y" -or $a -eq "예")
}

Write-Host "== 1. 파이썬 3.11 확인 =="
$py = $null
try { & py -3.11 --version | Out-Null; $py = "py -3.11" } catch {}
if (-not $py) {
    Write-Host "파이썬 3.11 이 없어요."
    if (Ask "winget 으로 파이썬 3.11 을 설치할까요?") {
        winget install -e --id Python.Python.3.11
        Write-Host "설치가 끝나면 PowerShell 을 새로 열고 이 스크립트를 다시 실행해 주세요."
        exit 0
    } else { exit 1 }
}

Write-Host "== 2. 가상 환경(.venv) 만들기 =="
if (-not (Test-Path ".venv")) { & py -3.11 -m venv .venv }
$venvPy = ".\.venv\Scripts\python.exe"
& $venvPy -m pip install --upgrade pip

Write-Host "== 3. 자비스와 기본 부품 설치 (음성, 화면, 조작, 그래픽 메모리 측정) =="
& $venvPy -m pip install -e ".[voice,screen,web,gpu,connect]"

Write-Host "== 3-1. 한국어 호출어 '자비스'·한국어 음성 인식 모델 (약 133MB) =="
if (Ask "한국어 음성 모델을 받을까요? (없으면 영어 'hey jarvis'로만 부를 수 있어요)") {
    & $venvPy -m jarvis models
    if ($LASTEXITCODE -ne 0) { Write-Host "한국어 음성 모델을 받지 못했어요. 나중에 run.bat models 로 다시 받을 수 있어요." }
}

Write-Host "== 3-2. 자비스 자체 언어 모델 학습 (PyTorch) =="
if ((-not $SkipTorch) -and (Ask "자체 언어 모델 학습용 PyTorch(그래픽카드 CUDA 판, 큰 편)를 설치할까요? (없으면 재료만 쌓고 학습은 안 해요)")) {
    # 공식 안내(pytorch.org) 방식: CUDA 12.8 판 휠 저장소에서 설치. 실패하면 CPU 판이라도 설치
    & $venvPy -m pip install torch --index-url https://download.pytorch.org/whl/cu128
    if ($LASTEXITCODE -ne 0) { & $venvPy -m pip install torch }
    & $venvPy -c "import torch; print('PyTorch', torch.__version__, '그래픽카드 사용:', torch.cuda.is_available())"
}

Write-Host "== 3-3. 브라우저 조작 (playwright + 크로미엄) =="
if ((-not $SkipBrowser) -and (Ask "자비스 전용 브라우저(크로미엄)를 설치할까요?")) {
    & $venvPy -m pip install -e ".[browser]"
    & $venvPy -m playwright install chromium
}

if ((-not $SkipOcr) -and (Ask "화면 글자 인식(PaddleOCR, 큰 편)도 설치할까요?")) {
    & $venvPy -m pip install -e ".[ocr]"
}

Write-Host "== 4. 언어 부품 (Ollama) =="
$hasOllama = $false
if ($SkipOllama) { Write-Host "건너뜀" }
else {
try { & ollama --version | Out-Null; $hasOllama = $true } catch {}
if (-not $hasOllama) {
    if (Ask "Ollama 가 없어요. winget 으로 설치할까요?") {
        winget install -e --id Ollama.Ollama
        Write-Host "설치가 끝나면 PowerShell 을 새로 열고 이 스크립트를 다시 실행해 주세요."
        exit 0
    }
}
if ($hasOllama) {
    if (Ask "언어 부품 모델 qwen3:1.7b 를 받을까요?") { & ollama pull qwen3:1.7b }
    if (Ask "화면 이해 모델 qwen3-vl:2b 를 받을까요? (그래픽 메모리를 더 씀)") { & ollama pull qwen3-vl:2b }
    if (Ask "뜻으로 기억 찾기 모델 qwen3-embedding:0.6b (639MB) 를 받을까요?") { & ollama pull qwen3-embedding:0.6b }
}
}

Write-Host "== 5. (선택) MeloTTS 한국어 음성 =="
Write-Host "MeloTTS 공식 안내는 윈도우에서 Docker 를 권해요. 직접 설치는 실패할 수 있어요."
Write-Host "실패해도 자비스는 윈도우 기본 음성으로 말해요."
if ((-not $SkipMelo) -and (Ask "그래도 MeloTTS 를 직접 설치해 볼까요?")) {
    if (-not (Test-Path "third_party\MeloTTS")) {
        git clone https://github.com/myshell-ai/MeloTTS.git third_party\MeloTTS
    }
    & $venvPy -m pip install -e third_party\MeloTTS
    & $venvPy -m unidic download
}

Write-Host "== 6. 설정 파일 =="
$home_ = Join-Path $env:USERPROFILE ".jarvis"
New-Item -ItemType Directory -Force -Path $home_ | Out-Null
$cfg = Join-Path $home_ "jarvis.toml"
if (-not (Test-Path $cfg)) {
    Copy-Item "jarvis.example.toml" $cfg
    Write-Host "설정 파일을 만들었어요: $cfg"
}

Write-Host "== 7. 점검 =="
Write-Host "== 윈도우 시작할 때 켜기 =="
if ((-not $SkipAutostart) -and (Ask "윈도우를 켤 때 자비스를 알림 영역(시계 옆)에 같이 켤까요? (켜져 있어야 잘 때 정리·학습을 해요)")) {
    & $venvPy -m jarvis autostart on
}

& $venvPy -m jarvis doctor
if ($LASTEXITCODE -ne 0) { Write-Host "점검에 실패했어요."; exit 1 }
Write-Host ""
Write-Host "끝났어요. run.bat (글 대화) 또는 run-voice.bat (음성) 으로 실행하세요."
Write-Host "윈도우에 한국어 음성이 없으면: 설정 > 시간 및 언어 > 언어 및 지역 > 한국어 > 음성 팩 설치"
