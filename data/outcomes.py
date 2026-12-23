"""Forward labels for training and retrospective evaluation only."""


def outcome(history, week):
    """Both of the next two assignments are missing or below 60/100."""
    future = [w for w in history if week < w.week <= week + 2]
    if [w.week for w in future] != [week + 1, week + 2]:
        raise ValueError("Two complete follow-up weeks are required.")
    return all(w.score is None or w.score < 60 for w in future)
