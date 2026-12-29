# stage_marks.py -- the counts of a marathon at the end of each stage.
#
# The page used to be the only one that knew them.  If it lost the play half-way
# (OBS reloads its page, tosu says "menu" or "no score" for a moment, the skin is
# changed), the stages already over could not be told apart any more: only the
# last one had a result at the end.  Here they are kept while the program runs, and
# every report of the play carries them ("marks"), so a page picks them up again.

from __future__ import annotations

import time

FAR = 40            # judgements: a report this late does not say how the stage ended
SAME_PLAY_S = 10.0  # counts that come back within this were never a new play


def totals(hits: dict) -> tuple[int, int, int]:
    """Judgements so far, what they are worth as ScoreV1 counts them, and how many are
    rainbow 300s (worth more in ScoreV2 and osu!lazer)."""
    n = {k: int(hits.get(k, 0) or 0) for k in ("geki", "300", "katu", "100", "50", "0")}
    return sum(n.values()), 300 * (n["geki"] + n["300"]) + 200 * n["katu"] + 100 * n["100"] + 50 * n["50"], n["geki"]


class _Play:
    def __init__(self, stages: int):
        self.n = self.w = 0
        self.ms = -1e9
        self.marks: list = [None] * stages      # [judgements, worth, rainbows], or False: it was not seen


class StageMarks:

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._md5 = None
        self._ends: tuple[list, list] = ([], [])        # as ScoreV1 and as ScoreV2 / lazer count notes
        self._play = _Play(0)
        self._before = None                             # (when, the play before the counts went down)

    def course(self, data: dict) -> None:
        """The chart's timeline.  The same one again changes nothing."""
        if not data.get("available") or not data.get("marathon"):
            return                                      # another map: feed() goes by its md5
        ends = ([], [])
        for stage in data.get("stages") or []:
            for out, key in zip(ends, ("n", "n_lazer")):
                out.append((out[-1] if out else 0) + int(stage.get(key) or 0))
        if data.get("md5") == self._md5 and ends == self._ends:
            return
        self._md5, self._ends = data.get("md5"), ends
        self._play, self._before = _Play(len(ends[0])), None

    def feed(self, data: dict) -> list | None:
        """One report of the play -> its marks, or None if there is nothing to say."""
        state, count = data.get("game_state"), len(self._ends[0])
        if count < 2 or state not in (2, 7) or (data.get("md5") and data["md5"] != self._md5):
            return None
        hits = data.get("hits")
        if hits:
            self._count(*totals(hits), float(data.get("ms") or 0), state == 7,
                        self._ends[1 if data.get("score_v2", data.get("lazer")) else 0])
        marks = self._play.marks
        return [m or None for m in marks] if any(marks) else None

    def _count(self, n, w, best, ms, ended, ends):
        play = self._play
        if ended:                                       # its results; or another score, opened from the menu
            if not 0 <= n - play.n <= FAR:
                return
        elif n < play.n:
            if ms > play.ms - 50:
                return                                  # an empty score for a moment
            self._before, self._play = (self._clock(), play), _Play(len(ends))
            play = self._play
        elif self._before and n - play.n > FAR:
            when, old = self._before
            if self._clock() - when < SAME_PLAY_S and n >= old.n and w >= old.w:
                self._before, self._play = None, old    # it went on all the time
                play = old
        for k, end in enumerate(ends):
            if n < end:
                break
            if play.marks[k] is None:
                play.marks[k] = [n, w, best] if n - end <= FAR else False
        play.n, play.w = n, w
        if not ended:
            play.ms = ms
