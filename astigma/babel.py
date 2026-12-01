"""One page of a book from the Library of Babel, by the rules of the story:
25 orthographic symbols (22 letters, comma, period, space), 40 lines per
page, 80 symbols per line.  Which 22 letters is not stated; this drops
k, q, w, x.  Usage: python3 babel.py [seed] > page.txt
"""
import random
import sys

LETTERS = "abcdefghijlmnoprstuvyz"           # 22
SYMBOLS = LETTERS + ",. "                     # 25
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 410
rng = random.Random(seed)
for _ in range(40):
    print("".join(rng.choice(SYMBOLS) for _ in range(80)))
