# 일식 시간대 해수면 편차 분석 프로그램

## 실행 파일

- 분석 앱: `eclipse_analysis_app.html`
- 제작 계획서: `eclipse_sea_level_analysis_plan.html`

## 데이터 생성

번들 Python으로 아래 명령을 실행하면 외부 자료를 다시 받아 `data/eclipse_data.js`와
`data/eclipse_analysis_data.json`을 생성한다.
자료는 프로그램이 공개 출처에서 자동으로 찾고 내려받도록 구성되어 있으므로 별도 수동 입력이 필요 없다.

```powershell
& 'C:\Users\m0109\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' 'prepare_eclipse_data.py'
```

## 분석 구조

1. Charleston은 NOAA CO-OPS `8665530 Charleston, SC`를 대표 관측소로 사용한다.
2. Cornwall은 장기 조위 자료가 있는 UHSLC `294 Newlyn`을 대표 관측소로 사용한다.
3. 일식 시작-종료 시간대와 겹치는 시간 행을 `in_eclipse_window = true`로 표시한다.
4. 해수면 편차는 같은 지역의 평상시 기간 평균 해수면을 뺀 값으로 계산한다.
5. 모델 A는 평상시 자료로 학습하고, 일식 시간대의 평상시 예측값을 만든다.
6. 모델 B는 선택한 일식 분석 구간의 `sea_level_anomaly`를 종속변수로 두고 다항회귀를 수행한다.

## 자료 출처

- Charleston 해수면: NOAA CO-OPS API
- Cornwall/Newlyn 해수면: UHSLC hourly Newlyn CSV
- 풍속: Open-Meteo Historical Weather API, ERA5 `wind_speed_10m`
- Charleston 일식 시간: 2017 일식 지역별 local circumstance table
- Cornwall 일식 시간: NASA RP1398의 1999 일식 local circumstance 및 southwest England 경로 자료 기준

## 주의

엄격한 일식 시작-종료 시간대만 사용하면 시간 자료가 8행뿐이다. 따라서 2차 또는 3차 다항회귀는
과적합 위험이 크다. 앱에서 `일식이 있었던 하루 전체` 구간을 선택하면 더 많은 행으로 비교할 수 있다.
