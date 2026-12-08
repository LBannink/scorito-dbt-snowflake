-- Football analytics database schema
-- Run in pgAdmin Query Tool against the 'football' database

CREATE TABLE IF NOT EXISTS player_match_stats (
    id              SERIAL PRIMARY KEY,
    competition     TEXT NOT NULL,
    season          TEXT NOT NULL,
    date            DATE,
    round           TEXT,
    home_team       TEXT,
    away_team       TEXT,
    player          TEXT NOT NULL,
    team            TEXT,
    position        TEXT,
    minutes         INTEGER,
    goals           INTEGER DEFAULT 0,
    assists         INTEGER DEFAULT 0,
    shots           INTEGER DEFAULT 0,
    shots_on_target INTEGER DEFAULT 0,
    yellow_cards    INTEGER DEFAULT 0,
    red_cards       INTEGER DEFAULT 0,
    xg              NUMERIC(5,2),
    xag             NUMERIC(5,2)
);

CREATE TABLE IF NOT EXISTS scorito_prices (
    player          TEXT PRIMARY KEY,
    price           NUMERIC(6,1),
    team            TEXT,
    position        TEXT,
    team_id         INTEGER
);

CREATE TABLE IF NOT EXISTS squads (
    competition     TEXT NOT NULL,
    season          TEXT NOT NULL,
    team            TEXT NOT NULL,
    player          TEXT NOT NULL,
    position        TEXT,
    PRIMARY KEY (competition, season, player)
);

CREATE TABLE IF NOT EXISTS user_teams (
    username        TEXT NOT NULL,
    player          TEXT NOT NULL,
    added_at        TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (username, player)
);

-- App user
GRANT ALL ON player_match_stats TO football_app;
GRANT ALL ON scorito_prices      TO football_app;
GRANT ALL ON squads              TO football_app;
GRANT ALL ON user_teams          TO football_app;
GRANT USAGE, SELECT ON SEQUENCE player_match_stats_id_seq TO football_app;
