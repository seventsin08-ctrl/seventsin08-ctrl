#!/usr/bin/env python3
"""Render the public GitHub contribution calendar as an animated profile SVG."""
import argparse
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import random
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.cell_ids = {}
        self.labels = {}
        self.current_label = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in a.get("class", "").split() and a.get("data-date"):
            level = int(a["data-level"])
            if not 0 <= level <= 4:
                raise ValueError("Unexpected contribution level")
            day = date.fromisoformat(a["data-date"])
            self.days[day] = level
            self.cell_ids[day] = a.get("id")
        if tag == "tool-tip":
            self.current_label = a.get("for")

    def handle_data(self, data):
        if self.current_label:
            key = self.current_label
            self.labels[key] = self.labels.get(key, "") + data

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.current_label = None

    def counts(self):
        counts = {}
        for day, level in self.days.items():
            match = re.match(r"(No|[\d,]+) contributions? on ", self.labels.get(self.cell_ids[day], "").strip())
            if not match:
                if level:
                    raise ValueError(f"Missing count for {day}; previous charts kept")
                count = 0
            else:
                count = 0 if match[1] == "No" else int(match[1].replace(",", ""))
            if (count > 0) != (level > 0):
                raise ValueError(f"Inconsistent activity for {day}; previous charts kept")
            counts[day] = count
        return counts

def render(days):
    if not 350 <= len(days) <= 380 or (max(days)-min(days)).days + 1 != len(days):
        raise ValueError("Incomplete public calendar; old image kept")
    first, last = min(days), max(days)
    origin = first - timedelta(days=(first.weekday()+1) % 7)
    width, height, left, top, step = 970, 174, 11, 38, 17
    nx = (last-origin).days // 7 + 1
    c = lambda x,y: (left+step*x+8, top+step*y+8)
    grid = {}
    pieces = []
    for d,level in sorted(days.items()):
        x,y = divmod((d-origin).days,7)
        grid[x,y] = level
        shade = ["#181f28","#113d2c","#186246","#29a66c","#55db93"][level]
        xc,yc = c(x,y)
        pieces.append(f'<rect x="{xc-7.5}" y="{yc-7.5}" width="15" height="15" rx="3" fill="{shade}"><title>{d.isoformat()}, activity level {level} of 4</title></rect>')
        if level:
            pieces.append(f'<circle cx="{xc}" cy="{yc}" r="{1.3+level*.31}" fill="#b1efc8" opacity=".78"/>')
        if d.day==1 and 2 <= x < nx-1:
            pieces.append(f'<text x="{xc-7}" y="29">{d.strftime("%b")}</text>')
    rng = random.Random(416)
    walls = []
    row = 3
    route = [(0,row)]
    for x in range(nx-1):
        if x % 3 == 1:
            next_row = max(1,min(5,row + rng.choice([-2,-1,1,2])))
            for y in range(row+(1 if next_row>row else -1),next_row+(1 if next_row>row else -1),1 if next_row>row else -1):
                route.append((x,y))
            row = next_row
        route.append((x+1,row))
    blocked = {frozenset([a,b]) for a,b in zip(route, route[1:])}
    for x in range(nx-1):
        for y in range(6):
            xc,yc = c(x,y)
            if (x*7+y*11)%17<4 and frozenset([(x,y),(x,y+1)]) not in blocked:
                walls.append(f"M{xc-8},{yc+8.5}h17")
            if (x*13+y*3)%23<4 and frozenset([(x,y),(x+1,y)]) not in blocked:
                walls.append(f"M{xc+8.5},{yc-8}v17")
    def points(seq):
        return "M"+" L".join(f"{c(x,y)[0]},{c(x,y)[1]}" for x,y in seq)
    pieces.append('<path d="'+" ".join(walls)+'" fill="none" stroke="#c2ccd8" stroke-width="1.24" opacity=".83"/>')
    def motion(seq, duration, begin, rotate="0"):
        return f'<animateMotion path="{points(seq)}" dur="{duration}s" begin="{begin}s" repeatCount="indefinite" rotate="{rotate}"/>'
    static_pac = 'M0,0 L6,-4 A7.1,7.1 0 1,0 6,4 Z'
    pieces.append(f'<g class="static" transform="translate({c(*route[0])[0]} {c(*route[0])[1]})" display="none"><path fill="#ffe356" d="{static_pac}"/></g>')
    pieces.append(f'<g class="motion"><path fill="#ffe356" d="{static_pac}"><animate attributeName="d" dur=".29s" repeatCount="indefinite" calcMode="discrete" values="{static_pac};M0,0 L7,-1 A7.1,7.1 0 1,0 7,1 Z;{static_pac}"/></path>{motion(route,37,0,"auto")}</g>')
    for i,color in enumerate(["#f86279","#62dffa","#fca155","#e591f3"]):
        start = i*4+6
        seq = route[start:]+list(reversed(route[:-1]))+route[1:start+1]
        pieces.append(f'<g class="motion"><path d="M-6,6V0a6,6 0 0 1 12,0v6L3,4 0,6 -3,4Z" fill="{color}"/><path d="M-3,-.5h1m3,0h1" stroke="#fff" stroke-width="2.1" stroke-linecap="round"/>{motion(seq,42+i*5,-i*4-3)}</g>')
    body=''.join(pieces)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">BlackGate contribution maze</title><desc id="desc">An animated arcade-style maze drawn on public GitHub contributions through {escape(last.isoformat())}.</desc>
