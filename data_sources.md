# 자동 수집 자료 출처

이 분석 프로그램은 사용자가 직접 측정 자료를 넣지 않아도 되도록 공개 자료를 자동으로 내려받아 사용한다.

## Charleston

- 대표 관측소: NOAA CO-OPS `8665530 Charleston, SC`
- 해수면 자료: NOAA CO-OPS Data API `hourly_height`, `datum=MSL`, `units=metric`
- 분석 기간: 2017-08-14부터 2017-08-28까지
- 일식일: 2017-08-21
- 일식 시간대: Charleston local circumstance table의 partial start, totality, maximum, partial end 시각

## Cornwall

- 대표 관측소: UHSLC `294 Newlyn`
- 해수면 자료: UHSLC research-quality hourly Newlyn CSV
- 분석 기간: 1999-08-04부터 1999-08-18까지
- 일식일: 1999-08-11
- 일식 시간대: NASA RP1398의 1999 total solar eclipse local circumstance 자료와 southwest England 경로를 기준으로 Newlyn 인근 시간을 사용

## 풍속

- 자료: Open-Meteo Historical Weather API
- 모델: ERA5
- 변수: `wind_speed_10m`
- 단위: m/s
- 시간대: UTC

## 계산 방식

- `sea_level_anomaly_m = sea_level_m - 같은 지역의 평상시 기간 평균 sea_level_m`
- `in_eclipse_window = 관측 시간 1시간 구간이 일식 시작-종료 시간대와 겹치면 true`
- 모델 A: 평상시 자료만 사용해 해수면 편차 기준 모델 학습
- 모델 B: 선택한 일식 분석 구간의 해수면 편차를 종속변수로 두고 다항회귀 수행
