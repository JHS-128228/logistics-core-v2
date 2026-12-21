# 05-B-1 판매 채널·계정·상품 매핑 — 업무 책임 확정

기준일: 2026-11-29. 사용자 합의 기준. 세부 DDL 및 실제 상품 식별값은 후속 검증 대상.

## OB 운영 DB

| 테이블 | 컬럼과 제약 후보 |
|---|---|
| sales_channels | channel_code TEXT PK, channel_name TEXT NOT NULL, is_active INTEGER CHECK 0/1, created_at TEXT |
| seller_accounts | seller_account_id INTEGER PK, channel_code TEXT FK NOT NULL, account_name TEXT NOT NULL, external_seller_id TEXT (검증 전 NULL 허용), credential_ref TEXT NOT NULL, is_active INTEGER CHECK 0/1, created_at/updated_at TEXT; 검증된 외부 계정 식별자는 채널 내 고유 |

채널 코드 및 내부 계정 ID 불변. 계정명/인증 갱신 시 ID 유지. 기존 이력이 있는 계정은 삭제하지 않고 비활성화. 동일 계정에 다른 판매자를 재할당하지 않는다. 인증값은 DB/로그에 저장하지 않는다. 판매자 중복 식별 및 실제 변경 권한은 인증 설계에서 확정한다. COUPANG 신규 어댑터는 검증 전 운영 비활성.

## 상품관리 경계

- ProductsDB는 공통 품목 마스터이며 OB는 읽기 전용으로 참조한다. OB 운영 DB에 상품 매핑 관리 테이블을 생성하지 않는다.
- 상품등록 API는 향후 별도 상품관리 영역에서 개발한다. 그 전에는 사용자가 ProductsDB 측에 상품/옵션과 사내 품목을 수동 매칭한다.
- 현재 ProductsDB 스키마를 확인한 후 매핑 저장 구조, 채널 및 계정 공통 식별 키를 확정한다. 두 DB에 독립 생성되는 숫자 ID의 일치를 가정하지 않는다.
- 명시된 매핑 또는 검증된 직접 코드 일치 규칙만 사용한다. 상품명 유사도 추정 금지. 매핑 등록/수정은 OB에서 수행하지 않는다.
- 출고에 필요한 품목 존재, 적용 가능한 품목 및 포장/운임 규격만 확인한다. 불필요한 상품등록 API 재조회 및 전체 마스터 검증, 직원 승인 없음. 오류 대상 배송 묶음만 보류하고 정상 주문 처리 후 필수 통지. 기준정보 수정 후 저장된 주문 관측을 재처리할 수 있도록 설계한다.
- 동결된 작업은 당시 item_code, 포장 규격, 운임 적용 결과를 보존하며 마스터 변경으로 소급 수정하지 않는다. 실제 스냅샷은 05-B-5.

## 미확인

ProductsDB 최신 스키마, 네이버 상품/옵션 실제 값 및 직접 매칭 가능 여부, 복수 품목 세트 여부 미확인. 실제 테이블 변경/DDL/코드/테스트 없음. 이전 05-B-1의 OB product_mappings 제안은 폐기한다.

## 업무 표시용 판매 계정 코드

사용자 합의에 따라 `account_code`(예: CP01, NV01)를 내부 정수 PK와 별도로 두는 방향으로 보완한다. 전역 고유, 불변, 비활성 계정 코드 재사용 금지. 계정명/외부 식별자/인증정보와 분리한다. 세부 DDL과 실제 계정 등록 방식은 후속 설계 대상이다. `../policy/IDENTIFIER_POLICY.md` 참조.
