-- =====================================================================
-- RECONCILIATION QUERY SET
-- Mirrors how Controllers reconciles the risk booking system against
-- source factory feeds: find what's missing on each side, then find
-- what's present on both sides but doesn't agree.
-- =====================================================================

-- 1. Trades present in the risk book but missing from the source factory
SELECT rb.trade_id, rb.asset_class, rb.desk, rb.notional, rb.trade_date,
       'missing_in_factory' AS break_type
FROM risk_booking_system rb
LEFT JOIN source_factory sf ON rb.trade_id = sf.trade_id
WHERE sf.trade_id IS NULL;

-- 2. Trades present in the source factory but missing from the risk book
SELECT sf.trade_id, sf.asset_class, sf.desk, sf.notional, sf.trade_date,
       'missing_in_riskbook' AS break_type
FROM source_factory sf
LEFT JOIN risk_booking_system rb ON sf.trade_id = rb.trade_id
WHERE rb.trade_id IS NULL;

-- 3. Trades present on both sides with a notional (amount) mismatch beyond a
--    materiality tolerance of 0.5%
SELECT rb.trade_id, rb.asset_class, rb.desk,
       rb.notional AS riskbook_notional,
       sf.notional AS factory_notional,
       ROUND(ABS(rb.notional - sf.notional), 2) AS abs_diff,
       'amount_mismatch' AS break_type
FROM risk_booking_system rb
JOIN source_factory sf ON rb.trade_id = sf.trade_id
WHERE ABS(rb.notional - sf.notional) > (0.005 * rb.notional);

-- 4. Trades present on both sides with a trade date mismatch
SELECT rb.trade_id, rb.asset_class, rb.desk,
       rb.trade_date AS riskbook_date,
       sf.trade_date AS factory_date,
       'date_mismatch' AS break_type
FROM risk_booking_system rb
JOIN source_factory sf ON rb.trade_id = sf.trade_id
WHERE rb.trade_date <> sf.trade_date;

-- 5. Trades present on both sides with a Dr/Cr sign flip
--    (the classic "Dr/Cr perspective" break — same root cause pattern as
--    the opening-balance mismatch on the TallyPrime bank reconciliation)
SELECT rb.trade_id, rb.asset_class, rb.desk,
       rb.dr_cr AS riskbook_side,
       sf.dr_cr AS factory_side,
       'dr_cr_flip' AS break_type
FROM risk_booking_system rb
JOIN source_factory sf ON rb.trade_id = sf.trade_id
WHERE rb.dr_cr <> sf.dr_cr;

-- 6. Summary: total notional at risk, grouped by asset class
--    (feeds the "risk indicator" view of the dashboard)
SELECT asset_class, COUNT(*) AS break_count, ROUND(SUM(notional), 2) AS notional_at_risk
FROM (
    SELECT rb.trade_id, rb.asset_class, rb.notional
    FROM risk_booking_system rb
    LEFT JOIN source_factory sf ON rb.trade_id = sf.trade_id
    WHERE sf.trade_id IS NULL
    UNION ALL
    SELECT sf.trade_id, sf.asset_class, sf.notional
    FROM source_factory sf
    LEFT JOIN risk_booking_system rb ON sf.trade_id = rb.trade_id
    WHERE rb.trade_id IS NULL
) all_breaks
GROUP BY asset_class
ORDER BY notional_at_risk DESC;