<style>@media(prefers-reduced-motion:reduce){{.motion{{display:none}}.static{{display:inline}}}}</style>
<rect x=".5" y=".5" width="969" height="173" rx="10" fill="#101318" stroke="#363e48"/>
<g font-family="system-ui,sans-serif" font-size="10" fill="#a9b4c2">{body}</g>
<text x="953" y="165" text-anchor="end" fill="#a9b4c2" font-family="system-ui,sans-serif" font-size="9">GITHUB DATA THROUGH {last.isoformat()}</text>
</svg>
'''


def svg_card(height, title, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="816" height="{height}" viewBox="0 0 816 {height}" role="img" aria-labelledby="title"><title id="title">{escape(title)}</title>
<rect x=".5" y=".5" width="815" height="{height-1}" rx="14" fill="#101318" stroke="#39414b"/>
<g font-family="system-ui, -apple-system, Segoe UI, sans-serif">{body}</g></svg>
'''

def svg_text(x, y, value, size=17, color="#f0f3f6", anchor="start", weight=400):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>'

def stats_card(counts):
    all_days = sorted(counts)
    n = sum(counts.values())
    streak = longest = 0
    for day in all_days:
        streak = streak + 1 if counts[day] else 0
        longest = max(longest, streak)
    latest = all_days[-1]
    end = latest if counts[latest] else latest - timedelta(days=1)
    current = 0
    while counts.get(end, 0) > 0:
        current += 1
        end -= timedelta(days=1)
    days = lambda k: f"{k} day" + ("" if k == 1 else "s")
    body = '<path d="M272 23v64M544 23v64" stroke="#39414b"/>'
    for x, label, value in [(136,"Contributions",f"{n:,}"),(408,"Current streak",days(current)),(680,"Longest streak",days(longest))]:
        body += svg_text(x,56,value,34,"#f7f8fa","middle",700)
        body += svg_text(x,81,label,17,"#bbc4d0","middle")
    body += svg_text(408,111, f"PUBLIC PROFILE  ·  DATA THROUGH {latest.isoformat()}",12,"#aab4c1","middle",600)
    return svg_card(130,f"{n} contributions, {days(current)} current streak, {days(longest)} longest streak, through {latest.isoformat()}.",body)

def weekly_card(counts):
    first, latest = min(counts), max(counts)
    first -= timedelta(days=(first.weekday()+1) % 7)
    nw = (latest-first).days//7+1
    step = 783/nw
    bins = [0]*nw
    ticks = []
    for day, count in sorted(counts.items()):
        i = (day-first).days//7
        bins[i] += count
        if day.day == 1 and 1 <= i < nw-2:
            ticks.append(svg_text(round(17+i*step,1),120,day.strftime("%b"),12,"#aeb8c4"))
    top = max(bins) or 1
    body = '<path d="M16 95H800" stroke="#424b57"/>'
    for i, value in enumerate(bins):
        h = max(4, 68*value/top) if value else 2
        x = 16+i*step
        week = first+timedelta(days=7*i)
        color = "#d3d9e0" if value else "#323a44"
        body += f'<rect x="{x:.1f}" y="{95-h:.1f}" width="{step-4:.1f}" height="{h:.1f}" rx="2" fill="{color}"><title>Week of {week.isoformat()}: {value} contributions</title></rect>'
    return svg_card(136,f"Weekly public GitHub contributions through {latest.isoformat()}.",body+''.join(ticks))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", type=Path, help="Test with a saved public calendar")
    ap.add_argument("--output", type=Path, default=Path("blackgate-contribution-maze.svg"))
    ap.add_argument('--stats', type=Path, default=Path('blackgate-github-stats.svg'))
    ap.add_argument('--graph', type=Path, default=Path('blackgate-activity-graph.svg'))
    args = ap.parse_args()
    if args.html:
        source = args.html.read_text(encoding="utf-8")
    else:
        req = Request("https://github.com/users/seventsin08-ctrl/contributions", headers={"User-Agent":"BlackGateProfileCalendar/1.0"})
        with urlopen(req, timeout=20) as response:
            source = response.read(2_000_000).decode("utf-8")
    cal = Calendar()
    cal.feed(source)
    maze = render(cal.days)
    counts = cal.counts()
    outputs = [(args.output, maze), (args.stats, stats_card(counts)), (args.graph, weekly_card(counts))]
    for _, svg in outputs:
        ET.fromstring(svg)
    for target, svg in outputs:
        target.write_text(svg, encoding="utf-8")
    print(f"Verified three visuals: {sum(counts.values())} contributions across {len(counts)} dates, through {max(counts)}")

if __name__ == "__main__":
    main()
