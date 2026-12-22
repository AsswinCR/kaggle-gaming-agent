"""Life log: remember what the coach knew before each full screen change (a game over, a new level or a menu).

The Qwen stack's coach keeps only its last 8 replies (JOURNAL_N), so in a 10-minute game with many restarts the
lessons of the early lives are lost. This log keeps one short line per full screen change. It never takes control:
it only adds lines to the coach's prompt.

    log = LifeLog()
    log.add(t, journal)     # at a screen change at game second t; journal is the agent's [(time, fields)]
    log.text()              # the block for the coach's prompt, '' while there is nothing to tell

Written for our learning project (Phase C). Pure Python, no dependencies.
"""
from __future__ import annotations

LIFE_N = 6                # entries kept per game
LIFE_CHARS = 150          # characters kept of the LEARNED text
LIFE_SCORE_CHARS = 24     # characters kept of the SCORE text (as the agent's own score readings)


def _latest(journal: list, key: str, limit: int) -> str:
    """The newest non-empty value of a field in the journal, on one line, cut to limit characters."""
    for _, fields in reversed(journal):
        value = ' '.join((fields.get(key) or '').split())
        if value and value != '?':
            return value if len(value) <= limit else value[:limit - 3] + '...'
    return ''


class LifeLog:
    def __init__(self) -> None:
        self.entries: list[tuple[float, str, str]] = []      # (game seconds, score, learned)

    def add(self, t: float, journal: list) -> None:
        score = _latest(journal, 'SCORE', LIFE_SCORE_CHARS)
        learned = _latest(journal, 'LEARNED', LIFE_CHARS)
        if not score and not learned:
            return                                           # the coach has said nothing yet
        if self.entries and self.entries[-1][1:] == (score, learned):
            return                                           # a second change with nothing new to tell
        self.entries.append((t, score, learned))
        del self.entries[:-LIFE_N]

    def text(self) -> str:
        if not self.entries:
            return ''
        rows = []
        for t, score, learned in self.entries:
            parts = ([f'score {score}'] if score else []) + ([f'learned: {learned}'] if learned else [])
            rows.append(f't={t:.0f}s: ' + ' | '.join(parts))
        return 'LIFE LOG (what happened before each full screen change, oldest first):\n' + '\n'.join(rows)
