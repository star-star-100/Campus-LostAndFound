from unicodedata import normalize

from sqlalchemy import select

from .models import SystemSetting


def normalized_title(title):
    title = "".join(char for char in normalize("NFKC", title).casefold() if char.isalnum())
    return title.replace("藍牙耳機", "无线耳机").replace("無線耳機", "无线耳机").replace("蓝牙耳机", "无线耳机")


def overlap(left, right):
    return len(left & right) / max(1, len(left | right))


def title_similarity(left, right):
    left, right = normalized_title(left), normalized_title(right)
    left_pairs = {left[index:index + 2] for index in range(len(left) - 1)}
    right_pairs = {right[index:index + 2] for index in range(len(right) - 1)}
    return max(overlap(left_pairs, right_pairs), 0.6 * overlap(set(left), set(right)))


def matching_weights(db):
    return {key.removeprefix("match."): value for key, value in db.execute(
        select(SystemSetting.key, SystemSetting.value).where(SystemSetting.key.startswith("match."))
    )}


def match_score(lost, found, weights):
    days = abs((found.occurred_at - lost.occurred_at).total_seconds()) / 86400
    score = (
        weights["base"]
        + weights["title"] * title_similarity(lost.title, found.title)
        + (weights["location"] if lost.location_id == found.location_id else 0)
        + weights["time"] * max(0, 1 - days / 10)
    )
    return min(100, round(score))
