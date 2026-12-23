-- Synthetic records only. One course and one due assignment per learner per week.
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS students (
    student_id TEXT PRIMARY KEY NOT NULL,
    course TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'synthetic' CHECK (source = 'synthetic')
);

CREATE TABLE IF NOT EXISTS observations (
    student_id TEXT NOT NULL REFERENCES students(student_id),
    week INTEGER NOT NULL CHECK (week BETWEEN 1 AND 14),
    logins INTEGER NOT NULL CHECK (logins >= 0),
    minutes INTEGER NOT NULL CHECK (minutes >= 0),
    attended INTEGER NOT NULL CHECK (attended BETWEEN 0 AND 2),
    submission TEXT NOT NULL CHECK (submission IN ('on time', 'late', 'missed')),
    score INTEGER CHECK (score BETWEEN 0 AND 100),
    CHECK ((submission = 'missed') = (score IS NULL)),
    PRIMARY KEY (student_id, week)
);

CREATE TABLE IF NOT EXISTS contacts (
    student_id TEXT NOT NULL,
    week INTEGER NOT NULL,
    action TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('Email', 'Phone', 'In person', 'Video')),
    contacted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, week),
    FOREIGN KEY (student_id, week) REFERENCES observations(student_id, week)
);
