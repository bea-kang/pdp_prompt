#!/bin/bash

# Prompt Tester 실행 스크립트
cd "$(dirname "$0")"

echo "Prompt Tester 시작 중..."
echo ""

# 가상환경 활성화
source venv/bin/activate

# Streamlit 실행 (팀 공유용)
echo "접속 URL:"
echo "  - 본인: http://localhost:8501"
echo "  - 팀원: http://$(ipconfig getifaddr en0):8501"
echo ""
echo "종료하려면 Ctrl+C"
echo ""

streamlit run app.py --server.address 0.0.0.0
