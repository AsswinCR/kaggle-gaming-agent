"""Score tracker: turn the coach's free-text SCORE line into numbers, and link each plan to what the score did.

The Qwen stack's coach writes a line like "SCORE: $3,920" or "SCORE: score 120, level 2" every ~15 s, but the
agent only echoes those strings back. Nothing tells the coach or the fast actor whether the score is rising, or
which plan raised it. This tracker adds that information. It never takes control: it only adds lines to prompts.

    tracker = ScoreTracker()
    tracker.add(el, fields)                 # after each coach reply: fields has SCORE and PLAN
    tracker.coach_line(el)                  # for the coach's prompt: trend + which plans raised the score
    tracker.actor_line()                    # for the actor's prompt: trend + the plan that worked best

Written for our learning project (Phase A, docs/JOURNAL.md entry 31). Pure Python, no dependencies.
"""
from __future__ import annotations

import re

_NUM = re.compile(r'(-?\d[\d,]*(?:\.\d+)?)\s*([kKmM])?(?![\d.])')
_AFTER_WORD = re.compile(r'(?:score|points?|pts|money|cash|gold|coins?|\$)\s*[:=]?\s*\$?\s*'
                         r'(-?\d[\d,]*(?:\.\d+)?)\s*([kKmM])?', re.I)
PLAN_CHARS = 140          # how much of a plan's text to quote back
LEDGER_N = 5              # how many past plans to show the coach


def parse_score(text: str) -> float | None:
    """The score in a SCORE line: the number after a score word if there is one, else the first number."""
    if not text or text.strip() in ('?', '-', 'none', 'unknown'):
        return None
    m = _AFTER_WORD.search(text) or _NUM.search(text)
    if not m:
        return None
    try:
        value = float(m.group(1).replace(',', ''))
    except ValueError:
        return None
    return value * {'k': 1e3, 'm': 1e6}.get((m.group(2) or '').lower(), 1)


def _fmt(v: float) -> str:
    return f'{v:,.0f}' if abs(v) >= 100 or v == int(v) else f'{v:,.2f}'


class ScoreTracker:
    def __init__(self) -> None:
        self.history: list[tuple[float, float]] = []                # (game seconds, score)
        self.plans: list[tuple[float, str, float | None]] = []     # (time, plan, score when it was given)
        self.ledger: list[tuple[str, float]] = []                   # (plan, score change while it ran)

    def add(self, el: float, fields: dict) -> None:
        value = parse_score(fields.get('SCORE', ''))
        if value is not None:
            if self.plans and self.plans[-1][2] is not None:        # close the previous plan's account
                _, plan, start = self.plans[-1]
                self.ledger.append((plan, value - start))
                del self.ledger[:-LEDGER_N * 4]
            self.history.append((el, value))
            del self.history[:-200]
        plan = (fields.get('PLAN') or '').strip()
        if plan:
            self.plans.append((el, plan[:PLAN_CHARS], value))
            del self.plans[:-20]

    @property
    def best(self) -> float | None:
        return max((v for _, v in self.history), default=None)

    def _trend(self, el: float | None = None) -> str:
        if not self.history:
            return ''
        t_now, now = self.history[-1]
        older = [v for t, v in self.history if t <= t_now - 10]
        parts = [f'Score: now {_fmt(now)}']
        if el is not None:
            parts[0] += f' (read {max(0.0, el - t_now):.0f} s ago)'
        if older:
            change = now - older[-1]
            parts.append(f'{"+" if change >= 0 else ""}{_fmt(change)} since your reading before that')
        parts.append(f'best this game {_fmt(self.best)}')
        flat = [v for t, v in self.history if t >= t_now - 45]
        if len(flat) >= 3 and max(flat) == min(flat):
            parts.append('it has not changed for 45 s or more: the current plan is not scoring')
        return ', '.join(parts) + '.'

    def coach_line(self, el: float) -> str:
        """Trend plus the score change during each recent plan, for the coach."""
        lines = [self._trend(el)] if self.history else []
        if self.ledger:
            rows = [f'  [{"+" if d >= 0 else ""}{_fmt(d)}] {p}' for p, d in self.ledger[-LEDGER_N:]]
            lines.append('Your recent PLANs, oldest first, with how the score changed while each one ran '
                         '(keep what raised it, drop what did not):\n' + '\n'.join(rows))
        return '\n'.join(lines)

    def actor_line(self) -> str:
        """Trend plus the plan that raised the score most, for the fast actor."""
        if not self.history:
            return ''
        line = self._trend()
        good = [(d, p) for p, d in self.ledger if d > 0]
        if good:
            d, p = max(good)
            line += f' The tactic that raised it most (+{_fmt(d)}): {p}'
        return line

    def summary(self) -> str:
        """One line for the notebook log at the end of a game."""
        if not self.history:
            return 'no score read'
        return (f'{len(self.history)} readings, last {_fmt(self.history[-1][1])}, best {_fmt(self.best)}, '
                f'{sum(1 for _, d in self.ledger if d > 0)}/{len(self.ledger)} plans raised it')
