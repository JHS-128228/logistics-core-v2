# CompanyData 공통 디렉터리 — 검토안

기준일: 2026-11-27. 사용자 제시 구조를 기반으로 작성한 목표안이다. 실제 PC 경로 존재 및 DB 내용은 미확인. 기존 DEVELOPMENT_ENVIRONMENT.md를 아직 대체하지 않으며 쿠팡 운영 경로 변경도 승인되지 않았다.

## 현재 PC 구조 — 사용자 보고 (2026-11-27)

```text
CompanyData/
├── database/
│   ├── CoupangLatestOrders.db
│   ├── CoupangWork.db
│   ├── NaverWork.db
│   ├── OperationsV3.db
│   ├── ProductsDB.db
│   ├── ShippingWork.db
│   └── 동시 실행 방지 잠금 파일 (이름 미확인)
├── backup/
│   ├── coupang/
│   │   ├── day_start/       # 11개
│   │   ├── sync/            # 17개
│   │   ├── partial_close/   # 6개
│   │   ├── final_close/     # 6개
│   │   ├── invoice/         # 10개
│   │   ├── recovery/        # 10개
│   │   ├── legacy/          # 18개
│   │   └── manifests/       # 1개
│   └── 네이버 기존 백업 5개 (정확한 파일명·하위 경로 미확인)
├── env/                      # 내부 목록 미확인
└── data/                     # 내부 목록 미확인
```

- 사용자 보고 기준 DB 6개, 쿠팡 백업 영역 79개(관리 자료 1개 포함), 네이버 기존 백업 5개. 실제 PC 직접 검사·DB 스키마 및 참조 관계 확인은 수행하지 않았다.
- 기존 DB와 잠금 파일 및 백업 관리 자료는 유지한다. NaverWork.db가 존재하지만 신규 네이버 프로그램에서 재사용할지는 미확정. 기존 DB 삭제·이름 변경·통합·마이그레이션 금지(별도 승인 필요).
- 기존 쿠팡 백업 구조를 보존한다. 네이버 신규 백업의 업무별 하위 폴더 및 기존 백업의 legacy 이관은 목표안이며 실제 반영 미확인. manifests의 내용/생성 방식도 미확인.
- data 하위의 inputs/outputs/logs/raw/legacy 표준은 기존 검토안으로 유지한다. 실제 하위 폴더 및 기존 소스 참조를 확인하기 전 경로 전환하지 않는다. 기존 naver/output 단수 경로는 현재 코드/환경의 기준으로 유지한다.

## 목표 구조 — 검토안 (현재 구조와 구분)

```text
CompanyData/
├── database/
│   └── 기존 DB 6개 및 잠금 파일 유지 (위 목록 참조)
├── backup/
│   ├── coupang/
│   │   ├── day_start/
│   │   ├── sync/
│   │   ├── partial_close/
│   │   ├── final_close/
│   │   ├── invoice/
│   │   ├── recovery/
│   │   ├── manual/          # 제안, 존재 미확인
│   │   ├── legacy/
│   │   └── manifests/
│   ├── naver/                 # 제안: coupang과 동일 하위 구조
│   └── products/
├── env/
│   ├── coupang.env
│   └── naver.env
└── data/
    ├── coupang/
    │   ├── inputs/
    │   ├── outputs/
    │   ├── logs/
    │   ├── raw/
    │   └── legacy/
    └── naver/                  # 제안: coupang과 동일 하위 구조
```

- database: 실제 활성 DB만 보관. SQLite 작동 중 필요한 -wal/-shm/-journal 등은 예외. 임의 삭제 금지. 네이버 운영 DB 파일명과 통합 여부는 후속 설계.
- backup: DB 및 복구용 백업을 채널/업무별로 관리. 공유 품목 DB 백업은 products. 과거 DB 백업은 backup/<channel>/legacy. 파일 덮어쓰기 금지; 실행 ID/시각으로 식별. SQLite 일관성 있는 백업 방식과 보존기간은 후속 확정.
- data: inputs 외부 입력, outputs 프로그램 산출물, logs 실행/오류/감사, raw API 응답 원본, legacy 과거 업무 파일. raw는 업무일/업무/실행ID 단위로 분리, 호출/페이지/시도별 저장. 정상 업무 파일을 일괄 복제하거나 불필요한 백업을 추가하지 않는다.
- env: 인증정보 전용. 일반 백업/로그/공유 자료에서 제외. CompanyData 전체 Git/AI/외부 전달 금지. 합성 테스트 및 테스트 출력은 프로젝트 내부 또는 격리 임시 경로만 사용.
- 중앙 경로 설정: 프로젝트 루트 기준 ../CompanyData. 계정명, CWD, 파일별 하드코딩 금지. 운영 디렉터리 자동 생성은 허용 여부 및 검증 범위 후속 확정; 기존 DB/인증 파일 임의 생성 금지.
- 불일치: 제공된 Phase 2 paths.py 및 현 환경 문서는 naver/output 단수. 새 구조 outputs 복수로 확정할 경우 관련 코드/문서/테스트 및 기존 파일 참조를 함께 변경. 실제 PC 최신 코드 미확보. 경로 변경 중 기존 파일 삭제/덮어쓰기 금지, 이관 전후 확인.
- 사용자 확정 오류 규칙: 복구 가능한 오류 자동 재시도, 상품 매핑·운임 미등록은 API 재조회 없이 보류 후 정상 주문 처리 종료 시 필수 통지. 통지 방식은 일괄 결과 요약 및 상세 조회를 권장.
