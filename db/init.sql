CREATE TABLE tasks (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title varchar(160) NOT NULL
);

-- The API gets a separate login without database administration privileges.
\getenv api_password POSTGRES_PASSWORD
CREATE ROLE task_api LOGIN PASSWORD :'api_password';
ALTER ROLE postgres PASSWORD NULL;
GRANT SELECT, INSERT ON tasks TO task_api;
GRANT USAGE ON SEQUENCE tasks_id_seq TO task_api;
