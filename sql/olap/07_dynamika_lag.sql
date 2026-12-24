-- Pytanie 5: Jak dzień tygodnia, sezon i pogoda wpływają na dzienny utarg lokali?
-- Operacja: funkcje okienkowe LAG, średnia krocząca 7 dni i suma narastająca.
-- Cel: zmiana utargu miesiąc do miesiąca i rok do roku oraz najwyższa średnia krocząca w miesiącu.
WITH daily AS (
    SELECT d.full_date, d.year, d.month, d.year_month, coalesce(sum(f.net_amount), 0) AS revenue
    FROM dw.dim_date d LEFT JOIN dw.fact_sales f USING (date_key)
    WHERE d.date_key > 0
    GROUP BY 1, 2, 3, 4
),
smoothed AS (
    SELECT *, avg(revenue) OVER (ORDER BY full_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS moving_avg_7
    FROM daily
),
monthly AS (
    SELECT year, month, year_month, sum(revenue) AS revenue, max(moving_avg_7) AS best_week_avg
    FROM smoothed GROUP BY 1, 2, 3
)
SELECT year_month, round(revenue, 0) AS revenue,
       round(100 * (revenue / LAG(revenue) OVER w - 1), 1) AS month_change_pct,
       round(100 * (revenue / LAG(revenue, 12) OVER w - 1), 1) AS year_change_pct,
       round(best_week_avg, 0) AS best_7_day_avg,
       round(sum(revenue) OVER (PARTITION BY year ORDER BY month), 0) AS revenue_ytd
FROM monthly
WINDOW w AS (ORDER BY year_month)
ORDER BY year_month;
