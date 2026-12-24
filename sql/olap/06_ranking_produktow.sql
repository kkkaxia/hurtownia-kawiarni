-- Pytanie 3: Które produkty dają największy przychód i marżę w poszczególnych lokalach i porach dnia?
-- Operacja: funkcje okienkowe RANK i DENSE_RANK.
-- Cel: trzy najlepsze produkty w każdym lokalu i porze dnia według utargu i według marży oraz miejsca, w których listy się różnią.
WITH product_sales AS (
    SELECT l.store_name, t.part_of_day, t.part_of_day_sort, p.product_name,
           sum(f.net_amount) AS revenue, sum(f.margin_amount) AS margin
    FROM dw.fact_sales f
    JOIN dw.dim_location l USING (location_key)
    JOIN dw.dim_time t USING (time_key)
    JOIN dw.dim_product p USING (product_key)
    GROUP BY 1, 2, 3, 4
),
ranked AS (
    SELECT *,
           RANK()       OVER (PARTITION BY store_name, part_of_day ORDER BY revenue DESC) AS revenue_rank,
           DENSE_RANK() OVER (PARTITION BY store_name, part_of_day ORDER BY margin DESC)  AS margin_rank
    FROM product_sales
)
SELECT store_name, part_of_day, product_name, round(revenue, 0) AS revenue, round(margin, 0) AS margin,
       revenue_rank, margin_rank, (revenue_rank <= 3) <> (margin_rank <= 3) AS only_on_one_list
FROM ranked
WHERE revenue_rank <= 3 OR margin_rank <= 3
ORDER BY store_name, part_of_day_sort, revenue_rank;
