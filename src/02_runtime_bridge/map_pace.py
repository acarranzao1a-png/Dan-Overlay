"""Whether the player is only passing over maps.

Going fast through the song list, each map is left before its dan, its picture or
its song could be seen or heard.  Working them out all the same took more than two
cores, next to the game.  So the first map is worked out at once, as always, and
when the next ones come right behind it, what is heavy waits until the player stops
at one.  The name of the map never waits.

    PACE.hold(map_info)   seconds until this map is worth the work (0: now)
    PACE.passing          the selected map came right behind another one

Everyone who listens to MAP_CHANGED asks with the same map, in any order, and gets
the same answer.
"""

import threading
import time

PASSING_S = 0.7         # a map left before this was not looked at
HOLD_S = (0.22, 0.8)   # at least, at most


class MapPace:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._key = None
        self._at = self._until = float("-inf")
        self._gap = 0.0         # the last one, while passing
        self.passing = False

    def hold(self, map_info) -> float:
        # not by the file: tosu can name the new map before its path
        key = getattr(map_info, "md5", "") or getattr(map_info, "path", "") or ""
        now = self._clock()
        with self._lock:
            if key != self._key:
                gap, self._key, self._at = now - self._at, key, now
                was, self._gap, self.passing = self._gap, gap if gap < PASSING_S else 0.0, gap < PASSING_S
                # A little more than the player takes from one to the next.  Of the last
                # two: tosu tells the changes at uneven times
                self._until = now + min(HOLD_S[1], max(HOLD_S[0], was * 1.2, gap * 1.2)) if self.passing else now
            return max(0.0, self._until - now)


PACE = MapPace()
