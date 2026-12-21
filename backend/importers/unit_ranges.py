"""Find where each unit starts and ends in a book from the text of its page footers.

Footers look like "14 Unit 1 • Hello" or "Unit 1 • Hello 15". OCR misses some of them:
text on photos, a unit's opening page (in some books its footer has only the page
number) and a unit's last page (a "Go online / Workbook" banner). Pure functions;
importers/unit_pages.py does the OCR and the database work.
"""
import re
from collections import Counter
from difflib import SequenceMatcher
from typing import Callable

# "Unit" as OCR reads it ("Unit 1", "Unit1", "Umit 1", "Unlt 1"), the unit number and the
# rest of the line (the unit title and, on odd pages, the page number).
FOOTER_UNIT = re.compile(r"\bU[nm][il1|!]t\s*(\d{1,2})\b(.*)")
# Footer words of pages that never open a unit: front matter and the end-of-unit banner.
NOT_A_START = re.compile(r"\b(videos|overview|contents|workbook|online|progress|study)\b")
PHRASE_MATCH = 0.8  # similarity needed between a unit title and the same words on a page
MAX_GAP = 4  # a unit's found pages are at most this far apart (3 unread pages in a row)


def normalize(text: str) -> str:
    """Lower-case words only: "Unit 1 • Where's Maria? 15" -> "unit 1 wheres maria 15"."""
    text = text.lower().replace("’", "").replace("'", "")
    return " ".join(re.findall(r"[a-z0-9]+", text))


def footer_unit(lines: list[str], units_count: int) -> tuple[int, str] | None:
    """Return (unit number, title) read from footer lines, or None without "Unit N".

    The lowest line is tried first. The title loses the page number at its end."""
    for line in reversed(lines):
        match = FOOTER_UNIT.search(line)
        if match and 1 <= int(match.group(1)) <= units_count:
            words = normalize(match.group(2)).split()
            while words and words[-1].isdigit():
                words.pop()
            return int(match.group(1)), " ".join(words)
    return None


def keep_in_order(units: dict[int, int]) -> dict[int, int]:
    """Drop misread unit numbers: keep the longest set of pages whose unit never goes down
    as the page index grows. units maps page index -> unit; returns the kept part."""
    indices = sorted(units)
    best = [1] * len(indices)  # length of the best ordered run ending at each page
    previous = [-1] * len(indices)
    for i, index in enumerate(indices):
        for j in range(i):
            if units[indices[j]] <= units[index] and best[j] + 1 > best[i]:
                best[i], previous[i] = best[j] + 1, j
    kept: dict[int, int] = {}
    i = max(range(len(indices)), key=best.__getitem__) if indices else -1
    while i >= 0:
        kept[indices[i]] = units[indices[i]]
        i = previous[i]
    return kept


def main_run(page_units: dict[int, int]) -> dict[int, int]:
    """Keep, for each unit, only its longest run of pages that are at most MAX_GAP apart.
    This drops stray pages far away, e.g. a Writing page at the back that names the unit."""
    kept: dict[int, int] = {}
    for unit in set(page_units.values()):
        indices = sorted(index for index, value in page_units.items() if value == unit)
        runs = [[indices[0]]]
        for index in indices[1:]:
            if index - runs[-1][-1] <= MAX_GAP:
                runs[-1].append(index)
            else:
                runs.append([index])
        kept.update({index: unit for index in max(runs, key=len)})
    return kept


def learn_titles(found: dict[int, tuple[int, str]]) -> dict[int, str]:
    """The most common footer title of each unit (OCR misreads differ from page to page)."""
    counters: dict[int, Counter] = {}
    for unit, title in found.values():
        if title:
            counters.setdefault(unit, Counter())[title] += 1
    return {unit: counter.most_common(1)[0][0] for unit, counter in counters.items()}


def has_phrase(title: str, text: str) -> bool:
    """True when the title's words appear together, in order, in the text (small OCR
    misreads allowed). Single common words alone would match too many pages."""
    title_words, words = title.split(), normalize(text).split()
    if not title_words or len(title) < 5:
        return False
    size = len(title_words)
    return any(SequenceMatcher(None, " ".join(words[i:i + size]), title).ratio() >= PHRASE_MATCH
               for i in range(len(words) - size + 1))


def unit_ranges(footers: dict[int, list[str]], units_count: int,
                top_text: Callable[[int], str]) -> dict[int, tuple[int, int]]:
    """Return {unit: (first page index, last page index)} for every unit that was found.

    footers maps page index -> footer lines; top_text(index) gives the text at the top of
    a page (called for a few pages only). Steps:
    1. "Unit N" in the footer gives the page's unit; misreads that break the order and
       stray pages far from the rest of the unit go.
    2. A page between two units whose footer has one of their titles joins that unit.
    3. A unit starts one or two pages earlier when that page shows its title at the top (its
       opening page) and is not front matter or an end-of-unit banner.
    4. Units fill whole double pages, so they all start on even or all on odd indices:
       a start that differs from most others moves one page back when that page is free.
    5. A unit ends where the next one starts. Without a next unit it ends at its last
       found page, one page later when that gives an even page count.
    """
    found = {index: result for index, lines in footers.items()
             if (result := footer_unit(lines, units_count))}
    page_units = main_run(keep_in_order({index: unit for index, (unit, _) in found.items()}))
    titles = learn_titles({index: found[index] for index in page_units})
    footer_text = {index: " ".join(lines) for index, lines in footers.items()}
    for index in sorted(set(footers) - set(page_units)):
        # Only units with found pages close by, and only if the unit order stays right.
        nearby = {unit for page, unit in page_units.items() if 0 < abs(page - index) <= MAX_GAP}
        low = max((unit for page, unit in page_units.items() if page < index), default=0)
        high = min((unit for page, unit in page_units.items() if page > index), default=units_count + 1)
        for unit in sorted(nearby):
            if low <= unit <= high and unit in titles and has_phrase(titles[unit], footer_text[index]):
                page_units[index] = unit
                break
    first: dict[int, int] = {}
    last: dict[int, int] = {}
    for index in sorted(page_units):
        first.setdefault(page_units[index], index)
        last[page_units[index]] = index
    units = sorted(first)

    def free(index: int, position: int) -> bool:
        """True when page index can still open units[position]: it lies after the
        previous unit's found pages and is not front matter or a banner."""
        previous_last = last[units[position - 1]] if position else 0
        return index > previous_last and index in footers \
            and not NOT_A_START.search(normalize(footer_text[index]))

    starts: dict[int, int] = {}
    for position, unit in enumerate(units):
        start = first[unit]
        # The opening page can be one or two pages before the first page with "Unit N"
        # (the second page's footer may be on a photo and unread too).
        for candidate in (first[unit] - 1, first[unit] - 2):
            if not free(candidate, position):
                break
            if unit in titles and has_phrase(titles[unit], top_text(candidate)):
                start = candidate
        starts[unit] = start
    parity = Counter(start % 2 for start in starts.values()).most_common(1)[0][0] if starts else 0
    for position, unit in enumerate(units):
        if starts[unit] % 2 != parity and free(starts[unit] - 1, position):
            starts[unit] -= 1
    ranges: dict[int, tuple[int, int]] = {}
    for unit in units:
        if unit + 1 in starts:
            end = starts[unit + 1] - 1
        else:
            end = last[unit]
            if (end - starts[unit] + 1) % 2 and end + 1 in footers and end + 1 not in page_units:
                end += 1
        ranges[unit] = (starts[unit], end)
    return ranges
