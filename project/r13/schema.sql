PRAGMA foreign_keys=ON;
CREATE TABLE source(id TEXT PRIMARY KEY,url TEXT,path TEXT,sha256 TEXT,description TEXT);
CREATE TABLE jurisdiction(code TEXT PRIMARY KEY,name TEXT,kind TEXT,region TEXT);
CREATE TABLE observation(id INTEGER PRIMARY KEY,receiver TEXT NOT NULL,geography TEXT,geo_basis TEXT NOT NULL,period TEXT NOT NULL,period_type TEXT NOT NULL,category TEXT NOT NULL,event TEXT NOT NULL,unit TEXT NOT NULL,value INTEGER,source TEXT REFERENCES source(id),locator TEXT NOT NULL,quality TEXT NOT NULL);
CREATE INDEX observed_series ON observation(receiver,period,geography,category);
CREATE TABLE account(id TEXT PRIMARY KEY,receiver TEXT,payer TEXT,year INTEGER,start TEXT,end TEXT,period_type TEXT,category TEXT,scope TEXT,fee_type TEXT,event TEXT,currency TEXT,amount REAL,method TEXT,source TEXT REFERENCES source(id),locator TEXT,formula TEXT,precision TEXT);
CREATE TABLE legacy_flow(id TEXT PRIMARY KEY,payer TEXT,receiver TEXT,year INTEGER,category TEXT,visa_type TEXT,currency TEXT,amount REAL,cny REAL,method TEXT,geo_basis TEXT,decision TEXT,zero_basis TEXT,evidence TEXT);
CREATE INDEX legacy_routes ON legacy_flow(year,payer,receiver);
CREATE TABLE coverage(receiver TEXT,year INTEGER,category TEXT,legacy_status TEXT,source_ids TEXT,scope_known INTEGER,strict_eligible INTEGER,reason TEXT,PRIMARY KEY(receiver,year,category));
CREATE TABLE tariff_scenario(receiver TEXT,payer_label TEXT,year INTEGER,period_type TEXT,visa_class TEXT,issued INTEGER,currency TEXT,low REAL,high REAL,formula TEXT,tariff_sources TEXT,quantity_source TEXT,locator TEXT);
CREATE TABLE research_check(name TEXT PRIMARY KEY,observed TEXT,expected TEXT,passed INTEGER);
CREATE VIEW annual_bilateral_r12 AS SELECT year,payer,receiver,count(*) components,sum(cny) legacy_modeled_cny FROM legacy_flow GROUP BY year,payer,receiver;
CREATE VIEW native_fixed_panel AS SELECT * FROM account WHERE period_type='calendar_year' AND method='official_receipts';
CREATE VIEW annual_bilateral_verified AS SELECT year,payer,receiver,scope,category,event,currency,amount,method,id FROM account WHERE period_type='calendar_year';

CREATE TABLE account_version(account_id TEXT REFERENCES account(id), source TEXT REFERENCES source(id),page INTEGER,raw_value TEXT,amount REAL,edition INTEGER,selected INTEGER,PRIMARY KEY(account_id,edition));
CREATE TABLE fee_schedule(receiver TEXT,effective TEXT,section TEXT,raw_class TEXT,previous_label TEXT,amount REAL,currency TEXT,source TEXT REFERENCES source(id),locator TEXT,PRIMARY KEY(source,locator));
CREATE VIEW selected_observation AS
SELECT * FROM observation WHERE source NOT IN ('ca_tr-intake','ca_tr-processed','uk_entry_clearance_jun2026');
CREATE VIEW observation_year AS SELECT o.*,
CASE WHEN period_type='US_fiscal_year' THEN cast(substr(period,3,4) as INTEGER)
 WHEN period_type IN ('AU_fiscal_year','NZ_fiscal_year') THEN cast(substr(period,1,4) as INTEGER)+1
 ELSE cast(substr(period,1,4) as INTEGER) END AS report_year FROM selected_observation o;
CREATE VIEW strict_bilateral AS SELECT * FROM account WHERE payer!='UNK' AND period_type='calendar_year'
 AND method='statutory_zero' AND amount=0 AND start=printf('%04d-01-01',year) AND end=printf('%04d-12-31',year);
CREATE VIEW global_core_matrix AS
SELECT y.year,p.code AS payer,r.code AS receiver, 'all_offshore_core' AS scope,
 CAST(NULL AS REAL) AS cny, 'unknown_full_route' AS status
 FROM (SELECT DISTINCT year FROM coverage)y CROSS JOIN jurisdiction p CROSS JOIN jurisdiction r
 WHERE p.kind='country_or_jurisdiction' AND r.kind='country_or_jurisdiction' AND p.code<>r.code;
CREATE VIEW route_evidence AS SELECT payer, receiver,year,scope,category,fee_type,event,currency,amount,method,source,locator,formula,precision FROM account WHERE payer!='UNK';

CREATE INDEX observation_revision_lookup ON observation(source,geography,event,period,category);
