# 8-2 — Qwen 외의 로컬 후보 모델 조사

- 조사일·공식 자료 확인일: 2026-10-06
- 요청 범위: 평가기준 재검토와 대안 모델 조사. 설치·다운로드·추론·최종 선정은 아님
- 조건: RTX 4060 8GB·RAM 32GB, 한국어 해수 냉각 스트레이너 질문의 정보 추출, 로컬·텍스트 입력만 사용
- 결론: **첫 대안 비교는 Ministral 3 3B Instruct, 다음 후보는 Gemma 4 E2B IT QAT를 권고한다.** 이는 공개 기능·자산·자원 조건을 바탕으로 한 검토 순서이며 Qwen보다 정확하다는 결론은 아니다.
- 모든 후보의 이 프로젝트 시험 결과: **미실행**. [Qwen 기존 결과](./TEST_RESULTS_SUMMARY.md)와 성능 표본을 혼합하지 않음

## 1. 후보 비교

파일 크기는 공개 목록의 반올림한 **십진 GB**다. VRAM 측정값이 아니며 추론 메모리·KV cache·작업 공간·PC 전체 사용량을 더 확인해야 한다. 아래 모든 모델은 생성 이모지 0건·정확 인용·미확인/부정/품질 보존 검사를 통과해야 한다.

| 후보 / 배포 후보 | 확인한 장점 | 크기·배포 출처 | 판단과 미확인 |
|---|---|---|---|
| **Ministral-3-3B-Instruct-2512** / Q4_K_M | 공식 카드에 한국어·system prompt·JSON 출력 지원 명시. Apache 2.0 | 공식 Mistral GGUF의 텍스트 모델 약 **2.15 GB** | **우선 비교 후보**. 기능 목록은 정확 추출/원문 충실성의 증명이 아님. G1/G2·실제 VRAM 미검증 |
| **Gemma-4-E2B-it QAT** / 공식 Q4_0 GGUF | 공식 양자화 배포·다국어·system 역할·추론 모드 제어. Apache 2.0 | Google 텍스트 GGUF 약 **3.35 GB**. 선택적 mmproj 약 0.987 GB는 사용하지 않음 | **다음 비교 후보**. E2B는 effective 명칭이며 실제 적재 크기를 명칭에서 추정하지 않음. 한국어 과업 품질 미검증 |
| **Phi-4-mini-instruct** / Q4_K_M | 3.8B, 공식 한국어 지원·지시 따르기·함수 호출, MIT | LM Studio Community GGUF 약 **2.49 GB**, Microsoft 원 모델과 양자화 제작자를 구분 | 보조 비교 후보. 한국어 고장 문장의 누락/부정·정확 인용과 GGUF 호환성 미검증 |
| **EXAONE-3.5-2.4B-Instruct** / Q4_K_M | 한국어/영어를 대상으로 하는 작은 모델, LG 공식 GGUF | LG GGUF 약 **1.64 GB** | **한국어 연구 비교의 조건부 후보**. 공식 라이선스 1.1-NC의 연구/비상업 범위와 이후 제품 용도를 별도 확인. 최신/가장 우수하다고 판단하지 않음 |

Ministral의 지원 기능·라이선스·구성은 [공식 모델 카드](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-GGUF), 실제 배포 크기는 [공식 파일 목록](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-GGUF/tree/main)에서 확인했다. 텍스트 모델 3.4B와 별도 vision encoder를 구분하며 이번 용도는 텍스트만이다.

