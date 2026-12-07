"""Backtracking scheduler implementing the rules in references/scheduling_rules.md."""
from collections import defaultdict


def pieces_for(hours):
    """Split weekly hours into blocks: 2-hour blocks, plus one 1-hour block if odd.
    3 -> [2,1]; 4 -> [2,2]; 2 -> [2]; 1 -> [1]."""
    if hours <= 0:
        return []
    if hours == 1:
        return [1]
    out = [2] * (hours // 2)
    if hours % 2:
        out.append(1)
    return out


def usable_runs(cfg):
    """Groups of consecutive usable periods. A block must lie inside one run, so it never crosses lunch."""
    blocked = set(cfg["excluded_periods"]) | set(cfg["lunch_periods"])
    usable = [p for p in range(1, 11) if p not in blocked]
    runs, cur = [], []
    for p in usable:
        if cur and p == cur[-1] + 1:
            cur.append(p)
        else:
            if cur:
                runs.append(cur)
            cur = [p]
    if cur:
        runs.append(cur)
    return runs


def build_items(subjects, cfg, nm):
    items = []
    for sec in cfg["sections"]:
        for s in subjects:
            code = s["code"]
            is_lab = code.upper().endswith("L")
            needs_room = is_lab and code not in cfg["lab_subject_codes_without_room"]
            pieces = pieces_for(s["hours"])
            for k, length in enumerate(pieces):
                items.append({
                    "sec": sec, "code": code, "name": s["name"],
                    "faculty": s["faculty"][sec], "canon": nm.canon(s["faculty"][sec]),
                    "length": length, "needs_room": needs_room,
                    "piece": k, "pieces": len(pieces),
                })
    # Lab sessions first (most constrained), then 2-hour blocks, then 1-hour blocks.
    items.sort(key=lambda it: (0 if it["needs_room"] else 1, -it["length"], it["sec"], it["code"], it["piece"]))
    return items


class Solver:
    def __init__(self, items, cfg, blocked):
        self.items = items
        self.cfg = cfg
        self.days = cfg["days"]
        self.labs = cfg["lab_order"]
        self.runs = usable_runs(cfg)
        self.fac_busy = set(blocked)          # (faculty_canon, day, period) already taken
        self.sec_busy = set()                 # (section, day, period)
        self.lab_busy = set()                 # (lab, day, period)
        self.group_days = defaultdict(set)    # (section, code) -> days already used
        self.sec_day_hours = defaultdict(int) # (section, day) -> hours already placed
        self.placements = []
        self.steps = 0

    def spans(self, length):
        out = []
        for run in self.runs:
            for i in range(len(run) - length + 1):
                out.append(tuple(run[i:i + length]))
        return out

    def candidates(self, it):
        res = []
        for d in self.days:
            if d in self.group_days[(it["sec"], it["code"])]:
                continue  # same subject may not repeat on the same day order for a class
            for span in self.spans(it["length"]):
                if any((it["sec"], d, p) in self.sec_busy for p in span):
                    continue
                if any((it["canon"], d, p) in self.fac_busy for p in span):
                    continue
                labs = self.labs if it["needs_room"] else [None]
                for li, lab in enumerate(labs):
                    if lab and any((lab, d, p) in self.lab_busy for p in span):
                        continue
                    # Lab priority first ("first lab first"), then balance load across day orders, then time.
                    key = (li, self.sec_day_hours[(it["sec"], d)], d, span[0])
                    res.append((key, d, span, lab))
        res.sort(key=lambda x: x[0])
        return res

    def _apply(self, it, d, span, lab):
        for p in span:
            self.sec_busy.add((it["sec"], d, p))
            self.fac_busy.add((it["canon"], d, p))
            if lab:
                self.lab_busy.add((lab, d, p))
        self.group_days[(it["sec"], it["code"])].add(d)
        self.sec_day_hours[(it["sec"], d)] += len(span)
        self.placements.append({"sec": it["sec"], "code": it["code"], "name": it["name"],
                                "faculty": it["faculty"], "canon": it["canon"],
                                "day": d, "periods": list(span), "lab": lab})

    def _undo(self, it, d, span, lab):
        for p in span:
            self.sec_busy.discard((it["sec"], d, p))
            self.fac_busy.discard((it["canon"], d, p))
            if lab:
                self.lab_busy.discard((lab, d, p))
        self.group_days[(it["sec"], it["code"])].discard(d)
        self.sec_day_hours[(it["sec"], d)] -= len(span)
        self.placements.pop()

    def solve(self, i=0):
        if i == len(self.items):
            return True
        it = self.items[i]
        for _, d, span, lab in self.candidates(it):
            self.steps += 1
            if self.steps > self.cfg["search_limit"]:
                raise RuntimeError("Search limit exceeded; the rules may be infeasible as configured.")
            self._apply(it, d, span, lab)
            if self.solve(i + 1):
                return True
            self._undo(it, d, span, lab)
        return False
