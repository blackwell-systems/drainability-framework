#!/usr/bin/env python3
"""Convert drainability.tex to Markdown (numbered citations and headings).

Usage, from the repository root: python3 tools/tex_to_md.py drainability-framework.md
README.md is the same output with the DOI badge and project line prepended.
"""
import os, re, subprocess, sys, tempfile
src = open('drainability.tex').read()
keys = re.findall(r'\\bibitem\{([^}]+)\}', src)
num = {k: i+1 for i, k in enumerate(keys)}
def cite(m):
    return '[' + ', '.join(str(num[k.strip()]) for k in m.group(1).split(',')) + ']'
body = src
body = re.sub(r'~?\\cite\{([^}]+)\}', lambda m: ' ' + cite(m), body)
body = body.replace(r'\begin{abstract}', r'\section*{Abstract}').replace(r'\end{abstract}', '')
body = body.replace(r'\appendix', r'\section*{APPENDIXMARKER}')
# Revision-note box -> quote: the box ends at the first "}}" line ending after it starts.
_m = re.search(r'\\noindent\\fbox\{\\parbox\{[^{}]*\}\{\\small\s*', body)
if _m:
    _end = body.index('}}\n', _m.end())
    body = body[:_m.start()] + '\\begin{quote}' + body[_m.end():_end] + '\\end{quote}' + body[_end + 2:]
# number bibliography entries
i = [0]
def bib(m):
    i[0] += 1
    return r'\item[{[%d]}] ' % i[0]
body = re.sub(r'\\bibitem\{[^}]+\}', bib, body)
body = body.replace(r'\begin{thebibliography}{99}', r'\section*{References}\begin{description}').replace(r'\end{thebibliography}', r'\end{description}')
open(os.path.join(tempfile.gettempdir(), 'pre.tex'), 'w').write(body)
md = subprocess.run(['pandoc', os.path.join(tempfile.gettempdir(), 'pre.tex'), '-f', 'latex', '-t', 'gfm', '--wrap=none'], capture_output=True, text=True, check=True).stdout
md = re.sub(r'<a href="#[^"]*" data-reference-type="ref" data-reference="[^"]*">([^<]*)</a>', r'\1', md)
md = re.sub(r'<div class="[a-z]+">\n\n', '', md).replace('\n</div>\n', '\n')
md = md.replace('\n\n\n', '\n\n')
md = re.sub(r' \{#(tab|fig):[^}]*\}', '', md)
# pandoc numbers appendix sections after the main ones; map 'Appendix 11.4' -> 'Appendix A.4'
# (the space after 'Appendix' may be a non-breaking space), including 'Appendix 11.1 and 11.3'.
_WS = '[ \u00a0]+'
_nums = [int(x) for x in re.findall('Appendix' + _WS + r'(\d+)', md)]
if _nums:
    _base = min(_nums)
    def _fix(m):
        out = m.group(1) + chr(65 + int(m.group(2)) - _base) + (m.group(3) or '')
        if m.group(5):
            out += m.group(4) + chr(65 + int(m.group(5)) - _base) + m.group(6)
        return out
    md = re.sub('(Appendix' + _WS + r')(\d+)(\.\d+)?(?:(' + _WS + 'and' + _WS + r')(\d+)(\.\d+))?', _fix, md)
open(sys.argv[1], 'w').write(md)

# number headings and wrap with title
lines = open(sys.argv[1]).read().split('\n')
skip = {'Abstract', 'Changes from Version 3', 'References'}
s1 = s2 = 0
out = []
appendix = False
for ln in lines:
    if ln.strip() == '# APPENDIXMARKER':
        appendix = True; s1 = 0
        continue
    if appendix and ln.startswith('# ') and ln[2:].strip() not in skip:
        s1 += 1; s2 = 0; ln = '## Appendix %s. %s' % (chr(64 + s1), ln[2:])
    elif appendix and ln.startswith('## '):
        s2 += 1; ln = '### %s.%d %s' % (chr(64 + s1), s2, ln[3:])
    elif ln.startswith('# ') and ln[2:].strip() not in skip:
        s1 += 1; s2 = 0; ln = '## %d. %s' % (s1, ln[2:])
    elif ln.startswith('# '):
        ln = '## ' + ln[2:]
    elif ln.startswith('## '):
        s2 += 1; ln = '### %d.%d %s' % (s1, s2, ln[3:])
    out.append(ln)
paper = '\n'.join(out)
title = '# Drainability: Lifetime Alignment and Retention Amplification in Coarse-Grained Memory Reclamation\n\n**Dayna Blackwell, 2026 (revised version 4)**\n\n'
open(sys.argv[1], 'w').write(title + paper)