Gemma의 모델·QAT·라이선스/추론 제어는 [Google 공식 카드](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf), 텍스트/mmproj 파일 구분은 [공식 파일 목록](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf/tree/main)을 따른다. [공식 메모리 안내](https://ai.google.dev/gemma/docs/core)는 환경·context에 따라 추가 메모리가 필요함을 설명한다. 추정표보다 실제 고정 파일과 사용량 확인을 우선한다.

Phi의 한국어·모델 규모·MIT는 [Microsoft 공식 카드](https://huggingface.co/microsoft/Phi-4-mini-instruct)를, 양자화 파일은 [배포 제작자의 파일 목록](https://huggingface.co/lmstudio-community/Phi-4-mini-instruct-GGUF/tree/main)을 따른다. 후자는 양자화 자산의 1차 자료이며 Microsoft가 직접 배포한 GGUF로 표현하지 않는다.

EXAONE의 한국어/영어와 공식 GGUF는 [LG 공식 카드](https://huggingface.co/LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct-GGUF)·[파일 목록](https://huggingface.co/LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct-GGUF/tree/main), 연구/상업 구분은 [공식 라이선스 원문](https://huggingface.co/LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct/blob/main/LICENSE)을 확인했다. 공개 다운로드 가능함을 제품 사용 승인으로 읽지 않는다.

## 2. 이 순서를 권고하는 이유

현재 과업은 긴 추론보다 **짧은 한국어 문장에서 원문 그대로 값을 뽑고 모름·부정·전달·추정을 보존하는 일**이다. 따라서 한국어 지원·system 지시·JSON 출력·고정 GGUF·짧은 context의 자원 여유를 먼저 살폈다. Ministral은 이 조건에 관한 공식 근거와 작은 Q4_K_M 자산이 함께 있어 첫 대안으로 검토하기 편하다. Gemma는 공식 QAT와 다른 모델 계열의 비교 대상으로 가치가 있지만 더 큰 파일과 별도 추론 제어를 확인해야 한다. Phi는 동일 규모의 다른 계열을 비교하기에 적합한 후보다.

이 순서는 **검토자의 추론/권고**다. 공개 일반 지식·수학·대화 선호 점수를 제품의 한국어 추출 정확도로 대신하지 않았고, 제조사 간 벤치마크 숫자로 순위를 만들지 않았다. 어느 모델도 누락·환각·인용 오류·이모지 금지를 보증하지 않는다. 함수 호출/JSON 기능도 업무 도구 실행을 허용한다는 뜻이 아니다.

제조사 권고 샘플링도 같지 않다. 예를 들어 Ministral의 공식 카드는 낮은 temperature를, Gemma의 공식 카드는 temperature 1.0·top_p 0.95·top_k 64를 안내한다. 기존 공통 0.1/0.8/20 조건으로 비교하면 **그 고정 배포 조건에서의 결과**이며 각 모델의 최적 성능이라고 부르지 않는다. 모델별 튜닝이 필요하면 별도 개발 문항·사전 고정한 설정/예산과 새 campaign으로 검토하고 본 시험 결과를 보고 사후 튜닝하지 않는다. [Ministral 권고](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-GGUF#recommended-settings), [Gemma 권고](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf#best-practices)

## 3. 추가 검토했으나 우선 시험에 넣지 않은 후보

- **Gemma 4 E4B**: 같은 계열의 후속 품질 후보. Google의 Q4_0 적재 추정은 약 4.5 GB이지만 context·실행 도구 메모리는 추가다. 현재 GPU 증가 5 GiB 기준을 여유 있게 충족하는지 미검증이므로 E2B부터 확인한다. E4B 명칭만 보고 dense 4B와 같은 적재량으로 계산하지 않는다. [공식 메모리 안내](https://ai.google.dev/gemma/docs/core)
- **EXAONE 4.0 1.2B**: 한국어 포함·추론/비추론 모드·작은 규모의 최신 계열 후보이나 3.5 2.4B보다 이 과업이 우수하다는 비교 증거는 확보하지 않았다. 배포 자산·허용 용도와 작은 모델의 추출 재현율을 추가 확인해야 한다. [LG 공식 카드](https://huggingface.co/LGAI-EXAONE/EXAONE-4.0-1.2B)
- 더 큰 12B/32B와 큰 MoE는 초기 우선 범위에서 제외한다. 활성 parameter 수만 보고 전체 가중치 적재 메모리를 계산하지 않는다. 별도 CPU 분산/자원 한도 변경·추론 지연과 승인 범위가 필요할 수 있다.

## 4. 후속 비교에 필요한 조건

현재 [b11429 아키텍처 등록 소스](https://github.com/ggml-org/llama.cpp/blob/b11429/src/llama-arch.cpp)에는 Gemma4·EXAONE 계열·Phi 관련 이름이 있다. **이름이 있다는 것만으로 위의 특정 GGUF/tokenizer/template·CUDA·schema가 실제 작동한다고 판단하지 않는다.** 기존 런타임을 자동 교체하거나 모든 후보가 현재 설치본에서 동작한다고 표시하지 않았다.

1. 모델·양자화·제작자·revision/크기/hash·라이선스와 모델별 template/비추론 설정을 호출 전에 고정한다.
2. 공통 과업 prompt/schema·P2 자료/정답·채점·자원 한도를 유지한다. Qwen의 `</think>` 확인 조건을 다른 모델에 그대로 적용하지 않는다.
3. 먼저 무호출 G0/G1, 이어 승인한 작은 G2/G3만 수행한다. 결함이 있으면 G4를 강행하지 않는다. 오늘은 이 단계들 미실행이다.
4. QAT Q4_0와 Q4_K_M을 같은 양자화 알고리즘으로 표현하지 않는다. 실제 배포 구성의 비교이며 필요하면 양자화 효과 검증을 별도 계획한다.
5. 같은 case/seed·같은 기준의 새 결과끼리 비교한다. 기존 v1 Qwen 3회와 새 기준의 대안 결과를 합쳐 우열을 정하지 않는다.
6. 새 후보 추가·다운로드/디스크 범위·모델 수별 호출 한도는 별도 요청에서 확정한다. 기존 잔여 183회를 자동 배분/증액하지 않는다.

조사 완료는 모델 선정·8-3 제품 연결·보고 생성·실제 지식 노출·7-6·배포 승인이 아니다. **자동 진단 또는 조작 지시를 제공하지 않는다.**
