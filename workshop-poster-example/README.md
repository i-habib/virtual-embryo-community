# Workshop-format poster example: one number, one capture

A one-page, printable poster (US tabloid, 11 x 17 in, portrait) built from the saved public leaderboard archive. It shows that one archived count reproduces from its file, and that counts from different splits or days with gaps should not be read as a trend.

- [`poster.pdf`](poster.pdf): the print file (vector, fonts embedded, one page).
- [`poster-companion.md`](poster-companion.md): the text companion. It lists each number, its source file and its check, the terms, and the limits.
- [`poster.tex`](poster.tex): the poster source. [`build_poster.py`](build_poster.py) writes the figure code into `figures.tex` and compiles the PDF with `pdflatex`.
- [`verify.py`](verify.py): recomputes every number from the archive and checks the PDF.

```bash
python3 workshop-poster-example/verify.py      # checks only, no LaTeX needed
python3 workshop-poster-example/build_poster.py  # rebuilds figures.tex and poster.pdf (needs pdflatex)
```

Nothing here uses the network or a live service. Every number is from the saved snapshots under `leaderboard-anatomy/snapshots`.
