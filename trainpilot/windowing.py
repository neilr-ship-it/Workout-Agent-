from __future__ import annotations

from datetime import timedelta

from trainpilot.domain import BusyBlock, TimeWindow


def inflate_busy_blocks(blocks: list[BusyBlock], buffer_minutes: int) -> list[BusyBlock]:
    delta = timedelta(minutes=buffer_minutes)
    return [BusyBlock(start=b.start - delta, end=b.end + delta) for b in blocks]


def merge_busy_blocks(blocks: list[BusyBlock]) -> list[BusyBlock]:
    if not blocks:
        return []
    ordered = sorted(blocks, key=lambda b: b.start)
    merged: list[BusyBlock] = [ordered[0]]
    for block in ordered[1:]:
        last = merged[-1]
        if block.start <= last.end:
            merged[-1] = BusyBlock(start=last.start, end=max(last.end, block.end))
        else:
            merged.append(block)
    return merged


def compute_free_windows(
    day_start,
    day_end,
    busy_blocks: list[BusyBlock],
    min_workout_minutes: int,
) -> list[TimeWindow]:
    merged = merge_busy_blocks(busy_blocks)
    windows: list[TimeWindow] = []
    cursor = day_start

    for block in merged:
        if block.end <= day_start:
            continue
        if block.start >= day_end:
            break

        block_start = max(block.start, day_start)
        block_end = min(block.end, day_end)

        if block_start > cursor:
            candidate = TimeWindow(start=cursor, end=block_start)
            if candidate.duration_minutes >= min_workout_minutes:
                windows.append(candidate)
        cursor = max(cursor, block_end)

    if cursor < day_end:
        candidate = TimeWindow(start=cursor, end=day_end)
        if candidate.duration_minutes >= min_workout_minutes:
            windows.append(candidate)

    return windows
