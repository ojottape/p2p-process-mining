-- First look at the event log: size, period and activities.

-- Size and period
SELECT
    count(*)                AS events,
    count(DISTINCT case_id) AS cases,
    count(DISTINCT activity) AS activities,
    count(DISTINCT vendor)  AS vendors,
    min(ts)                 AS first_event,
    max(ts)                 AS last_event
FROM events;

-- Activities by frequency, with the share of cases that contain each one
SELECT
    activity,
    count(*)                                   AS events,
    count(DISTINCT case_id)                    AS cases,
    round(100.0 * count(DISTINCT case_id)
          / (SELECT count(DISTINCT case_id) FROM events), 1) AS pct_cases
FROM events
GROUP BY activity
ORDER BY events DESC;

-- Cases by item category (the four P2P matching flows)
SELECT
    item_category,
    count(DISTINCT case_id) AS cases
FROM events
GROUP BY item_category
ORDER BY cases DESC;
