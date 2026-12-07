# Package a recap with its paired figure

Send a teammate a reviewed VEC Progress Markdown recap, the paired figure,
its caption, and the underlying summary. The packer checks the figure
bundle for consistency and writes a ZIP with a file manifest. It copies only
the four explicitly named documents. The recap text should already be
reviewed, and its discussion should be checked against the figure.

From the root, build a pack for a shared fictional example:

```bash
node retrospective-evidence-pack/make_demo_recap.js > recap.md
python3 retrospective-evidence-pack/pack.py recap.md paper-figure/examples/output retrospective.zip
python3 -m zipfile --test retrospective.zip
```

The Node command derives the recap from the same fictional CSV that
produced the paper figure. A real recap can come from the VEC Progress
download button. The packer itself requires only Python and a new
output path. It adds no original logs, files outside the named inputs,
or local path information to the manifest.
