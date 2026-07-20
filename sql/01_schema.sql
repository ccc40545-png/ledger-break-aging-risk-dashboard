-- Schema: two independent feeds that should reconcile trade-for-trade.
-- risk_booking_system = Controllers' internal risk book (system of record)
-- source_factory       = upstream trade/settlement factory feed

DROP TABLE IF EXISTS risk_booking_system;
CREATE TABLE risk_booking_system (
    trade_id     TEXT PRIMARY KEY,
    trade_date   TEXT NOT NULL,
    asset_class  TEXT NOT NULL,
    desk         TEXT NOT NULL,
    currency     TEXT NOT NULL,
    notional     REAL NOT NULL,
    dr_cr        TEXT NOT NULL CHECK (dr_cr IN ('Dr','Cr'))
);

DROP TABLE IF EXISTS source_factory;
CREATE TABLE source_factory (
    trade_id     TEXT PRIMARY KEY,
    trade_date   TEXT NOT NULL,
    asset_class  TEXT NOT NULL,
    desk         TEXT NOT NULL,
    currency     TEXT NOT NULL,
    notional     REAL NOT NULL,
    dr_cr        TEXT NOT NULL CHECK (dr_cr IN ('Dr','Cr'))
);
