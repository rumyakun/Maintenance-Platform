"""Citation metadata for the five public summaries used in the presentation."""

from maintenance_platform.contracts.report_workflow import PublicReferenceSource


PUBLIC_REFERENCES = (
    (
        PublicReferenceSource(
            reference_id="maib-safety-digest-1-2023",
            title="스트레이너 이물질과 냉각수 흐름 감소",
            publisher_document="MAIB Safety Digest 1/2023",
            source_kind="safety_digest",
            locator="인쇄 4쪽, 사례 1",
            summary="소형 연안 여객선에서 추진기관 과열이 기록됐다. 사례집은 해수 스트레이너에 쌓인 이물질 때문에 엔진으로 가는 냉각수가 줄었다고 설명한다.",
            limitation="이 사건에는 차압 수치나 정상 범위가 제시되지 않는다. 차압 표시 변화만으로 같은 원인을 판단할 수 없다.",
            url="https://assets.publishing.service.gov.uk/media/642aa9107de82b0012313468/2023-SD1-SafetyDigest.pdf#page=6",
            attribution="© Crown copyright 2023 · Marine Accident Investigation Branch",
        ),
        ("차압", "압력", "스트레이너", "막힘", "이물질", "부유물", "유량", "냉각수", "온도", "과열"),
    ),
    (
        PublicReferenceSource(
            reference_id="maib-accident-report-5-2009",
            title="조사에서 스트레이너 막힘 가설을 배제한 사례",
            publisher_document="MAIB 사고조사 보고서 5/2009",
            source_kind="accident_report",
            locator="§2.3.3, 인쇄 41–42쪽 · §1.10.2, 표 1",
            summary="조사기관은 흡입 스트레이너의 막힘 가능성을 검토했다. 취수부 검사, 펌프 성능 시험과 주기관 해수 저압 경보 기록을 대조해 이 가설을 배제했다.",
            limitation="가설을 배제한 근거는 해당 사고의 계통과 시험에 적용된다. 현재 스트레이너의 상태나 정상 차압을 판정할 수 없다.",
            url="https://www.gov.uk/maib-reports",
            link_label="MAIB 공식 보고서 검색 열기",
            link_hint="사고일 2008년 6월 29일로 좁혀 Warrenpoint Harbour의 보고서 5/2009를 찾을 수 있습니다.",
        ),
        ("차압", "압력", "스트레이너", "막힘", "냉각수", "유량", "경보", "펌프", "과열"),
    ),
    (
        PublicReferenceSource(
            reference_id="maib-safety-digest-3-1995",
            title="해수 스트레이너 덮개 이탈과 기관실 침수",
            publisher_document="MAIB Safety Digest 3/1995",
            source_kind="safety_digest",
            locator="인쇄 12쪽, 사례 6 · Narrative",
            summary="기관실 침수 후 조사에서 해수 스트레이너 덮개를 고정하는 부재가 파손되고 덮개가 제 위치에서 벗어난 상태가 확인됐다.",
            limitation="체결부 손상과 침수 사례에 해당한다. 막힘이나 차압 표시 변화의 근거로 적용할 수 없다.",
            url="https://assets.publishing.service.gov.uk/media/5e81dcd5e90e0706f38966fe/1995-SD3-MAIBSafetyDigest.pdf#page=12",
        ),
        ("스트레이너", "덮개", "이탈", "침수", "누수", "체결", "파손"),
    ),
    (
        PublicReferenceSource(
            reference_id="perko-0594",
            title="PERKO 0594 복식 취수 스트레이너의 구성",
            publisher_document="PERKO 0594 · Duplex Intake Water Strainer",
            source_kind="manufacturer_description",
            locator="Product Description",
            summary="제조사는 0594 모델이 여과 바스켓 두 개와 제품에 내장된 밸브로 구성된다고 설명한다.",
            limitation="0594 모델에 한정된 구조 설명이다. 현재 설치 모델·배관이나 다른 제품의 차압 기준을 확인해 주지 않는다.",
            url="https://www.perko.com/catalog/underwater_hardware/41/duplex_intake_water_strainer/",
        ),
        ("스트레이너", "복식", "구조", "제조사", "바스켓", "0594", "perko"),
    ),
    (
        PublicReferenceSource(
            reference_id="groco-932",
            title="GROCO 932 복식 스트레이너의 구성",
            publisher_document="GROCO · 932 Series Duplex",
            source_kind="manufacturer_description",
            locator="The Concept",
            summary="제조사는 932 시리즈를 계통의 흡입 측에 설치하는 복식 스트레이너로 소개하며 제품 중앙에 밸브가 배치된 구성을 설명한다.",
            limitation="932 시리즈의 제품 설명이다. 실제 설치 모델과 배관이 확인되어야 현장에서 참고할 수 있다.",
            url="https://www.groco.net/products/raw-water-strainers/basket-strainer/932-duplex-series",
        ),
        ("스트레이너", "복식", "구조", "제조사", "흡입", "932", "groco"),
    ),
)
