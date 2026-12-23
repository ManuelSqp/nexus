"""Self-contained HTML report (open in any browser; VOD plays from disk)."""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

from jinja2 import Environment, select_autoescape
from markupsafe import Markup, escape
from . import atomic
from .modes import mode_name

TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ meta.map }} {{ meta.score }} · Nexus</title>
<style>
@font-face{font-family:"Archivo";font-style:normal;font-display:swap;font-weight:100 900;font-stretch:62% 125%;src:url(/static/fonts/archivo-latin.woff2) format("woff2")}
:root{--bg:#121822;--panel:#18202c;--panel2:#141b26;--panel3:#212b3a;--line:#263142;--line2:#36445a;--text:#e7ecf3;--muted:#8d99ab;--faint:#5f6b7e;
  --accent:#f4b740;--accent-soft:rgba(244,183,64,.13);--red:#ef6a5b;--win:#36c7a6;--loss:#ef6a5b;--amber:#f4b740;--win-soft:rgba(54,199,166,.13);--red-soft:rgba(239,106,91,.13);--ink:#0b1017;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14.5px/1.55 "Archivo",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
header{padding:26px 28px 22px;border-bottom:1px solid var(--line);display:flex;gap:6px 28px;align-items:flex-end;flex-wrap:wrap;background:var(--panel2)}
header h1{margin:0;font-size:56px;line-height:.9;font-weight:850;font-stretch:62%;display:flex;gap:16px;align-items:baseline}header h1 b{font-weight:800}header h1 b.w{color:var(--win)}header h1 b.l{color:var(--red)}
header .who{font-size:17px;font-weight:650}header .meta{flex-basis:100%;font-size:12.5px}
.muted{color:var(--muted)}.wrap{padding:20px 24px;max-width:1700px;margin:0 auto}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:16px}
h2{font-size:18px;font-weight:750;font-stretch:80%;color:var(--text);margin:0 0 12px}
h3{font-size:15px;margin:14px 0 6px}ul{margin:4px 0;padding-left:18px}li{margin:3px 0}
.rfilter{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}.rfilter button{font:inherit;font-size:12.5px;padding:4px 11px;border-radius:99px;border:1px solid var(--line2);background:transparent;color:inherit;cursor:pointer;opacity:.75}
.rfilter button.on{opacity:1;border-color:var(--accent);background:var(--accent);color:#1b1305;font-weight:650}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}.stat{background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:8px 10px}.stat b{display:block;font-size:18px}
.badge{font-size:12px;padding:2px 8px;border-radius:999px;font-weight:650}
.rounds{display:grid;grid-template-columns:minmax(0,1fr) minmax(380px,560px);gap:18px;align-items:start}
@media (max-width:1050px){.rounds{grid-template-columns:1fr}.rpanel{position:static!important;order:-1;max-height:none!important}}
.rlist{display:grid;gap:6px}.round{scroll-margin-top:12px;background:var(--panel);border:1px solid var(--line);border-radius:8px}
.round.sel{border-color:var(--line2)}.round.open{border-color:var(--accent)}
.rhead{display:flex;gap:8px;align-items:center;cursor:pointer;width:100%;background:none;border:0;color:var(--text);font:inherit;text-align:left;padding:9px 12px}
.rhead:hover{background:var(--panel3);border-radius:8px}.rn{font-weight:800;min-width:24px;font-variant-numeric:tabular-nums}
.res{font-size:11px;font-weight:800;width:20px;height:20px;display:grid;place-items:center;border-radius:5px;color:#0b1017;flex:none}.res.w{background:var(--win)}.res.l{background:var(--loss)}
.rside{font-size:12px;color:var(--muted);width:30px}
.chips{display:flex;gap:5px;flex-wrap:wrap;flex:1;min-width:0}.chip{font-size:11.5px;padding:1px 8px;border-radius:999px;background:var(--panel3);color:#c3cad8;white-space:nowrap}
.chip.g{background:var(--win-soft);color:var(--win)}.chip.r{background:var(--red-soft);color:var(--loss)}.chip.a{background:var(--accent-soft);color:var(--amber)}.chip.m{background:none;color:var(--muted);padding-left:0}
.caret{color:var(--muted);transition:transform .15s}.round.open .caret{transform:rotate(180deg)}
.rsum{display:block;color:var(--muted);font-size:13px;padding:0 12px 9px 44px;margin-top:-4px}
.round.open .rsum{display:none}
.rbody{display:none;padding:2px 14px 14px 44px}.round.open .rbody{display:block}
.rbody .lead{font-size:14.5px;margin:2px 0 8px}
.rpanel{position:sticky;top:10px;max-height:calc(100vh - 20px);overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px}
.rp-head{display:flex;align-items:center;gap:8px;margin-bottom:10px}.rp-head b{font-size:15px;flex:1}
.tab{background:var(--panel3);color:var(--muted);border:1px solid var(--line);border-radius:7px;padding:4px 12px;font:inherit;font-size:13px;cursor:pointer}.tab.on{color:var(--text);border-color:var(--accent)}
.badge.w{background:var(--win-soft);color:var(--win)}.badge.l{background:var(--red-soft);color:var(--loss)}.badge.side{background:var(--panel3);color:var(--muted)}
.rbody{display:none;margin-top:10px}.round.open .rbody{display:block}.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media (max-width:800px){.cols{grid-template-columns:1fr}}
.good li::marker{color:var(--win)}.bad li::marker{color:var(--loss)}.better{border-left:3px solid var(--amber);padding:4px 10px;background:var(--accent-soft);border-radius:0 6px 6px 0;margin-top:6px}
.jump{background:var(--panel3);color:var(--text);border:1px solid var(--line);border-radius:5px;padding:3px 8px;font-size:12px;cursor:pointer;margin:2px}.jump:hover{border-color:var(--accent)}
pre{white-space:pre-wrap;background:var(--ink);border:1px solid var(--line);border-radius:6px;padding:10px;font-size:12px;color:#b9c1d0;max-height:340px;overflow:auto}
details summary{cursor:pointer;color:var(--muted);font-size:12px;margin-top:10px}
.vodcol{position:sticky;top:12px;align-self:start}video{width:100%;border-radius:8px;background:#000}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:5px 8px;border-bottom:1px solid var(--line);text-align:left}th{color:var(--muted);font-weight:500}
.replay{margin:12px 0 6px}
.ttabs{display:flex;gap:4px;flex-wrap:wrap;margin-bottom:12px}.ttb{background:var(--panel3);color:var(--text);border:1px solid var(--line);border-radius:7px;padding:5px 12px;font:inherit;font-size:13px;cursor:pointer}.ttb.on{border-color:var(--accent);background:var(--accent-soft)}
.tpanel{display:none}.tpanel.on{display:block}
.tstats{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;color:var(--muted);margin-bottom:8px}.tstats b{color:var(--text);font-size:15px}.tstats .warn b{color:var(--amber)}
.rolechip{background:var(--win-soft);color:var(--win);border-radius:999px;padding:1px 9px;font-size:12px;font-weight:700}
.rref{font-size:11px;background:var(--panel3);border-radius:4px;padding:0 5px;margin-left:3px;text-decoration:none;color:var(--muted)}.rref:hover{color:var(--text)}
.rp{display:grid;grid-template-columns:1fr;gap:10px;outline:none}
.rp:fullscreen{background:var(--bg);padding:16px;grid-template-columns:minmax(0,1fr) 300px;align-items:start;overflow:auto}
.rp:fullscreen .rp-svg{max-width:calc(100vh - 150px)}.rp:fullscreen .rp-side{grid-template-columns:1fr}
.rp-stage{position:relative;max-width:calc(100vh - 230px);margin:0 auto;width:100%}
.rp-svg{width:100%;aspect-ratio:1/1;height:auto;display:block;background:var(--panel2);border:1px solid var(--line);border-radius:10px;touch-action:none;cursor:grab;user-select:none}
.rp-zoom{position:absolute;top:8px;right:8px;display:flex;flex-direction:column;gap:4px;z-index:2}
.rp-zoom button{width:34px;height:34px;border-radius:8px;border:1px solid var(--line);background:rgba(24,32,44,.92);color:var(--text);font-size:17px;cursor:pointer}
.rp-zoom button:hover{border-color:var(--accent)}
.rp-bar{display:flex;gap:10px;align-items:center;margin-top:10px}
.rp-bar button,.rp-bar select{background:var(--panel3);color:var(--text);border:1px solid var(--line);border-radius:7px;padding:6px 12px;font:inherit;cursor:pointer}
.rp-play{min-width:46px;font-size:15px}.rp-time{font-variant-numeric:tabular-nums;color:var(--muted);min-width:92px}
.rp-scrub{position:relative;flex:1;height:30px;display:flex;align-items:center}.rp-scrub input{width:100%;accent-color:var(--accent);position:relative;z-index:1;margin:0}
.rp-ticks{position:absolute;left:8px;right:8px;top:0;bottom:0;pointer-events:none}.rp-tick{position:absolute;top:3px;width:3px;height:9px;border-radius:2px;transform:translateX(-1px)}.rp-tick.spike{height:12px;top:1px;width:5px}
.rp-opts{display:flex;gap:14px;flex-wrap:wrap;align-items:center;font-size:12.5px;color:var(--muted);margin-top:8px}.rp-opts label{cursor:pointer}.rp-opts input{accent-color:var(--accent);vertical-align:-2px}
.rp-note{flex-basis:100%;font-size:12px}
.rp-better{border-left:3px solid var(--amber);padding:6px 10px;background:var(--accent-soft);border-radius:0 6px 6px 0;margin-top:10px;font-size:13px}
.rp-side{display:grid;grid-template-columns:1fr 1fr;gap:10px;min-width:0;align-items:start}.rp-col{display:flex;flex-direction:column;gap:5px;min-width:0}.rp-h{font-size:12.5px;font-weight:650;color:var(--muted);margin-top:4px}
.rp-roster{display:grid;gap:4px}.rp-row,.rp-ev{display:flex;align-items:center;gap:8px;width:100%;text-align:left;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:5px 8px;color:var(--text);font:inherit;font-size:13px;cursor:pointer}
.rp-row:hover,.rp-ev:hover{border-color:var(--line2)}.rp-row.sel{border-color:var(--accent);background:var(--accent-soft)}.rp-row.dead{opacity:.5}
.rp-nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rp-nm small{color:var(--muted);margin-left:6px}.rp-st{font-size:11px;color:var(--red)}
.rp-av{width:26px;height:26px;border-radius:50%;border:2px solid;object-fit:cover;flex:none;display:inline-block}.rp-av.sm{width:20px;height:20px}
.rp-feed{display:grid;gap:4px;max-height:420px;overflow:auto}.rp-ev{font-size:12.5px;gap:6px;opacity:.55}.rp-ev b{font-variant-numeric:tabular-nums;color:var(--muted);margin-right:2px}
.rp-ev.past{opacity:1}.rp-ev.now{border-color:var(--accent);background:var(--accent-soft)}.rp-arrow{font-weight:700}.rp-spike{width:10px;height:10px;transform:rotate(45deg);display:inline-block;flex:none}
.small{font-size:12px}
.duels td,.duels th{padding:4px 8px}.issue{margin-bottom:10px}.review .headline{font-size:17px;font-weight:600;margin:4px 0 6px}.review h3{margin-top:16px}.plan{width:100%}.plan td,.plan th{padding:6px 8px;vertical-align:top}.issue .ev{color:var(--muted);font-size:13px}.progress-box{border:1px solid var(--line, #2a2f3a);border-radius:10px;padding:8px 12px;margin:6px 0 12px}.progress-box ul{margin:4px 0 0;padding-left:18px}.err{color:var(--amber)}
</style></head><body>
{% set _sc = (meta.score or '').split('-') if '-' in (meta.score or '') else (meta.score or '').split('–') %}{% set _won = _sc|length == 2 and (_sc[0]|trim|int(0)) > (_sc[1]|trim|int(0)) %}
<header><h1>{{ meta.map }} <b class="{{ 'w' if _won else 'l' }}">{{ meta.score }}</b></h1>
<span class="who">{{ meta.player }}, {{ meta.agent }}</span><span class="muted meta">{{ meta.queue|mode_name }} · {{ meta.started_at }} · model {{ meta.model or 'none (facts only)' }}{% if meta.llm_stats %} · {{ meta.llm_stats.avg_s_per_request }} s/request · {{ meta.llm_stats.gen_tok_per_s }} tok/s{% if meta.llm_stats.cost_usd %} · US$ {{ '%.3f'|format(meta.llm_stats.cost_usd) }}{% endif %}{% endif %}{% if meta.positions == 'replay' %} · positions from the replay file{% elif meta.positions == 'vod' %} · positions from the VOD minimap{% endif %}{% if meta.valcoach_version %} · Nexus {{ meta.valcoach_version }}{% endif %}</span></header>
<div class="wrap"><main>
{% if meta.llm_failed_rounds %}<section class="card err">The model failed on {{ meta.llm_failed_rounds|length }} of {{ rounds|length }} rounds (R{{ meta.llm_failed_rounds|join(', R') }}). They show facts only. Use <i>Run again</i> on the job page to retry.</section>{% endif %}

{% if power_html %}<section class="card"><h2>How the match went</h2>{# 5.127: the round filter is on the round list now #}
{{ power_html|safe }}
</section>{% endif %}

{{ skills_html|safe }}

{% if coaching or findings %}<section class="card review" id="findings">{# 5.11 #}
<h2>{{ 'What cost rounds' if coaching and coaching.issues else 'What the data shows' }}</h2>
{% if coaching and coaching.error %}<p class="err">The model failed on the findings: {{ coaching.error }}. The findings below are from the data alone.</p>{% endif %}
{% if coaching and coaching.headline %}<p class="headline">{{ coaching.headline }}</p>{% endif %}
{% if progress %}<div class="progress-box"><b>Since your last report</b> <span class="ev">({{ progress.map }})</span>
<ul>{% for x in progress['items'] %}<li class="{{ x.trend }}">{{ x.label }}: {{ x.before }} → {{ x.now }} per 24 rounds
<span class="chip {{ 'g' if x.trend == 'better' else ('a' if x.trend == 'same' else 'r') }}">{{ x.trend }}</span></li>{% endfor %}</ul></div>{% endif %}
{% for i in (coaching.issues if coaching else []) %}<div class="issue" id="issue-{{ loop.index }}"><b>{{ i.title }}</b>
<span class="chip {{ 'g' if i.confidence == 'solid' else 'a' }}">{{ i.confidence }}</span>
{% for n in i.rounds %}<a class="rref" href="#r{{ n }}" onclick="openRound({{ n }});return false">R{{ n }}</a>{% endfor %}
{% if i.rounds %}<span class="ev">Based on {{ i.rounds|length }} round{{ '' if i.rounds|length == 1 else 's' }} of this match</span>{% endif %}
{% set w = namespace(t=none) %}{% for fid in i.findings %}{% if w.t is none and fid in fmap and fmap[fid].vod is defined and fmap[fid].vod is not none %}{% set w.t = fmap[fid].vod %}{% endif %}{% endfor %}
{% if vod and w.t is not none %}<button class="jump" onclick="seek({{ w.t - 5 }})" title="5 seconds before the first moment it rests on">▶ Watch</button>{% endif %}
<div>{{ i.what_happened|roundrefs }}</div>{% if i.do_instead %}<div>→ {{ i.do_instead }}</div>{% endif %}
{% if i.practice %}<div class="ev">Practise: {{ i.practice }}</div>{% endif %}
<details class="ev"><summary>The data behind it ({{ i.findings|length }})</summary><ul>{% for fid in i.findings %}{% if fid in fmap %}<li>{% if vod and fmap[fid].vod is defined and fmap[fid].vod is not none %}<button class="jump" onclick="seek({{ fmap[fid].vod - 5 }})">▶</button> {% endif %}{{ fmap[fid].line }}</li>{% endif %}{% endfor %}</ul></details>
</div>{% endfor %}
{% if coaching and coaching.dropped %}<p class="ev">{{ coaching.dropped|length }} claim{{ '' if coaching.dropped|length == 1 else 's' }} dropped: no finding behind {{ 'it' if coaching.dropped|length == 1 else 'them' }}.</p>{% endif %}
{% if findings and not (coaching and coaching.issues) %}<ul>{% for f in findings[:12] %}<li><a class="rref" href="#r{{ f.round }}" onclick="openRound({{ f.round }});return false">R{{ f.round }}</a> {{ f.line.split(': ', 1)[1] if ': ' in f.line else f.line }}</li>{% endfor %}</ul>
{% if findings|length > 12 %}<p class="ev">{{ findings|length - 12 }} more in the rounds below.</p>{% endif %}{% endif %}
<p class="ev">Findings are checked by code against the match data{% if meta.positions %} and the {{ 'replay file' if meta.positions == 'replay' else 'recording' }}{% endif %}.</p>
</section>{% endif %}

{% if review %}<section class="card review"><h2>Match review</h2>
{% if review.error %}<p class="err">Match review failed: {{ review.error }}</p>{% endif %}
{% if review.headline %}<p class="headline">{{ review.headline }}</p>{% endif %}
{% set has_team = review.team_issues or review.igl_notes %}
{% set has_me = review.player_issues %}
<div class="{{ 'cols' if has_team and has_me else '' }}">
{% if has_team %}<div>
{% if review.team_issues %}<h3>Team issues</h3>{% for i in review.team_issues %}<div class="issue"><b>{{ i.issue }}</b><div class="ev">{{ i.evidence|roundrefs }}</div><div>→ {{ i.fix }}</div></div>{% endfor %}{% endif %}
{% if review.igl_notes %}<h3>IGL notes</h3><ul>{% for n in review.igl_notes %}<li>{{ n }}</li>{% endfor %}</ul>{% endif %}
</div>{% endif %}
{% if has_me %}<div>
<h3>Your issues</h3>{% for i in review.player_issues %}<div class="issue"><b>{{ i.issue }}</b><div class="ev">{{ i.evidence|roundrefs }}</div><div>→ {{ i.fix }}</div></div>{% endfor %}
</div>{% endif %}
</div>
<div class="cols">
{% if review.strengths %}<div><h3>Strengths</h3><ul class="good">{% for x in review.strengths %}<li>{{ x }}</li>{% endfor %}</ul></div>{% endif %}
{% if review.practice_plan %}<div><h3>Practice plan</h3>
{% if review.practice_plan[0] is mapping %}<table class="plan"><tr><th>Drill</th><th>Where</th><th>Min</th></tr>
{% for d in review.practice_plan %}<tr><td>{{ d.drill }}{% if d.fixes %}<div class="ev">for: {{ d.fixes }}</div>{% endif %}</td><td>{{ d.where }}</td><td>{{ d.minutes }}</td></tr>{% endfor %}</table>
{% else %}<ol>{% for x in review.practice_plan %}<li>{{ x }}</li>{% endfor %}</ol>{% endif %}
</div>{% endif %}
</div>
</section>{% endif %}

{% if strengths %}<section class="card review" id="strengths"><h2>What went well</h2>
<ul class="good">{% for s in strengths %}<li><b>{{ s.label }}</b>: {{ s.n }} {% for n in s.rounds[:8] %}<a class="rref" href="#r{{ n }}" onclick="openRound({{ n }});return false">R{{ n }}</a>{% endfor %}{% if s.rounds|length > 8 %} <span class="ev">+{{ s.rounds|length - 8 }}</span>{% endif %}</li>{% endfor %}</ul>
<p class="ev">Found by code in the match data, like the findings: keep doing these.</p></section>{% endif %}

{% if utility and utility.players %}<section class="card" id="utility">{# 5.44: our abilities per round (replay file) #}
<h2>Utility</h2>
<p class="ev" style="margin-top:0">From the replay file: how many abilities each of you used per round, the rounds with none, how much of it came before the round's first fight, and the deaths with nothing used.</p>
<div style="overflow-x:auto"><table class="ut">
<tr><th>Player</th><th>A round</th><th>Rounds with none</th><th>Before the first fight</th><th>Died with none used</th></tr>
{% for p in utility.players %}<tr><td><b>{{ p.name }}</b> <span class="ev">{{ p.agent }}</span></td><td>{{ p.avg }}</td>
<td class="{{ 'bad' if p.rounds and p.none / p.rounds > 0.25 }}">{{ p.none }} of {{ p.rounds }}</td><td>{{ p.pre_pct }} %</td>
<td class="{{ 'bad' if p.dry_deaths >= 3 }}">{{ p.dry_deaths }}</td></tr>{% endfor %}
</table></div>
<div style="overflow-x:auto;margin-top:10px"><table class="ut ut-r">
<tr><th></th>{% for n in utility.rounds %}<th class="{{ 'w' if utility.won[loop.index0] else 'l' }}"><a class="rref" href="#r{{ n }}" onclick="openRound({{ n }});return false">{{ n }}</a></th>{% endfor %}</tr>
{% for p in utility.players %}<tr><td>{{ p.name }}</td>{% for x in p.per %}<td class="{{ 'dry' if x and x[2] else ('z' if x and not x[0] else '') }}" title="{{ ('%d used, %d before the first fight' % (x[0], x[1]) ~ (', died with none' if x[2] else '')) if x else 'no data' }}">{{ x[0] if x else '·' }}</td>{% endfor %}</tr>{% endfor %}
</table></div>
<p class="ev">Rounds: green won, red lost. A red cell: died without having used any ability.</p>
<style>.ut{border-collapse:collapse;font-size:13px}.ut th,.ut td{padding:4px 8px;border-bottom:1px solid var(--line);text-align:left}
.ut td.bad{color:var(--red,#ff5468);font-weight:650}.ut-r th,.ut-r td{text-align:center;padding:3px 5px;min-width:22px}
.ut-r th.w a{color:var(--win,#3ecf8e)}.ut-r th.l a{color:var(--red,#ff5468)}.ut-r td.z{color:var(--muted,#8d99ab)}
.ut-r td.dry{background:rgba(255,84,104,.18);color:var(--red,#ff5468);font-weight:650}</style>
</section>{% endif %}


{% if team_review and team_review.players %}<section class="card team" id="team"><h2>Your team</h2>
<div class="ttabs">{% for p in team_review.players %}<button class="ttb{{ ' on' if loop.first }}" onclick="teamTab({{ loop.index0 }})">{{ p.name }} <span class="muted">{{ p.agent }}</span></button>{% endfor %}
<button class="ttb" onclick="teamTab(-1)">Together</button></div>
{% for p in team_review.players %}{% set fb = p.feedback or {} %}
<div class="tpanel{{ ' on' if loop.first }}" data-i="{{ loop.index0 }}">
<div class="tstats">{% for k, label in (('kills','K'),('deaths','D'),('assists','A')) %}<span><b>{{ p.stats[k] }}</b> {{ label }}</span>{% endfor %}
<span><b>{{ p.stats.acs }}</b> ACS</span><span><b>{{ (p.stats.kast*100)|round|int }}%</b> KAST</span>
<span><b>{{ p.stats.first_kills }}/{{ p.stats.first_deaths }}</b> FK/FD</span><span><b>{{ p.stats.trades }}</b> trades</span>
<span class="{{ 'warn' if p.stats.alone_deaths >= 3 }}"><b>{{ p.stats.alone_deaths }}</b> died alone</span>
<span class="{{ 'warn' if p.stats.outnumbered_deaths >= 4 }}"><b>{{ p.stats.outnumbered_deaths }}</b> died outnumbered</span>
{% for r in p.roles %}<span class="rolechip">{{ r }}</span>{% endfor %}</div>
{% if p.error %}<p class="err">Review failed: {{ p.error }}</p>{% endif %}
{% if fb.summary %}<p class="headline" style="font-size:15px">{{ fb.summary }}</p>{% endif %}
<div class="cols">
{% if fb.went_well %}<div><h3>Went well</h3><ul class="good">{% for x in fb.went_well %}<li>{{ x.point }} {% for n in x.rounds %}<a class="rref" href="#r{{ n }}" onclick="openRound({{ n }});return false">R{{ n }}</a>{% endfor %}</li>{% endfor %}</ul></div>{% endif %}
{% if fb.fix %}<div><h3>To fix</h3><ul class="bad">{% for x in fb.fix %}<li><b>{{ x.issue }}</b> {% for n in x.rounds %}<a class="rref" href="#r{{ n }}" onclick="openRound({{ n }});return false">R{{ n }}</a>{% endfor %}<div>→ {{ x.try }}</div></li>{% endfor %}</ul></div>{% endif %}
</div>
{% if fb.teammates_can_help %}<div class="better" style="margin-top:10px"><b>How the team can help {{ p.name }}:</b> {{ fb.teammates_can_help }}</div>{% endif %}
{% if p.repeat_death_spots %}<p class="muted small" style="margin-top:8px">Died more than once at: {% for d in p.repeat_death_spots %}{{ d.where }} on {{ d.side }} ({{ d.deaths }}×){{ ', ' if not loop.last }}{% endfor %}</p>{% endif %}
{% if not p.feedback and not p.error %}<p class="muted small">Numbers only (no model run).</p>{% endif %}
</div>{% endfor %}
<div class="tpanel" data-i="-1">
<table><tr><th>Player</th><th>Trades for others</th><th>Deaths not traded</th><th>Died alone</th><th>Died outnumbered (2+ close)</th><th>First deaths</th></tr>
{% for p in team_review.players %}<tr><td>{{ p.name }}</td><td>{{ p.stats.trades }}</td><td>{{ p.stats.untraded_deaths }} / {{ p.stats.deaths }}</td><td>{{ p.stats.alone_deaths }}</td><td>{{ p.stats.outnumbered_deaths }}</td><td>{{ p.stats.first_deaths }}</td></tr>{% endfor %}</table>
{% if team_review.trade_pairs %}<h3>Who traded whom</h3><ul>{% for t in team_review.trade_pairs %}<li>{{ t.traded_by }} traded {{ t.died }} {{ t.times }}×</li>{% endfor %}</ul>
{% else %}<p class="muted">No trades between teammates in this match.</p>{% endif %}
</div>
</section>{% endif %}

<section class="card"><h2>Numbers</h2>
<h3>Team</h3><div class="grid">
<div class="stat"><span class="muted">Attack</span><b>{{ ts.attack_won }}/{{ ts.attack_played }}</b></div>
<div class="stat"><span class="muted">Defense</span><b>{{ ts.defense_won }}/{{ ts.defense_played }}</b></div>
<div class="stat"><span class="muted">Pistols</span><b>{{ ts.pistols_won }}/{{ ts.pistols_played }}</b></div>
<div class="stat"><span class="muted">First kill rate</span><b>{{ (ts.first_kill_rate*100)|round|int }}%</b></div>
<div class="stat"><span class="muted">Win after FK / FD</span><b>{{ (ts.first_kill_conversion*100)|round|int }}% / {{ (ts.first_death_conversion*100)|round|int }}%</b></div>
<div class="stat"><span class="muted">Deaths traded</span><b>{{ (ts.trade_rate*100)|round|int }}%</b></div>
<div class="stat"><span class="muted">Isolated deaths</span><b>{{ (ts.isolated_death_rate*100)|round|int }}%</b></div>
<div class="stat"><span class="muted">Post-plant wins</span><b>{{ (ts.post_plant_win_rate*100)|round|int }}% ({{ ts.plants }})</b></div>
<div class="stat"><span class="muted">Retakes</span><b>{{ ts.retakes_won }}/{{ ts.retakes_attempted }}</b></div>
<div class="stat"><span class="muted">Leads thrown / comebacks</span><b>{{ ts.advantages_thrown }} / {{ ts.comebacks }}</b></div>
</div>
<h3>{{ ps.riot_id }} ({{ ps.agent }})</h3><div class="grid">
<div class="stat"><span class="muted">K / D / A</span><b>{{ ps.kills }}/{{ ps.deaths }}/{{ ps.assists }}</b></div>
<div class="stat"><span class="muted">ACS · ADR</span><b>{{ ps.acs }} · {{ ps.adr }}</b></div>
<div class="stat"><span class="muted">KAST · HS%</span><b>{{ ps.kast_pct }}% · {{ ps.hs_pct }}%</b></div>
<div class="stat"><span class="muted">FK / FD</span><b>{{ ps.first_kills }} / {{ ps.first_deaths }}</b></div>
<div class="stat"><span class="muted">Trade kills</span><b>{{ ps.trade_kills }}</b></div>
<div class="stat"><span class="muted">Deaths traded</span><b>{{ ps.traded_death_pct }}%</b></div>
<div class="stat"><span class="muted">Isolated deaths</span><b>{{ ps.isolated_deaths }}</b></div>
<div class="stat"><span class="muted">Clutches</span><b>{{ ps.clutches }}</b></div>
</div>
{% if ps.avg_damage_to_killer is not none or ps.duels_by_range %}
<h3>Duels</h3><div class="grid">
{% if ps.view_analysis %}{% set dv = ps.deaths_by_my_view or {} %}{% set kv = ps.kills_by_victim_view or {} %}
<div class="stat"><span class="muted">Died looking at killer</span><b>{{ dv.get('facing', 0) }} / {{ ps.deaths }}</b><span class="muted small">lost aim duels</span></div>
<div class="stat"><span class="muted">Died to side / behind</span><b>{{ dv.get('side', 0) + dv.get('behind', 0) }}</b><span class="muted small">positioning / awareness</span></div>
<div class="stat"><span class="muted">Kills on unaware enemies</span><b>{{ kv.get('side', 0) + kv.get('behind', 0) }} / {{ ps.kills }}</b></div>
{% endif %}
{% if ps.avg_damage_to_killer is not none %}<div class="stat"><span class="muted">Avg damage to your killer</span><b>{{ ps.avg_damage_to_killer }}</b></div>
<div class="stat"><span class="muted">Deaths without damage</span><b>{{ ps.deaths_without_damage }}</b><span class="muted small">no shot back</span></div>{% endif %}
</div>
<div class="cols" style="margin-top:10px">
{% if ps.duels_by_range %}<table class="duels"><tr><th>Range</th><th>Kills</th><th>Deaths</th></tr>
{% for rg in ['close (<10 m)', 'mid (10-25 m)', 'long (>25 m)'] %}{% if rg in ps.duels_by_range %}<tr><td>{{ rg }}</td><td>{{ ps.duels_by_range[rg].kills }}</td><td>{{ ps.duels_by_range[rg].deaths }}</td></tr>{% endif %}{% endfor %}</table>{% endif %}
{% if ps.shots_by_weapon %}<table class="duels"><tr><th>Main weapon</th><th>Rounds</th><th>HS%</th><th>Leg%</th></tr>
{% for w, d in weapons %}<tr><td>{{ w }}</td><td>{{ d.rounds }}</td><td>{{ d.hs_pct }}</td><td>{{ d.leg_pct }}</td></tr>{% endfor %}</table>{% endif %}
</div>
{% endif %}
{% if ps.top_death_areas %}<p class="muted">Most deaths at: {% for a in ps.top_death_areas %}{{ a[0] }} ({{ a[1] }}){{ ', ' if not loop.last }}{% endfor %}</p>{% endif %}
<details><summary>Scoreboard</summary><table><tr><th>Player</th><th>Agent</th><th>Team</th><th>K</th><th>D</th><th>A</th><th>ACS</th></tr>
{% for p in meta.roster|sort(attribute='acs', reverse=True) %}<tr><td>{{ p.name }}</td><td>{{ p.agent }}</td><td>{{ p.team }}</td><td>{{ p.k }}</td><td>{{ p.d }}</td><td>{{ p.a }}</td><td>{{ p.acs }}</td></tr>{% endfor %}</table></details>
</section>

<section class="rounds" id="rounds">
<div class="rlist">
<h2 style="margin:4px 0 6px">Rounds <span class="muted" style="text-transform:none;letter-spacing:0;font-weight:400">· click a round to open it and show it on the map</span></h2>
{% set lessons = rounds|selectattr('feedback.importance', 'equalto', 3)|list %}
{% set thrown = rounds|selectattr('team_facts.threw_advantage')|list %}
{% set died = rounds|rejectattr('player_facts', 'none')|selectattr('player_facts.survived', 'sameas', false)|list %}
<div class="rfilter" role="group" aria-label="Show rounds">
  <button class="on" data-f="all">All {{ rounds|length }}</button>
  {% if lessons %}<button data-f="{{ lessons|map(attribute='number')|join(',') }}">★ Lessons {{ lessons|length }}</button>{% endif %}
  {% if thrown %}<button data-f="{{ thrown|map(attribute='number')|join(',') }}">Leads thrown {{ thrown|length }}</button>{% endif %}
  {% if died %}<button data-f="{{ died|map(attribute='number')|join(',') }}">Your deaths {{ died|length }}</button>{% endif %}
  <button data-f="{{ rounds|rejectattr('team_facts.won')|map(attribute='number')|join(',') }}">Lost {{ rounds|rejectattr('team_facts.won')|list|length }}</button>
</div>
{% for r in rounds %}{% set f = r.feedback %}{% set t = r.team_facts %}{% set p = r.player_facts %}
<div class="round" id="r{{ r.number }}">
<button class="rhead" onclick="selectRound({{ r.number }}, true)" aria-expanded="false">
<span class="rn">{{ r.number }}</span>
<span class="res {{ 'w' if t.won else 'l' }}">{{ 'W' if t.won else 'L' }}</span>
<span class="rside">{{ 'ATK' if t.side == 'attack' else 'DEF' }}</span>
<span class="chips">
<span class="chip m">{{ t.our_buy }} vs {{ t.opp_buy }}</span>
{% if t.first_kill_ours is sameas true %}<span class="chip g">first kill</span>{% elif t.first_kill_ours is sameas false %}<span class="chip r">first death</span>{% endif %}
{% if t.plant_site %}<span class="chip">plant {{ t.plant_site }} {{ t.plant_time }}{% if t.defused %} · defused{% endif %}</span>{% endif %}
{% if p and p.kills %}<span class="chip g">you {{ p.kills }}K</span>{% endif %}
{% if p and not p.survived %}<span class="chip r">you died {{ p.death_time }}</span>{% endif %}
{% if p and p.clutch %}<span class="chip a">clutch {{ p.clutch }}</span>{% endif %}
{% if t.threw_advantage %}<span class="chip r">lead thrown</span>{% endif %}
{% if t.won_from_disadvantage %}<span class="chip g">comeback</span>{% endif %}
{% if f.importance == 3 %}<span class="chip a">★ lesson</span>{% endif %}
{% for x in r.afk or [] %}<span class="chip r" title="{{ 'never left spawn' if x.spawn else 'AFK' }} (Riot's flag)">{{ x.name }} {{ 'in spawn' if x.spawn else 'AFK' }}</span>{% endfor %}
</span>
<span class="caret">▾</span>
</button>
{% if r.summary_ok %}<span class="rsum">{{ r.summary_ok }}</span>{% endif %}
<div class="rbody">
{% if r.summary_ok %}<p class="lead">{{ r.summary_ok }}</p>{% endif %}
{% if fround.get(r.number) %}<div class="ev"><b>What the data shows:</b><ul>{% for x in fround[r.number] %}<li>{{ x.id }} {{ x.line.split(': ', 1)[1] if ': ' in x.line else x.line }}</li>{% endfor %}</ul></div>{% endif %}
{% if f.error %}<p class="err">LLM failed for this round: {{ f.error }}</p>{% endif %}
{% if f.key_moment %}<p data-fb="{{ r.number }}" data-who="key"><b>Key moment {{ f.key_moment.time }}:</b> {{ f.key_moment.what }}</p>{% endif %}
{% if f.check_in_vod %}<p class="muted"><b>Check in the VOD:</b> {{ f.check_in_vod }}</p>{% endif %}
{% if r.vod %}<div>{% if r.vod.start is not none %}<button class="jump" onclick="seek({{ r.vod.start }})">▶ round start</button>{% endif %}
{% if r.vod.first_kill is defined %}<button class="jump" onclick="seek({{ r.vod.first_kill - 3 }})">first kill</button>{% endif %}
{% if r.vod.your_death is defined %}<button class="jump" onclick="seek({{ r.vod.your_death - 5 }})">your death</button>{% endif %}
{% for k in r.vod.kills %}<button class="jump" onclick="seek({{ k - 3 }})">k{{ loop.index }}</button>{% endfor %}</div>{% endif %}
<div class="{{ 'cols' if f.team and f.player else '' }}">
{% if f.team %}<div><h3>Team</h3><ul class="good">{% for x in f.team.went_well %}<li>{{ x }}</li>{% endfor %}</ul><ul class="bad">{% for x in f.team.mistakes %}<li data-fb="{{ r.number }}" data-who="team">{{ x }}</li>{% endfor %}</ul>{% if f.team.better_option %}<div class="better" data-fb="{{ r.number }}" data-who="team">{{ f.team.better_option }}</div>{% endif %}</div>{% endif %}
{% if f.player %}<div><h3>You</h3><ul class="good">{% for x in f.player.went_well %}<li>{{ x }}</li>{% endfor %}</ul><ul class="bad">{% for x in f.player.mistakes %}<li data-fb="{{ r.number }}" data-who="you">{{ x }}</li>{% endfor %}</ul>{% if f.player.better_option %}<div class="better" data-fb="{{ r.number }}" data-who="you">{{ f.player.better_option }}</div>{% endif %}</div>{% endif %}
</div>
{% if r.own_note %}<p class="muted"><b>Your note:</b> {{ r.own_note }}</p>{% endif %}
<details><summary>Facts sent to the coach</summary><pre>{{ r.llm_input }}</pre></details>
</div>
</div>{% endfor %}
</div>
<aside class="rpanel" id="rpanel">
<div class="rp-head"><b id="rp-title">Round 1</b>
<button class="tab on" id="tab-map" onclick="showTab('map')">Replay</button>
{% if vod %}<button class="tab" id="tab-vod" onclick="showTab('vod')">Video</button>{% endif %}</div>
<div class="replay" id="rp-box"></div>
{% if vod %}<div id="vodbox" hidden><video id="vod" src="{{ vod }}" controls preload="metadata"></video>
<p class="muted small">Sync: {{ sync.method }}, offset {{ sync.global_offset_s }} s, {{ sync.matched_kills }}/{{ sync.total_kills }} kills matched.</p></div>{% endif %}
</aside>
</section>
</main>
</div>
<script id="replay-data" type="application/json">{{ replay_json|safe }}</script>
<script>
const VOD = document.getElementById('vod');
const START = {{ starts|safe }};
window.VALCOACH_START = START;
window.VALCOACH_REPLAY = JSON.parse(document.getElementById('replay-data').textContent);
let CUR = null;
function showTab(which) {
  const box = document.getElementById('rp-box'), vb = document.getElementById('vodbox');
  box.hidden = which !== 'map'; if (vb) vb.hidden = which !== 'vod';
  document.getElementById('tab-map').classList.toggle('on', which === 'map');
  const tv = document.getElementById('tab-vod'); if (tv) tv.classList.toggle('on', which === 'vod');
  if (which !== 'vod' && VOD) VOD.pause();
}
function seek(t) { if (!VOD) return; showTab('vod'); VOD.currentTime = Math.max(0, t); VOD.play().catch(() => {}); }
function showReplay(n) {
  const box = document.getElementById('rp-box');
  if (box._destroy) box._destroy();
  box.innerHTML = ''; delete box.dataset.built; box.dataset.round = n;
  document.getElementById('rp-title').textContent = 'Round ' + n;
  const R = (window.VALCOACH_REPLAY.rounds || {})[n];
  if (!R || !R.events || !R.events.length) { box.innerHTML = '<p class="muted">No replay data for this round.</p>'; return; }
  nexusBuild(box);
}
document.querySelectorAll('.rfilter button').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll('.rfilter button').forEach(x => x.classList.toggle('on', x === b));
  const keep = b.dataset.f === 'all' ? null : new Set(b.dataset.f.split(',').filter(Boolean).map(Number));
  document.querySelectorAll('.round[id^="r"]').forEach(el => { el.style.display = !keep || keep.has(+el.id.slice(1)) ? '' : 'none'; });
  if (keep && keep.size) openRound(Math.min(...keep));
}));
function selectRound(n, toggleBody) {
  const el = document.getElementById('r' + n);
  if (!el) return;
  if (toggleBody) {
    const open = !(el.classList.contains('open') && CUR === n);
    el.classList.toggle('open', open);
    el.querySelector('.rhead').setAttribute('aria-expanded', open);
  }
  document.querySelectorAll('.round.sel').forEach(x => x.classList.remove('sel'));
  el.classList.add('sel');
  if (CUR !== n) { CUR = n; showReplay(n); showTab('map'); }
}
function teamTab(i) {
  document.querySelectorAll('.tpanel').forEach(p => p.classList.toggle('on', Number(p.dataset.i) === i));
  document.querySelectorAll('.ttb').forEach((b, j, all) => b.classList.toggle('on', i === -1 ? j === all.length - 1 : j === i));
}
function openRound(n) {
  const el = document.getElementById('r' + n);
  if (!el.classList.contains('open') || CUR !== n) selectRound(n, true);
  el.scrollIntoView({behavior: 'smooth', block: 'start'});
}
</script>
<script>{{ replay_js|safe }}</script>
<script>{% if rounds %}selectRound({{ rounds[0].number }}, false);{% endif %}</script>
</body></html>"""


# The power graph: the same block in the report and on Home (web/home.py); href is the report's address when the
# graph sits outside it (rounds and markers then open the report), "" inside it.
POWER = r"""{% if pw %}<style>
.pw{position:relative;margin:4px 0 10px}.pw-svg{stroke:none;fill:none}.pw-scroll{overflow-x:auto;max-width:100%}.pw-svg{display:block;font-size:11px}
.pw-legend{display:flex;gap:6px 16px;flex-wrap:wrap;align-items:center;font-size:12.5px;margin-bottom:6px}.pw-legend input{accent-color:var(--accent);vertical-align:-2px}
.pw-key::before{content:"";display:inline-block;width:18px;margin-right:6px;vertical-align:middle;border-top:2px solid var(--accent)}.pw-key.team::before{border-top:2px dashed var(--muted)}
.pw-grid{stroke:var(--line);stroke-width:1}.pw-zero{stroke:var(--line2);stroke-width:1}.pw-half{stroke:var(--faint);stroke-width:1;stroke-dasharray:3 3}
.pw-ax,.pw-n,.pw-how{fill:var(--muted)}.pw-you{fill:none;stroke:var(--accent);stroke-width:2}.pw-team{fill:none;stroke:var(--muted);stroke-width:2;stroke-dasharray:5 4}
.pw:has(#pw-team:not(:checked)) .pw-tm{display:none}.pw-lbl{fill:var(--text);font-weight:650}
.pw-dot{fill:var(--accent);stroke:var(--panel);stroke-width:1.5}.pw-r{cursor:pointer;outline:none}.pw-r:hover .pw-hit,.pw-r:focus-visible .pw-hit{fill:var(--accent-soft)}
.pw-wl{font-weight:800}.pw-wl.w{fill:var(--win)}.pw-wl.l{fill:var(--loss,var(--red))}.pw-mark{fill:var(--amber);stroke:var(--panel)}.pw-unk{fill:var(--faint)}
.pw-tip{position:absolute;z-index:3;max-width:280px;background:var(--panel3);border:1px solid var(--line2);border-radius:8px;padding:7px 10px;font-size:12.5px;pointer-events:none}
.pw-part{display:inline-block;margin-right:10px}.pw-tip .pw-part{display:block}.pw-tab td{vertical-align:top}
</style>
<div class="pw" id="power" data-href="{{ href }}">
<div class="pw-legend"><span class="pw-key">You</span><label><input type="checkbox" id="pw-team"> <span class="pw-key team">Team average</span></label>
<span class="muted small">Points per round: 100 = two kills, survived and the round won; 0 = died first, untraded, round lost. E elimination, S spike detonated, D defused, T time ran out, ◆ a finding (click it for the issue).</span></div>
<div class="pw-scroll"><svg class="pw-svg" viewBox="0 0 {{ pw.w }} {{ pw.h }}" width="{{ pw.w }}" height="{{ pw.h }}" role="img" aria-label="Power graph of {{ pw.rounds|length }} rounds: your points per round, from {{ pw.lo }} to {{ pw.hi }}. The table below has every value.">
{% for y, t in pw.ticks %}<line class="pw-grid" x1="{{ pw.x0 }}" x2="{{ pw.x1 }}" y1="{{ y }}" y2="{{ y }}"/><text class="pw-ax" x="{{ pw.x0 - 6 }}" y="{{ y + 4 }}" text-anchor="end">{{ t }}</text>{% endfor %}
<line class="pw-zero" x1="{{ pw.x0 }}" x2="{{ pw.x1 }}" y1="{{ pw.zero }}" y2="{{ pw.zero }}"/>
{% for x, t in pw.lines %}<line class="pw-half" x1="{{ x }}" x2="{{ x }}" y1="{{ pw.top - 14 }}" y2="{{ pw.bottom }}"/><text class="pw-ax" x="{{ x + 3 }}" y="{{ pw.top - 6 }}">{{ t }}</text>{% endfor %}
<g class="pw-tm"><path class="pw-team" d="{{ pw.team }}"/>{% if pw.team_end %}<text class="pw-lbl" x="{{ pw.team_end[0] + 8 }}" y="{{ pw.team_end[1] + 4 }}">Team</text>{% endif %}</g>
<path class="pw-you" d="{{ pw.you }}"/>{% if pw.you_end %}<text class="pw-lbl" x="{{ pw.you_end[0] + 8 }}" y="{{ pw.you_end[1] + 4 }}">You</text>{% endif %}
{% for p in pw.rounds %}<g class="pw-r" data-r="{{ p.n }}" tabindex="0" aria-label="Round {{ p.n }}: {{ '%d points' % p.power if p.power is not none else 'points unknown' }}" aria-describedby="pw-why-{{ p.n }}" onclick="pwOpen({{ p.n }})" onkeydown="if(event.key==='Enter')pwOpen({{ p.n }})">
<rect class="pw-hit" x="{{ p.x - pw.step / 2 }}" y="{{ pw.top }}" width="{{ pw.step }}" height="{{ pw.bottom - pw.top + 40 }}" fill="transparent"/>
{% if p.y is not none %}<circle class="pw-dot" cx="{{ p.x }}" cy="{{ p.y }}" r="4.5"/>{% else %}<text class="pw-unk" x="{{ p.x }}" y="{{ pw.zero + 4 }}" text-anchor="middle">?</text>{% endif %}
<text class="pw-n" x="{{ p.x }}" y="{{ pw.bottom + 13 }}" text-anchor="middle">{{ p.n }}</text>
<text class="pw-wl {{ 'w' if p.won else 'l' }}" x="{{ p.x }}" y="{{ pw.bottom + 26 }}" text-anchor="middle">{{ 'W' if p.won else ('L' if p.won is sameas false else '?') }}</text>
<text class="pw-how" x="{{ p.x }}" y="{{ pw.bottom + 38 }}" text-anchor="middle">{{ p.how }}</text></g>
{% for a, t in p.marks[:3] %}<a href="{{ href }}#{{ a }}" class="pw-mk" aria-label="Round {{ p.n }}: {{ t }}"><path class="pw-mark" d="M{{ p.x }} {{ pw.top - 13 - loop.index0 * 11 }}l5 5l-5 5l-5-5z"/></a>{% endfor %}{% endfor %}
</svg></div><div class="pw-tip" id="pw-tip" hidden></div>
<details><summary>Power per round as a table</summary><table class="pw-tab"><tr><th>Round</th><th>Result</th><th>You</th><th>Team average</th><th>Why</th></tr>
{% for p in pw.rounds %}<tr><td>{{ p.n }}</td><td>{{ 'Won' if p.won else ('Lost' if p.won is sameas false else 'unknown') }} <small>{{ p.how }}</small></td><td>{{ p.power if p.power is not none else 'unknown' }}</td><td>{{ p.team if p.team is not none else 'unknown' }}</td>
<td id="pw-why-{{ p.n }}">{% for t, v in p.parts %}<span class="pw-part">{{ t }}{% if v is not none %} <b>{{ ('%.0f' if t == 'base' else '%+.0f')|format(v) }}</b>{% endif %}</span>{% endfor %}</td></tr>{% endfor %}</table></details>
</div>
<script>
document.querySelectorAll('.pw-r').forEach(g => {
  const tip = document.getElementById('pw-tip'), box = document.getElementById('power');
  const show = () => { const why = document.getElementById('pw-why-' + g.dataset.r); if (!why) return;
    tip.innerHTML = '<b>' + g.getAttribute('aria-label') + '</b>' + why.innerHTML; tip.hidden = false;
    const a = g.getBoundingClientRect(), b = box.getBoundingClientRect();
    tip.style.left = Math.max(0, Math.min(a.left - b.left + a.width, b.width - 280)) + 'px'; tip.style.top = (a.top - b.top + 24) + 'px'; };
  const hide = () => { tip.hidden = true; };
  g.addEventListener('mouseenter', show); g.addEventListener('focus', show); g.addEventListener('mouseleave', hide); g.addEventListener('blur', hide);
});
function pwOpen(n) {
  const box = document.getElementById('power');
  if (window.openRound) openRound(n); else if (box.dataset.href) location.href = box.dataset.href + '#r' + n;
}
</script>{% endif %}"""


def power_html(pw: dict | None, href: str = "") -> str:
    """The power graph as HTML (style, SVG, table, script) for chart data from power_chart."""
    return Environment(autoescape=select_autoescape(["html"])).from_string(POWER).render(pw=pw, href=href)


# The skill radar (stats/skills.py): the report's skills of one match, and Home's power graph over your last games.
SKILLS = r"""{% if skills %}<section class="{{ cls }} sk" id="skills"><style>
.sk>.sk-h{display:block;padding:0;margin:0 0 8px;border:0;background:none}.sk>.sk-h h2{margin:0}
.sk-in{display:grid;grid-template-columns:minmax(0,420px) minmax(0,1fr);gap:18px;align-items:start}@media(max-width:900px){.sk-in{grid-template-columns:1fr}}
.sk-radar{position:relative}.sk-radar svg{width:100%;height:auto;display:block}.sk-ring{fill:none;stroke:var(--line2);stroke-width:1}.sk-radar svg{stroke:none}
.sk-shape{fill:var(--accent-soft);stroke:var(--accent);stroke-width:2}.sk-dot{fill:var(--accent);stroke:var(--panel);stroke-width:1.5}
.sk-lbl{fill:var(--muted);font-size:14px;font-weight:650}.sk-lbl tspan{fill:var(--text);font-weight:800}
.sk-all{display:flex;align-items:baseline;gap:8px;justify-content:center;margin-top:-4px}.sk-all>b:not(.sk-g){font-size:28px}
.sk-row{border-top:1px solid var(--line)}.sk-row summary,.sk-mr{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) 64px 34px;gap:12px;align-items:center;padding:10px 2px;cursor:pointer;list-style:none;margin:0;color:var(--text);font-size:14px}
.sk-row summary::-webkit-details-marker{display:none}.sk-row summary>span:first-child{display:grid}
.sk-bar{display:block;height:6px;border-radius:3px;background:var(--panel3);overflow:hidden}.sk-bar i{display:block;height:100%;background:var(--accent);border-radius:3px}
.sk-g{display:inline-grid;place-items:center;min-width:26px;height:24px;border-radius:6px;border:1px solid var(--line2);font-weight:800;font-size:12.5px;color:var(--muted)}
.sk-g.S{color:var(--accent);border-color:var(--accent)}.sk-g.A{color:var(--win);border-color:var(--win)}.sk-g.B{color:var(--text)}.sk-g.D{color:var(--red);border-color:var(--red)}
.sk-m{margin:0 0 10px}.sk-mr{align-items:center;padding:5px 2px;font-size:13.5px}.sk-mr>span:first-child{display:grid;padding-left:14px}
.sk-mr>b,.sk-row summary>b{text-align:right;font-variant-numeric:tabular-nums}.sk-mr .sk-bar{height:4px;opacity:.85}
</style><header class="sk-h"><h2>{{ title }}</h2></header>
{% if skills.games %}<p class="muted small">Your last {{ skills.games }} ranked games, each graded against {{ skills.rank }} players (one division either way) from the lobbies of your other matches, then averaged. S top 10 %, A top 30 %, B top 60 %, C top 85 %, D the rest.</p>
{% else %}<p class="muted small">Graded against {{ skills.rank }} players (one division either way) in the lobbies of your other matches: {{ skills.peers }} player-games. S top 10 %, A top 30 %, B top 60 %, C top 85 %, D the rest.</p>{% endif %}
<div class="sk-in"><div class="sk-radar">{% set rd = radar %}
<svg viewBox="-115 0 530 300" role="img" aria-label="Skills: {% for s in skills.skills %}{{ s.name }} {{ s.pct if s.pct is not none else 'not graded' }}{{ ', ' if not loop.last }}{% endfor %}">
{% for ring in rd.rings %}<polygon class="sk-ring" points="{{ ring }}"/>{% endfor %}{% for x, y in rd.axes %}<line class="sk-ring" x1="{{ rd.c }}" y1="{{ rd.c }}" x2="{{ x }}" y2="{{ y }}"/>{% endfor %}
<polygon class="sk-shape" points="{{ rd.shape }}"/>{% for x, y in rd.dots %}<circle class="sk-dot" cx="{{ x }}" cy="{{ y }}" r="4.5"/>{% endfor %}
{% for x, y in rd.labels %}{% set s = skills.skills[loop.index0] %}<text class="sk-lbl" x="{{ x }}" y="{{ y + 4 }}" text-anchor="{{ 'middle' if (x - rd.c)|abs < 20 else ('start' if x > rd.c else 'end') }}">{{ s.name }} <tspan>{{ s.pct if s.pct is not none else '–' }}</tspan></text>{% endfor %}
</svg>
<div class="sk-all">{% if skills.grade %}<b class="sk-g {{ skills.grade }}">{{ skills.grade }}</b><b>{{ skills.overall }}</b>{% else %}<b>–</b>{% endif %}<span class="muted small">Overall</span></div></div>
<div class="sk-list">{% for s in skills.skills %}<details class="sk-row"><summary><span><b>{{ s.name }}</b><span class="muted small">{{ s.what }}</span></span>
<span class="sk-bar"><i style="width:{{ s.pct or 0 }}%"></i></span><b>{{ s.pct if s.pct is not none else '–' }}</b><span class="sk-g {{ s.grade or '' }}">{{ s.grade or '–' }}</span></summary>
<div class="sk-m">{% for m in s.metrics %}<div class="sk-mr"><span>{{ m.label }}<span class="muted small">{% if m.pct is not none %}better than {{ m.pct }} %{% else %}too few to grade ({{ m.n }}){% endif %}</span></span>
<span class="sk-bar"><i style="width:{{ m.pct or 0 }}%"></i></span><b>{{ m.value or '–' }}</b><span class="sk-g {{ m.grade or '' }}">{{ m.grade or '–' }}</span></div>{% endfor %}</div></details>{% endfor %}
{% set aim = skills.skills|selectattr('name', 'in', ['Aim', 'Movement'])|list %}{% if aim and not aim|selectattr('pct', 'ne', none)|list %}<p class="muted small">Aim and Movement come from replay files: upload the game's replay of a match (Replay files) and they're measured, graded against players of your rank in your other replays.</p>{% endif %}
{% if skills.extra %}<p class="muted small">Without a lobby yardstick: {% for k, v in skills.extra %}{{ k }} {{ v }}{{ ' · ' if not loop.last }}{% endfor %}</p>{% endif %}
</div></div></section>{% endif %}"""


def skills_html(skills: dict | None, title: str = "Skills", cls: str = "card") -> str:
    """The skill radar and its list as HTML (style included) for a skills dict from stats/skills.py."""
    return Environment(autoescape=select_autoescape(["html"])).from_string(SKILLS).render(
        skills=skills, radar=skill_radar(skills), title=title, cls=cls)


_REF = re.compile(r"\b(R|[Rr]ounds? |[Rr]unden? )(\d{1,2}(?:(?:, | and | und |/)\d{1,2})*)\b(?! ?[%–-]\d)")


def round_refs(text, known: set[int]) -> Markup:
    """5.143.0: "in R7" or "rounds 3, 5 and 9" in the model's text: each number of a round of this match opens it."""
    def link(m) -> str:
        nums = re.sub(r"\d+", lambda d: f'<a class="rref" href="#r{d[0]}" onclick="openRound({d[0]});return false">{d[0]}</a>'
                      if int(d[0]) in known else d[0], m[2])
        return m[1] + nums
    return Markup(_REF.sub(link, str(escape(text or ""))))


def render_report(report: dict, out_path: Path, vod_path: str | None = None,
                  vod_url: str | None = None) -> Path:
    """vod_url (web app) wins over vod_path (CLI: file path made relative to the report)."""
    env = Environment(autoescape=select_autoescape(["html"]))
    known = {int(r["number"]) for r in report["rounds"]}
    env.filters["mode_name"] = mode_name
    env.filters["roundrefs"] = lambda s: round_refs(s, known)          # 5.143.0
    tpl = env.from_string(TEMPLATE)
    vod_rel = vod_url
    if vod_rel is None and vod_path:
        try:
            vod_rel = os.path.relpath(Path(vod_path).resolve(), out_path.parent.resolve())
        except ValueError:          # different drive on Windows
            vod_rel = Path(vod_path).resolve().as_uri()
    starts = {r["number"]: (r["vod"] or {}).get("start") for r in report["rounds"]}
    better = {}
    for r in report["rounds"]:
        bp = (r.get("feedback") or {}).get("better_position") or {}
        if bp.get("callout") and bp.get("callout") != "position was fine":
            better[r["number"]] = bp
    replay = {"map": report.get("map"), "better": better, "agents": report.get("agents") or {},
              "rounds": {r["number"]: r.get("replay") for r in report["rounds"] if r.get("replay")}}
    # "</" must not appear inside a <script> block
    replay_json = json.dumps(replay, separators=(",", ":")).replace("</", "<\\/")
    sw = (report["player_stats"] or {}).get("shots_by_weapon") or {}
    weapons = sorted(((w, d) for w, d in sw.items() if d.get("rounds")), key=lambda x: -x[1]["rounds"])
    html = tpl.render(
        meta=report["meta"], ts=report["team_stats"], ps=report["player_stats"],
        rounds=[_defaults(r) for r in report["rounds"]], review=report.get("match_review") or {},
        team_review=report.get("team_review"),
        findings=report.get("findings") or [], coaching=report.get("coaching"), utility=report.get("utility"),
        progress=report.get("progress"), strengths=report.get("strengths") or [],
        fmap={f["id"]: f for f in report.get("findings") or []},
        fround=_by_round(report.get("findings") or []),
        power_html=power_html(power_chart(report.get("power"))),
        skills_html=skills_html(report.get("skills")),
        vod=vod_rel, sync=report.get("sync") or {}, starts=json.dumps(starts),
        replay_json=replay_json, weapons=weapons,
        replay_js=(Path(__file__).parent / "replay.js").read_text(encoding="utf-8"),
    )
    atomic.write_text(out_path, html, encoding="utf-8")
    return out_path


def power_chart(power: dict | None, step: int = 28, height: int = 150) -> dict | None:
    """Where the power graph's parts go in the SVG: one y-axis for both lines, a gap for unknown rounds."""
    rs = (power or {}).get("rounds") or []
    vals = [v for r in rs for v in (r.get("power"), r.get("team")) if v is not None]
    if not vals:
        return None
    span = max(vals + [0]) - min(vals + [0])
    tick = next((t for t in (1, 2, 5, 10, 20, 25, 50) if span / t <= 6), 100)      # at most about 6 grid lines
    lo, hi = math.floor(min(vals + [0]) / tick) * tick, math.ceil(max(vals + [0]) / tick) * tick
    hi = hi if hi > lo else lo + tick
    x0, top = 34, 36
    bottom = top + height

    def y(v):
        return round(bottom - (v - lo) / (hi - lo) * height, 1)

    def path(key):
        d, prev, end = [], False, None
        for r in out:
            if r[key] is None:
                prev = False
                continue
            end = (r["x"], y(r[key]))
            d.append(f"{'L' if prev else 'M'}{end[0]} {end[1]}")
            prev = True
        return " ".join(d), end

    out = [{**r, "x": x0 + step // 2 + i * step, "y": None if r.get("power") is None else y(r["power"])}
           for i, r in enumerate(rs)]
    half = int(power.get("half") or 12)
    lines = [(x0 + n * step, t) for n, t in ((half, "Half"), (2 * half, "OT")) if n < len(rs)]
    you, you_end = path("power")
    team, team_end = path("team")
    return {"rounds": out, "step": step, "x0": x0, "x1": x0 + len(rs) * step, "w": x0 + len(rs) * step + 44,
            "h": bottom + 44, "top": top, "bottom": bottom, "zero": y(0), "lo": lo, "hi": hi, "lines": lines,
            "ticks": [(y(v), v) for v in range(lo, hi + 1, tick)], "you": you, "you_end": you_end, "team": team,
            "team_end": team_end}


def skill_radar(skills: dict | None) -> dict | None:
    """The radar's points for the report's skills (stats/skills.radar; report.py imports no module at load)."""
    if not skills or not skills.get("skills"):
        return None
    from .stats.skills import radar
    return radar(skills["skills"])


ROUND_PREFIX = re.compile(r"^\s*round\s*:?\s*\d+\s*[:.\-–—]\s*", re.I)
GENERIC_SUMMARY = re.compile(r"^\s*(round\s*\d+\s*(review|recap|summary|analysis)?\b|review\b)", re.I)


def _useful_summary(s: str | None) -> str | None:
    """Drop empty headings like 'Round 3 review for Player (Agent).' that some models write."""
    s = (s or "").strip()
    s = ROUND_PREFIX.sub("", s).strip()       # "Round 3: ..." / "round: 3: ..." -> "..."
    if s:
        s = s[0].upper() + s[1:]
    if not s:
        return None
    if GENERIC_SUMMARY.match(s) and len(s) < 90:
        return None
    return s


def _by_round(findings: list[dict]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    for f in findings:
        out.setdefault(int(f.get("round") or 0), []).append(f)
    return out


def _defaults(r: dict) -> dict:
    r = dict(r)
    r["feedback"] = r.get("feedback") or {}
    r["summary_ok"] = _useful_summary(r["feedback"].get("summary"))
    return r
