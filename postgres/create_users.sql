-- Creates the collector's and the reports' database users.
-- Postgres's image runs this once, when it first creates the database.
-- Source: https://hub.docker.com/_/postgres#user-content-initialization-scripts

-- Source: https://www.postgresql.org/docs/18/app-psql.html#APP-PSQL-META-COMMAND-GETENV
-- Source: https://www.postgresql.org/docs/18/app-psql.html#APP-PSQL-INTERPOLATION
-- psql reads each password from the environment, and :'name' quotes it
\getenv collector CCLOG_COLLECTOR_PASSWORD
\getenv reports CCLOG_REPORTS_PASSWORD

CREATE ROLE cclog_collector LOGIN PASSWORD :'collector';
CREATE ROLE cclog_reports LOGIN PASSWORD :'reports';
