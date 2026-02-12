# [글로벌 뷰티] 상품 본문 가공

담당자: sandy.b(샌디/김보하)

<aside>

상품 본문 가공 테스트 리포팅를 위한 문서입니다

</aside>

## Flow

---

1. 지그재그의 상품 본문 텍스트와 이미지를 분리합니다.
2. 본문의 이미지들을 AI로 분석하여 요약된 상품 설명을 추출합니다.
3. 이를 다국어(영어, 프랑스어, 이탈리아어)로 번역합니다.

## Test Env

---

**제품 선정**

1. **111326609**

[아모레퍼시픽 라네즈 워터뱅크 블루HA 세럼 50ML](https://zigzag.kr/catalog/products/111326609)

## Result

[결과 리포팅](%5B%EA%B8%80%EB%A1%9C%EB%B2%8C%20%EB%B7%B0%ED%8B%B0%5D%20%EC%83%81%ED%92%88%20%EB%B3%B8%EB%AC%B8%20%EA%B0%80%EA%B3%B5/%EA%B2%B0%EA%B3%BC%20%EB%A6%AC%ED%8F%AC%ED%8C%85%202ea3dd4dd5b180cc94c7c1ac7a2b22f8.csv)

- **TEST#3**
    
    ## 요약
    
    1. 모델 수정 (sonnet 4.5 → opus 4.5)
    
    ## **모델 파라미터**
    
    | **파라미터** | **설명** | **값** |
    | --- | --- | --- |
    | `MAX_TOKENS_IMAGE_ANALYSIS` | 이미지 분석 최대 토큰 | 1024 |
    | `MAX_TOKENS_SUMMARY` | 이미지 분석 결과들을 요약 | 512 |
    | `MAX_TOKENS_TRANSLATION` | 번역/텍스트 생성 최대 토큰 | 512 |
    | `TEMPERATURE` | 낮은 값으로 정확한 추출 | 0.0 |
    
    ---
    
    ### **1. 이미지 분석 프롬프트 (IMAGE_ANALYSIS_PROMPT)**
    
    ```
    이 이미지는 화장품/뷰티 상품 상세 페이지의 일부입니다.
    먼저 이미지 유형을 분류하고, 상품 설명에 도움이 되는 정보를 한국어로 추출해주세요.
    
    === 1단계: 이미지 유형 분류 ===
    다음 중 하나를 선택하세요:
    - PRIMARY: 본품의 핵심 정보 (상품 특징, 성분, 효능, 사용법 등)
    - SECONDARY: 증정품/사은품 정보
    - PROMOTIONAL: 브랜드 로고, 홍보 배너, 이벤트 안내
    - POLICY: 배송 정책, 교환/반품 안내, 주의사항
    - IRRELEVANT: 상품과 무관한 이미지
    
    === 2단계: 정보 추출 (PRIMARY, SECONDARY만) ===
    [이미지 유형]: (위에서 선택한 유형)
    
    [본품 정보] (PRIMARY인 경우)
    - 정확한 상품명
    - 상품 특징이나 장점 (수치가 있다면 정확히 기재)
    - 주요 성분 정보
    - 사용 방법 (How to Use)
    - 누적 판매량, 평점 등 실적 정보
    
    [증정품 정보] (SECONDARY인 경우)
    - 증정품 구성
    
    [기타] (PROMOTIONAL, POLICY, IRRELEVANT인 경우)
    - 간단히 무엇인지만 한 줄로 기술
    
    주의사항:
    - 수치와 해당 수치가 설명하는 항목을 정확히 연결해주세요
    - 이미지에 없는 정보는 추측하지 마세요
    - 상품명이 여러 개 보이면, 가장 큰 글씨나 메인으로 보이는 것이 본품입니다
    ```
    
    ### **2. 요약 생성 프롬프트 (SUMMARY_GENERATION_PROMPT)**
    
    ```
    다음 정보를 바탕으로 화장품/뷰티 상품의 상세 설명을 한국어로 작성해주세요.
    
    === 이미지 유형별 처리 지침 ===
    각 이미지 분석 결과에는 [이미지 유형]이 표시되어 있습니다.
    - PRIMARY: 핵심 정보로 반드시 포함 (상품 특징, 성분, 효능 등)
    - SECONDARY: 증정품 정보로 맨 마지막에 간략히 언급
    - PROMOTIONAL, POLICY, IRRELEVANT: 무시하세요 (상품 설명에 포함하지 않음)
    
    === 작성 구조 ===
    1. 상품 소개 (정확한 상품명, 핵심 특징) - PRIMARY에서
    2. 주요 효과 및 성분 (수치 정보 포함) - PRIMARY에서
    3. 사용 방법 (있는 경우) - PRIMARY에서
    4. 실적/수상 정보 (있는 경우) - PRIMARY에서
    5. 증정품 정보 (있는 경우, 맨 마지막에 별도로) - SECONDARY에서
    
    === 작성 지침 ===
    - 200-400자 정도로 작성
    - PRIMARY 정보를 중심으로 작성
    - 수치는 해당 항목과 정확히 연결하여 작성
    
    === 중요한 제약 ===
    - 제공된 정보에 없는 성분, 효능, 수치는 절대 추가하지 마세요
    - 증정품(SECONDARY)을 본품(PRIMARY)으로 착각하지 마세요
    - PROMOTIONAL/POLICY/IRRELEVANT 이미지 정보는 설명에 포함하지 마세요
    - 정보가 부족하면 짧게 작성해도 됩니다
    ```
    
    ### **3. 번역 프롬프트 (BedrockClientService.translateText)**
    
    <aside>
    
    Translate the following Korean text to {targetLanguage}.
    Only output the translated text, nothing else.
    
    Text to translate:
    {text}
    
    </aside>
    
    ---
    
    ## 이미지 요약본
    
    ```
    # 라네즈 워터뱅크 블루 히알루로닉 세럼
    
    수분명가 라네즈의 대표 수분 세럼으로, 누적 판매 1,000만 개를 달성한 베스트셀러입니다. "뭘 발라도 안 채워지는 요즘 건조"를 위해 개발된 FULL 리페어 보습 세럼으로, 빠르고 깊고 탄력있게 차오르는 보습력을 선사합니다.
    
    **주요 효과**
    - 사용 직후 피부 수분량 575% 증가
    - 손상 피부 장벽 59% 회복
    - 피부 탄력 4.9% 증가
    
    **핵심 성분**
    라네즈만의 특허 제조 방법으로 진화한 1/2000 초저분자 히알루론산이 기존 대비 263배 빠르게 흡수되며, 손상 장벽 개선 효과는 300% 향상되었습니다. 히알루론산과 판테놀, 5대 필수 미네랄(Ca, Mg, K, Na, Zn) 함유 청수 포뮬라가 수분 공급과 피부 장벽 강화를 도와줍니다.
    
    **안전성**
    피부 자극 스코어 '0'의 저자극 포뮬라로 민감 피부도 편안하게 사용 가능하며, 파라벤·인공색소 등 8가지 성분을 배제한 8-Free 포뮬라입니다.
    
    ---
    
    **[증정품 안내]** 워터뱅크 UV 베리
    ```
    
    **채점**
    
    | 요약 | 내용 | 채점 |
    | --- | --- | --- |
    | 상품명 | 라네즈 워터뱅크 블루 히알루로닉 세럼 | ✅ |
    | 내용 | 수분명가 라네즈의 대표 수분 세럼으로, 누적 판매 1,000만 개를 달성한 베스트셀러입니다. "뭘 발라도 안 채워지는 요즘 건조"를 위해 개발된 FULL 리페어 보습 세럼으로, 빠르고 깊고 탄력있게 차오르는 보습력을 선사합니다. | ⚠️ 사족이 많은듯
    ”뭘 발라도 안채워지는 요즘 건조는 다르다”라는 홍보문구를 차용함. |
    | 효과 | **주요 효과**
    - 사용 직후 피부 수분량 575% 증가
    - 손상 피부 장벽 59% 회복
    - 피부 탄력 4.9% 증가 | ✅ |
    | 특징/성분 | **핵심 성분**
    라네즈만의 특허 제조 방법으로 진화한 1/2000 초저분자 히알루론산이 기존 대비 263배 빠르게 흡수되며, 손상 장벽 개선 효과는 300% 향상되었습니다. 히알루론산과 판테놀, 5대 필수 미네랄(Ca, Mg, K, Na, Zn) 함유 청수 포뮬라가 수분 공급과 피부 장벽 강화를 도와줍니다.
    
    **안전성**
    피부 자극 스코어 '0'의 저자극 포뮬라로 민감 피부도 편안하게 사용 가능하며, 파라벤·인공색소 등 8가지 성분을 배제한 8-Free 포뮬라입니다. | 라네즈 특허 제조 방법 ✅
    1/2000 초저분자 히알루론산 ✅
    263배 빠르게 흡수 ✅
    손상 장벽 개선 효과는 300% 향상 ✅
    판테놀 ❌
    5대 필수 미네랄(Ca, Mg, K, Na, Zn) 함유 청수 포뮬라 ❌
    안정성, 8-free ✅ |
    | 증정 | **[증정품 안내]** 워터뱅크 UV 베리 | ❌ 토큰 잘림 |
    
    ## 번역문
    
    | **언어** | **영어 (EN)** | **프랑스어 (FR)** | **이탈리아어 (IT)** |
    | --- | --- | --- | --- |
    | **번역문** | # LANEIGE Water Bank Blue Hyaluronic Serum
    
    This is the signature hydrating serum from LANEIGE, the house of moisture expertise, and a bestseller that has achieved cumulative sales of 10 million units. Developed for "today's dryness that nothing seems to quench," this FULL repair moisturizing serum delivers fast, deep, and bouncy hydration.
    
    **Key Benefits**
    - 575% increase in skin moisture immediately after use
    - 59% recovery of damaged skin barrier
    - 4.9% increase in skin elasticity
    
    **Key Ingredients**
    Evolved through LANEIGE's patented manufacturing method, the 1/2000 ultra-low molecular hyaluronic acid absorbs 263 times faster than before, with a 300% improvement in damaged barrier repair. The Cheongsu Formula containing hyaluronic acid, panthenol, and 5 essential minerals (Ca, Mg, K, Na, Zn) helps provide moisture and strengthen the skin barrier.
    
    **Safety**
    With a skin irritation score of '0', this low-irritation formula is gentle enough for sensitive skin. It features an 8-Free formula that excludes 8 ingredients including parabens and artificial colors.
    
    ---
    
    **[Gift Information]** Water Bank UV Berry | # Sérum Laneige Water Bank Blue Hyaluronic
    
    Sérum hydratant phare de Laneige, expert en hydratation, ce best-seller a atteint 1 million d'unités vendues cumulées. Développé pour répondre aux "sécheresses persistantes que rien ne semble combler", ce sérum hydratant FULL Repair offre une hydratation rapide, profonde et rebondissante.
    
    **Effets principaux**
    - Augmentation de 575% du taux d'hydratation de la peau immédiatement après utilisation
    - Restauration de 59% de la barrière cutanée endommagée
    - Augmentation de 4,9% de l'élasticité de la peau
    
    **Ingrédients clés**
    L'acide hyaluronique ultra-basse molécule 1/2000, développé grâce au procédé de fabrication breveté exclusif de Laneige, est absorbé 263 fois plus rapidement qu'auparavant, avec une amélioration de 300% de l'efficacité sur la réparation de la barrière cutanée endommagée. La formule Cheongsu, contenant de l'acide hyaluronique, du panthénol et 5 minéraux essentiels (Ca, Mg, K, Na, Zn), aide à hydrater la peau et à renforcer la barrière cutanée.
    
    **Sécurité**
    Formule douce avec un score d'irritation cutanée de « 0 », adaptée même aux peaux sensibles. Formule 8-Free excluant 8 ingrédients dont les parabènes et les colorants artificiels.
    
    ---
    
    **[Cadeau offert]** Water Bank UV Berry | # Laneige Water Bank Blue Hyaluronic Serum
    
    Il siero idratante di punta di Laneige, esperto di idratazione, è un bestseller che ha raggiunto 1 milione di unità vendute. Sviluppato per "la secchezza persistente che nessun prodotto sembra risolvere", è un siero idratante FULL repair che offre un'idratazione rapida, profonda e rimpolpante.
    
    **Effetti principali**
    - Aumento del 575% dell'idratazione cutanea subito dopo l'applicazione
    - Ripristino del 59% della barriera cutanea danneggiata
    - Aumento del 4,9% dell'elasticità della pelle
    
    **Ingredienti chiave**
    L'acido ialuronico a bassissimo peso molecolare 1/2000, evoluto grazie al metodo di produzione brevettato esclusivo di Laneige, viene assorbito 263 volte più velocemente rispetto al passato, con un miglioramento del 300% nell'efficacia riparatrice della barriera danneggiata. La formula Cheongsu contenente acido ialuronico, pantenolo e 5 minerali essenziali (Ca, Mg, K, Na, Zn) favorisce l'idratazione e il rafforzamento della barriera cutanea.
    
    **Sicurezza**
    Formula a bassa irritazione con punteggio di irritazione cutanea pari a "0", adatta anche alle pelli sensibili. Formula 8-Free priva di 8 ingredienti tra cui parabeni e coloranti artificiali.
    
    ---
    
    **[Informazioni omaggio]** Water Bank UV Berry |

## Note

---