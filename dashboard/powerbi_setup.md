# Power BI dashboard — how it is built

File: `dashboard/Almaty_PM25_dashboard.pbix` (Power BI Desktop). Data: the CSV files in `dashboard/data/`,
written by `notebooks/03_forecast_model.ipynb` (section 7).

## If the CSVs move (open on another computer)
Home → **Transform data** → select the query **DataFolder** → replace the text with the new path of
`dashboard/data/` (keep the trailing backslash) → **Close & Apply**.

## Power Query (M)
All files are read as UTF-8 and typed with the **en-US** culture, so decimals with a dot are parsed
correctly even on a computer with a Russian/Kazakh locale (decimal comma).

### DataFolder (text parameter)
```m
"C:\path\to\almaty-pm25-data-story\dashboard\data\" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
```

### daily_city
```m
let
    Source = Csv.Document(File.Contents(DataFolder & "daily_city.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"date_local", type date}, {"year", Int64.Type}, {"month", Int64.Type}, {"weekend", type logical},
        {"in_common_window", type logical}, {"pm25_mean", type number}, {"pm25_max", type number},
        {"pm25_valid_hours", Int64.Type}, {"aqi_order", type number}, {"above_who", type logical},
        {"alert_day", type logical}, {"temp_mean", type number}, {"temp_min", type number},
        {"wind_mean", type number}, {"blh_mean", type number}, {"rh_mean", type number},
        {"precip_sum", type number}, {"snow_sum", type number}, {"pressure_mean", type number},
        {"cams_pm25", type number}}, "en-US")
in
    Typed
```

### hourly_profile
```m
let
    Source = Csv.Document(File.Contents(DataFolder & "hourly_profile.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"month", Int64.Type}, {"hour_local", Int64.Type},
        {"pm25_mean", type number}, {"hours", Int64.Type}}, "en-US")
in
    Typed
```

### forecast_almaty
```m
let
    Source = Csv.Document(File.Contents(DataFolder & "forecast_almaty.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"date_local", type date}, {"actual", type number},
        {"persistence", type number}, {"climatology", type number}, {"cams", type number}, {"ridge", type number},
        {"gbm_no_weather", type number}, {"gbm", type number}, {"n_train", Int64.Type}, {"heating", type logical},
        {"residual", type number}, {"log_ratio", type number}, {"anomaly", type logical},
        {"alert_observed", type logical}, {"alert_forecast", type logical}}, "en-US")
in
    Typed
```

### model_metrics
```m
let
    Source = Csv.Document(File.Contents(DataFolder & "model_metrics.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"MAE", type number}, {"RMSE", type number}, {"R2", type number},
        {"alert_precision", type number}, {"alert_recall", type number}, {"alert_F1", type number},
        {"skill_vs_persistence_%", type number}}, "en-US")
in
    Typed
```

## DAX measures
```dax
Avg PM2.5 = AVERAGE ( daily_city[pm25_mean] )
Valid days = COUNT ( daily_city[pm25_mean] )
% days above WHO = DIVIDE ( CALCULATE ( COUNTROWS ( daily_city ), daily_city[above_who] = TRUE () ), [Valid days] )
% alert days = DIVIDE ( CALCULATE ( COUNTROWS ( daily_city ), daily_city[alert_day] = TRUE () ), [Valid days] )
Worst day PM2.5 = MAX ( daily_city[pm25_mean] )
x WHO guideline = DIVIDE ( [Avg PM2.5], 15 )
Model MAE = AVERAGEX ( forecast_almaty, ABS ( forecast_almaty[actual] - forecast_almaty[gbm] ) )
Persistence MAE = AVERAGEX ( forecast_almaty, ABS ( forecast_almaty[actual] - forecast_almaty[persistence] ) )
Alert recall = DIVIDE ( CALCULATE ( COUNTROWS ( forecast_almaty ), forecast_almaty[outcome] = "hit" ),
                        CALCULATE ( COUNTROWS ( forecast_almaty ), forecast_almaty[alert_observed] = TRUE () ) )
Alert precision = DIVIDE ( CALCULATE ( COUNTROWS ( forecast_almaty ), forecast_almaty[outcome] = "hit" ),
                           CALCULATE ( COUNTROWS ( forecast_almaty ), forecast_almaty[alert_forecast] = TRUE () ) )
```

## Pages
1. **Overview — how polluted?** slicers (city, season, heating year), KPI cards (average PM2.5, × WHO,
   % days above WHO, % alert days, worst day), daily PM2.5 by city, AQI-category share by city.
2. **When & why — Almaty** month × hour heat-map (matrix with colour scale), average PM2.5 by month and
   city, temperature vs PM2.5 scatter.
3. **Forecast & alerts** observed vs forecast vs CAMS, KPI cards (model MAE, persistence MAE, alert
   recall, precision), outcome breakdown, model comparison table.
