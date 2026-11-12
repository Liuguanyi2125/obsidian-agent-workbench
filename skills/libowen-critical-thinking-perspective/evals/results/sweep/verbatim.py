#!/usr/bin/env python3
"""Count verbatim copying from skill files into run outputs.

usage: verbatim.py <skill_dir> <output.md> [<output.md> ...]
For each output: body = text before the 执行记录 heading, whitespace stripped.
Segments = maximal runs of >=12 chars found verbatim in skill text.
Segments that sit inside 「」 quotes are counted separately (legit course quotes).
"""
import sys, os, re

K = 12

def load_skill(d):
    parts = []
    for root, _, files in os.walk(d):
        rel = os.path.relpath(root, d)
        if rel.startswith('evals') or rel.endswith('sources'):
            continue
        for f in files:
            if f.endswith('.md'):
                parts.append(open(os.path.join(root, f), encoding='utf-8').read())
    return re.sub(r'\s+', '', '\n'.join(parts))

def body_of(p):
    t = open(p, encoding='utf-8').read()
    t = re.split(r'\n#+\s*执行记录|\n\*\*执行记录', t)[0]
    t = re.sub(r'\s+', '', t)
    t = re.sub(r'「[^」]*」', '「」', t)          # course quotes are legit
    t = re.sub(r'我用李博闻[^。]*。', '', t)       # fixed disclaimer
    t = re.sub(r'[|\-:]{4,}', '', t)              # table rules
    return t

def segments(body, skill):
    segs, i = [], 0
    while i + K <= len(body):
        if body[i:i+K] in skill:
            j = i + K
            while j < len(body) and body[i:j+1] in skill:
                j += 1
            segs.append((i, body[i:j]))
            i = j
        else:
            i += 1
    return segs

def in_quote(body, pos):
    o = body.rfind('「', 0, pos); c = body.rfind('」', 0, pos)
    return o > c

skill = load_skill(sys.argv[1])
for p in sys.argv[2:]:
    b = body_of(p)
    segs = segments(b, skill)
    quoted = [s for pos, s in segs if in_quote(b, pos)]
    rule = [s for pos, s in segs if not in_quote(b, pos)]
    rc = sum(len(s) for s in rule)
    print(f"{os.path.basename(os.path.dirname(p))}/{os.path.basename(p)}\tbody={len(b)}\trule_segs={len(rule)}\trule_chars={rc}\tquoted_segs={len(quoted)}")
    for s in rule[:5]:
        print("   ", s[:60])
