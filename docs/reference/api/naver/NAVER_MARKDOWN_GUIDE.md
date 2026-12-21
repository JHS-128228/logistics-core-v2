# 네이버 커머스 API 공식 Markdown 확보 안내

확인일: 2026-12-01. 아래는 공식 문서 위치 및 다운로드 안내이다. 이 파일 자체는 공식 명세 원문이 아니다.

- [공식 AI 활용 가이드](https://apicenter.commerce.naver.com/docs/ai-use-guide)
- [공식 Markdown 인덱스](https://apicenter.commerce.naver.com/llms/llms.txt)
- [최신 API 레퍼런스](https://apicenter.commerce.naver.com/docs/commerce-api/current/)
- [인증](https://apicenter.commerce.naver.com/docs/auth)

## 원문 저장 방법

CMD에서 아래 명령을 실행하면 공식 인덱스만 다운로드한다. 계정 인증 및 판매자 API 호출은 하지 않는다.

```cmd
cd /d %USERPROFILE%\development\logistics_core_project
mkdir docs\reference\api\naver\official
curl.exe --fail --silent --show-error --location "https://apicenter.commerce.naver.com/llms/llms.txt" --output "docs\reference\api\naver\official\llms.txt"
```

인덱스에서 주문 관련 `pay-order` 문서와 필요한 상품 식별·옵션·묶음배송 문서의 `.md` 링크를 따라 공식 원문을 저장한다. 조회와 변경 명세 모두 참고할 수 있지만, 변경 API 자체는 실행하지 않는다.

## 우선 참고할 변경 API 문서

- [발주확인](https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-confirm-placed-product-orders-pay-order-seller)
- [발송처리](https://apicenter.commerce.naver.com/docs/commerce-api/current/seller-dispatch-product-orders-pay-order-seller)
- [취소](https://apicenter.commerce.naver.com/docs/commerce-api/current/취소)
- [반품](https://apicenter.commerce.naver.com/docs/commerce-api/current/반품)
- [교환](https://apicenter.commerce.naver.com/docs/commerce-api/current/교환)

API별 Markdown 원문 링크와 버전은 실제 인덱스를 기준으로 확인한다. 원문 다운로드 및 상세 스키마 전수 대조는 아직 실행하지 않았다.
